"""Main window of the viewer: tree, thumbnails or details, preview and large view."""

from __future__ import annotations

import os
import sqlite3
import subprocess
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QEventLoop, QItemSelection, QItemSelectionModel, QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QFrame, QHBoxLayout, QInputDialog, QLabel,
                               QLineEdit,
                               QMainWindow, QMenu, QMessageBox, QPushButton, QSlider, QSplitter, QStackedWidget,
                               QToolButton, QVBoxLayout, QWidget)

from ig_orchestrator.db.connection import connect
from ig_orchestrator.db.discarded import DiscardedRepository, ensure_discarded_schema
from ig_orchestrator.filesystem.run_lock import execution_running, library_lock_folder, lock_folder_for
from ig_orchestrator.media_viewer.collect import CATEGORIES, collect, collect_units
from ig_orchestrator.media_viewer.content import HashStore
from ig_orchestrator.media_viewer.convert import Converter
from ig_orchestrator.media_viewer.duplicates import CONTENT, CRITERIA, MARKABLE, Finder, review
from ig_orchestrator.media_viewer.file_move import FileMover
from ig_orchestrator.media_viewer.file_ops import (DOWNLOADS_JOURNAL, GONE, LIBRARY_JOURNAL, FileRenamer,
                                                   RenameError)
from ig_orchestrator.media_viewer.files import Entry, list_folder, path_key
from ig_orchestrator.media_viewer.library import (SECTIONS, hidden_keys, is_hidden, library_root,
                                                  library_tree, library_units, load_library, section_entries,
                                                  section_of, section_path, section_tree, visible)
from ig_orchestrator.library.prune import DELETE_CARD, SUBFOLDERS, is_residual
from ig_orchestrator.media_viewer.library_move import LibraryMover, MoveError
from ig_orchestrator.media_viewer.library_trash import LibraryTrash
from ig_orchestrator.media_viewer.texts import t
from ig_orchestrator.media_viewer.trash import TrashService
from ig_orchestrator.media_viewer.tree import build_tree
from ig_orchestrator.media_viewer.ui.collector import Collector, DuplicateSearch
from ig_orchestrator.media_viewer.ui.convert_dialog import ask_convert, run_conversion
from ig_orchestrator.media_viewer.ui.center import (COLUMNS, DUPLICATE_COLUMNS, Details, EntryModel, Grid,
                                                    TileDelegate, cancel_reads_on_scroll)
from ig_orchestrator.media_viewer.ui.large import LargeView
from ig_orchestrator.media_viewer.ui.folder_picker import pick_destination
from ig_orchestrator.media_viewer.ui.plan_dialog import confirm as confirm_plan
from ig_orchestrator.media_viewer.ui.loading import Loader, Thumbnails
from ig_orchestrator.media_viewer.ui.move_dialog import ask_move
from ig_orchestrator.media_viewer.ui.panels import PATH_ROLE, FolderTree, Preview
from ig_orchestrator.media_viewer.ui.reindex import Reindexer
from ig_orchestrator.media_viewer.ui.rename_dialog import ask_rename
from ig_orchestrator.media_viewer.ui.rename_many_dialog import ask_rename_many
from ig_orchestrator.media_viewer.ui.style import ACCENT, apply_theme
from ig_orchestrator.media_viewer.ui.trash_dialog import TrashDialog
from ig_orchestrator.media_viewer.ui.watch import FolderWatcher
from ig_orchestrator.media_viewer.view import KIND_FILTERS, human_size

SORTS = ("age", "name", "size")
CONFIRM_BYTES = 256 * 1024 * 1024  # reading more than this to compare the content is asked first
LIBRARY_REF = "lib:"  # marks the trash refs of the library
FOLDER_REF = "dir:"  # an undo step: empty library folders removed
MOVE_REF = "mv:"  # an undo step: a disk operation of the library (new folder, move)
RENAME_REF = "fr:"  # an undo step: a renamed file, "fr:<d|l>/<operation>"
CONVERT_REF = "cv:"  # an undo step: converted files, "cv:<d|l>/<operation>"
FILES_REF = "mf:"  # an undo step: moved files, "mf:<d|l>/<operation>"


class ViewerWindow(QMainWindow):
    def __init__(self, root: Path, state_file: Path, database: Path | None = None,
                 library: Path | None = None) -> None:
        super().__init__()
        self.root = Path(root)  # downloads: the only place where the viewer writes
        self.library: Path | None = Path(library) if library else None
        self._database, discards = None, None
        if database is not None:
            try:
                self._database = connect(database)
                ensure_discarded_schema(self._database)
                discards = DiscardedRepository(self._database)
            except sqlite3.Error as exc:
                print(f"Discards will not be recorded: {exc}")
        if self.library is None and self._database is not None:
            self.library = library_root(self._database)
        marks = lock_folder_for(self.root)
        self.trash = TrashService(self.root, discards=discards, running=lambda: execution_running(marks))
        self.library_trash, self.reindexer, self.mover = None, None, None
        if self.library and self._database is not None:  # without the catalog, read-only
            library_marks = library_lock_folder(self.root)
            self.library_trash = LibraryTrash(self.library, self._database, discards,
                                              running=lambda: execution_running(library_marks))
            self.mover = LibraryMover(self._database, self.library,
                                      running=lambda: execution_running(library_marks))
            self.reindexer = Reindexer(database, self.library)
            self.reindexer.done.connect(self._on_reindexed)
        self.renamers = {"d": FileRenamer(self.root, self.root.parent / DOWNLOADS_JOURNAL,
                                          running=lambda: execution_running(marks))}
        if self.library_trash is not None:
            self.renamers["l"] = FileRenamer(self.library, self.library / LIBRARY_JOURNAL,
                                             running=self.library_trash.running,
                                             account_of=self.library_trash.account_of)
        self._undo: list[list[str]] = []  # trash refs of each deletion of this session
        self._arrivals: dict[str, list[Path]] = {}  # operation group -> folders its moves left
        state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state = QSettings(str(state_file), QSettings.Format.IniFormat)
        self.dark = self._saved("dark", "0") == "1"
        apply_theme(QApplication.instance(), self.dark)
        self.setWindowTitle(t("viewer.title"))
        self.resize(1400, 850)

        self.folder = self.root
        self.category = ""  # «Mostrar solo» in use
        self.index = None  # the library as the catalog knows it
        self._sort_before: tuple[str, bool] | None = None  # to give back after «Mostrar solo»
        self.scope: list[Path] = []  # folders it looks into
        self._progress = ""
        self._gathered: list[Entry] = []  # «Mostrar solo»: received and not yet in the list
        self._keeping = False
        self.collector = Collector()
        self.collector.batch.connect(self._on_batch)
        self.collector.finished.connect(self._on_collected)
        self.criterion = ""  # duplicates view in use
        self._searched: str | None = None  # kind it was narrowed to by «Mostrar solo»
        self._summary = ""
        self._found = None  # duplicates.Result of the last search
        self._finder = None
        self._hash_path = Path(state_file).parent / "media_hashes.sqlite"
        self._dup_gone: set[str] = set()  # keys deleted from those results
        self._marked_mode = False  # «Seleccionar» was turned on by «Marcar sobrantes»
        self.search_thread = DuplicateSearch()
        self.search_thread.progress.connect(self._on_search_progress)
        self.search_thread.planned.connect(self._on_planned)
        self.search_thread.hashing.connect(self._on_hashing)
        self.search_thread.finished.connect(self._on_searched)
        self._was_maximized = False
        self._listing_token = 0
        self._listing = False
        self._changed_again = False
        self.thumbs = Thumbnails()
        self.model = EntryModel(self.thumbs)
        self.lister = Loader()
        self.lister.done.connect(self._on_listed)
        self.tree_loader = Loader()
        self.tree_loader.done.connect(self._on_tree)

        self.tree_panel = FolderTree()
        self.delegate = TileDelegate(self.thumbs, self)
        self.grid = Grid(self.model, self.delegate)
        self.details = Details(self.model, self.thumbs)
        self.views = QStackedWidget()
        for view in (self.grid, self.details):
            self.views.addWidget(view)
            cancel_reads_on_scroll(view, self.thumbs)
        self.preview = Preview(self.thumbs)

        self.crumbs = QHBoxLayout()
        self.crumbs.setSpacing(0)
        crumbs_holder = QWidget()
        crumbs_holder.setLayout(self.crumbs)
        middle = QWidget()
        column = QVBoxLayout(middle)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(crumbs_holder)
        column.addWidget(self.views)

        self.splitter = QSplitter()
        for widget in (self.tree_panel, middle, self.preview):
            self.splitter.addWidget(widget)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([300, 800, 300])
        self.splitter.setChildrenCollapsible(False)

        browser = QWidget()
        layout = QVBoxLayout(browser)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addLayout(self._build_bar())
        layout.addLayout(self._build_actions())
        layout.addWidget(self.splitter, 1)
        layout.addWidget(QFrame(frameShape=QFrame.Shape.HLine))
        layout.addLayout(self._build_status())

        self.large = LargeView(self.thumbs, self.model)
        self.pages = QStackedWidget()
        self.pages.addWidget(browser)
        self.pages.addWidget(self.large)
        self.setCentralWidget(self.pages)

        self.tree_panel.set_mode(self._saved("folders", "both"))
        self._connect(browser)
        self._restore()
        self.watcher = FolderWatcher(self.root)
        self.watcher.changed.connect(self._on_disk_change)
        self.open_folder(self.root)
        self.reload_tree()
        self.reload_library()

    # -- bars --------------------------------------------------------------
    def _build_bar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(4)

        def button(text, slot, checkable=False, tip=""):
            widget = QPushButton(text)
            widget.setCheckable(checkable)
            widget.setToolTip(tip)
            widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            widget.clicked.connect(lambda checked=False: slot(checked) if checkable else slot())
            bar.addWidget(widget)
            return widget

        def choice(options, current, slot):
            widget = QToolButton(popupMode=QToolButton.ToolButtonPopupMode.InstantPopup)
            menu = QMenu(widget)
            group = QActionGroup(menu)
            for code, label in options:
                action = QAction(label, menu, checkable=True)
                action.setData(code)
                action.setChecked(code == current)
                group.addAction(action)
                menu.addAction(action)
            group.triggered.connect(lambda action: slot(action.data()))
            widget.setMenu(menu)
            bar.addWidget(widget)
            return widget

        button(t("viewer.bar.refresh"), self.reload, tip="F5")
        self.grid_button = button(t("viewer.bar.grid"), lambda _: self.set_view(0), True)
        self.details_button = button(t("viewer.bar.details"), lambda _: self.set_view(1), True)
        bar.addWidget(QLabel("  " + t("viewer.bar.size")))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(96, 512)
        self.slider.setFixedWidth(120)
        self.slider.setValue(int(self._saved("side", 220)))
        bar.addWidget(self.slider)
        self.names_box = QCheckBox(t("viewer.bar.names"))
        self.names_box.setChecked(self._saved("names", "1") == "1")
        bar.addWidget(self.names_box)

        field = self._saved("sort", "age")
        self.model.sort_field = field if field in SORTS else "age"
        self.model.descending = self._saved("descending", "1") == "1"
        self.sort_button = choice([(c, t(f"viewer.sort.{c}")) for c in SORTS],
                                  self.model.sort_field, self.set_sort)
        menu = self.sort_button.menu()
        group = menu.actions()[0].actionGroup()
        self.account_sort = QAction(t("viewer.sort.origin"), menu, checkable=True)
        self.account_sort.setData("origin")
        self.account_sort.setVisible(False)  # only while «Mostrar solo» mixes accounts
        group.addAction(self.account_sort)
        menu.addAction(self.account_sort)
        self.direction_button = button("", self.toggle_direction)
        self.filter_button = choice([(c, t(f"viewer.filter.{c}")) for c in KIND_FILTERS],
                                    "all", self.set_filter)
        self.search = QLineEdit(placeholderText=t("viewer.bar.search"), clearButtonEnabled=True)
        self.search.setMinimumWidth(170)
        self.search.setMaximumWidth(300)
        bar.addWidget(self.search, 1)
        self.together_box = QCheckBox(t("viewer.bar.together"))
        self.together_box.setToolTip(t("viewer.bar.together_tip"))
        self.together_box.setChecked(self._saved("together", "0") == "1")
        bar.addWidget(self.together_box)
        self.select_box = QCheckBox(t("viewer.bar.select"))
        self.select_box.setToolTip(t("viewer.bar.select_tip"))
        bar.addWidget(self.select_box)
        bar.addStretch(1)
        button(t("viewer.bar.trash"), self.show_trash)
        self.preview_button = button(t("viewer.preview.title"), self.set_preview, True)
        self.dark_button = button("🌙", self.set_dark, True, t("viewer.bar.dark"))
        self.dark_button.setChecked(self.dark)
        self._update_bar_texts()
        return bar

    def _build_actions(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.delete_button = QPushButton(t("viewer.bar.delete"))
        self.delete_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.delete_button.clicked.connect(lambda _=False: self.delete_selected())
        self.delete_button.setEnabled(False)
        row.addWidget(self.delete_button)
        self.rename_button = QPushButton(t("viewer.bar.rename"))
        self.rename_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.rename_button.clicked.connect(lambda _=False: self.rename_selected())
        self.rename_button.setEnabled(False)
        row.addWidget(self.rename_button)
        self.move_button = QPushButton(t("viewer.bar.move"))
        self.move_button.setToolTip(t("viewer.bar.move_tip"))
        self.move_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.move_button.clicked.connect(lambda _=False: self.move_selected())
        self.move_button.setEnabled(False)
        row.addWidget(self.move_button)
        self.show_button = QToolButton(popupMode=QToolButton.ToolButtonPopupMode.InstantPopup)
        self.show_button.setText(t("viewer.bar.show_only"))
        self.show_button.setToolTip(t("viewer.bar.show_only_tip"))
        self.show_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.show_button.setMenu(self._show_menu(QMenu(self.show_button), None))
        row.addWidget(self.show_button)
        self.duplicates_button = QToolButton(popupMode=QToolButton.ToolButtonPopupMode.InstantPopup)
        self.duplicates_button.setText(t("viewer.bar.duplicates"))
        self.duplicates_button.setToolTip(t("viewer.bar.duplicates_tip"))
        self.duplicates_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.duplicates_button.setMenu(self._duplicates_menu(QMenu(self.duplicates_button), None))
        row.addWidget(self.duplicates_button)
        self.cancel_button = QPushButton(t("viewer.bar.cancel_search"))
        self.cancel_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cancel_button.clicked.connect(lambda _=False: self.cancel_search())
        self.cancel_button.hide()
        row.addWidget(self.cancel_button)
        self.mark_button = QPushButton(t("viewer.bar.mark_spare"))
        self.mark_button.setToolTip(t("viewer.bar.mark_spare_tip"))
        self.mark_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.mark_button.clicked.connect(lambda _=False: self.mark_spare())
        self.mark_button.hide()
        row.addWidget(self.mark_button)
        row.addStretch(1)
        return row

    def _update_bar_texts(self) -> None:
        for widget in (self.sort_button, self.direction_button):
            widget.setEnabled(not self.criterion)  # the duplicates keep their groups together
        field = self.model.sort_field
        known = field in SORTS or field == "group" or (field == "origin" and self.model.by_account)
        name = t(f"viewer.sort.{field}") if known else t("viewer.sort.column")
        self.sort_button.setText(t("viewer.bar.sort", value=name))
        self.direction_button.setText("↓" if self.model.descending else "↑")
        self.direction_button.setToolTip(
            t("viewer.bar.descending" if self.model.descending else "viewer.bar.ascending"))
        self.details.show_sort(field, self.model.descending)
        self.filter_button.setText(t("viewer.bar.filter", value=t(f"viewer.filter.{self.model.kinds}")))

    def _build_status(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.status = QLabel()
        self.message = QLabel()
        self.message.setStyleSheet(f"color:{ACCENT}; font-weight:600")
        row.addWidget(self.status)
        row.addWidget(self.message, 1, Qt.AlignmentFlag.AlignRight)
        self.message_timer = QTimer(self, singleShot=True, interval=4000)
        self.message_timer.timeout.connect(self.message.clear)
        return row

    def _connect(self, browser: QWidget) -> None:
        self.tree_panel.folder_chosen.connect(self.open_folder)
        self.tree_panel.mode_changed.connect(self.set_folder_mode)
        self.tree_panel.tree.customContextMenuRequested.connect(self._tree_menu)
        self.tree_panel.tree.accepts = self.drop_target_ok
        self.tree_panel.tree.dropped.connect(  # after the drag ends, not inside it
            lambda paths, target: QTimer.singleShot(0, lambda: self.drop_on(paths, target)))
        for view in (self.grid, self.details):
            view.doubleClicked.connect(lambda index: self.activate(index.row()))
            view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            view.customContextMenuRequested.connect(lambda pos, v=view: self._view_menu(v, pos))
            view.selectionModel().selectionChanged.connect(lambda *_: self._on_selection())
            view.selectionModel().currentChanged.connect(lambda *_: self._on_selection())
            for keys, slot in ((Qt.Key.Key_Return, self.activate_current),
                               (Qt.Key.Key_Enter, self.activate_current),
                               (Qt.Key.Key_Backspace, self.go_up),
                               (Qt.Key.Key_Delete, self.delete_selected),
                               (Qt.Key.Key_F2, self.rename_selected)):
                QShortcut(QKeySequence(keys), view, activated=slot,
                          context=Qt.ShortcutContext.WidgetShortcut)
        for keys, slot in (("F5", self.reload), ("Ctrl+I", self.invert_selection), ("Ctrl+Z", self.undo)):
            QShortcut(QKeySequence(keys), browser, activated=slot,
                      context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.grid.zoom.connect(lambda delta: self.slider.setValue(self.slider.value() + delta))
        self.slider.valueChanged.connect(self.set_side)
        self.names_box.toggled.connect(self.set_names)
        self.search.textChanged.connect(self.set_search)
        self.together_box.toggled.connect(lambda _: self.open_folder(self.folder))
        self.details.header().sectionClicked.connect(self.sort_by_column)
        self.preview.open_requested.connect(self.activate_current)
        self.select_box.toggled.connect(self.set_select_mode)
        self.large.delete_requested.connect(lambda entry: self.delete([entry]))
        self.large.undo_requested.connect(self.undo)
        self.large.closed.connect(self._close_large)
        self.large.fullscreen_requested.connect(self.toggle_fullscreen)

    # -- saved layout ------------------------------------------------------
    def _saved(self, name: str, default) -> str:
        return str(self.state.value(name, str(default)))

    def _restore(self) -> None:
        for name, restore in (("geometry", self.restoreGeometry), ("splitter", self.splitter.restoreState),
                              ("header", self.details.header().restoreState)):
            if (value := self.state.value(name)) is not None:
                restore(value)
        self.delegate.side = self.slider.value()
        self.delegate.show_names = self.names_box.isChecked()
        self._show_group_columns()
        self.grid.apply_size()
        visible = self._saved("preview", "1") == "1"
        self.preview.setVisible(visible)
        self.preview_button.setChecked(visible)
        self.set_view(1 if self._saved("view", "0") == "1" else 0)
        self._update_bar_texts()  # the saved header brings its own sort arrow

    def closeEvent(self, event) -> None:
        if self.reindexer is not None:
            self.reindexer.finish()
        self.watcher.stop()
        self.collector.stop()
        self.search_thread.stop()
        self.large.stop()
        self.preview.stop()
        self.lister.stop()
        self.tree_loader.stop()
        self.thumbs.stop()
        if self._database is not None:
            self._database.close()
        if self.isFullScreen():
            self.showMaximized()
        for name, value in (("geometry", self.saveGeometry()), ("splitter", self.splitter.saveState()),
                            ("header", self.details.header().saveState())):
            self.state.setValue(name, value)
        sort_field, descending = self._sort_before or (self.model.sort_field, self.model.descending)
        for name, value in (
            ("folders", self.tree_panel.mode()),
            ("side", self.slider.value()), ("names", int(self.names_box.isChecked())),
            ("view", self.views.currentIndex()), ("preview", int(not self.preview.isHidden())),
            ("dark", int(self.dark)), ("sort", sort_field),
            ("descending", int(descending)), ("together", int(self.together_box.isChecked())),
        ):
            self.state.setValue(name, str(value))
        self.state.sync()
        super().closeEvent(event)

    # -- sections ----------------------------------------------------------
    def in_downloads(self, path: Path) -> bool:
        return Path(path).is_relative_to(self.root)

    def section_root(self, path: Path) -> Path:
        """The tree root ``path`` hangs from (downloads wins when one is inside the other)."""

        if section_of(path):
            return Path(path)
        if not self.in_downloads(path) and self.library and Path(path).is_relative_to(self.library):
            return self.library
        return self.root

    def writable(self) -> bool:
        """What is on screen comes only from the downloads."""

        shown = self.scope if self.category or self.criterion else [self.folder]
        return all(self.in_downloads(f) for f in shown)

    def reload_library(self) -> None:
        """From the database: the connection lives in this thread and the query is short."""

        if self.library is None or self._database is None:
            return
        try:
            self.index = load_library(self._database, self.library)
        except sqlite3.Error as exc:
            self.toast(t("viewer.library.error", error=exc))
            return
        self._fill_library()

    def _fill_library(self) -> None:
        if self.index is None:
            return
        mode = self.tree_panel.mode()
        for number, section in enumerate(SECTIONS, 1):
            self.tree_panel.fill(number, section_tree(
                self.index, section, t(f"viewer.section.{section}"), mode))
        label = t("viewer.library" if self.index.online else "viewer.library.offline")
        self.tree_panel.fill(len(SECTIONS) + 1, library_tree(self.index, label, mode))
        self._mark_tree()

    def set_folder_mode(self, _mode: str) -> None:
        self._fill_library()
        if self.writable():
            return
        self._show_again()

    def _show_again(self) -> None:
        """What is on screen, read again from the start."""

        if self.criterion:
            self.find_duplicates(self.criterion, self.scope)
        elif self.category:
            self.show_only(self.category, self.scope)
        else:
            self.open_folder(self.folder)

    def deletable(self, entries: list[Entry]) -> bool:
        """For the buttons and menus; ``delete`` checks every file again."""

        if not entries:
            return False
        if self.in_downloads(entries[0].path):
            return True
        if self.library_trash is None:
            return False
        return not entries[0].is_dir or self._account_folder(entries[0].path)  # ``delete`` checks all

    def _account_folder(self, path: Path) -> bool:
        """An account folder of the library, or one of its media sub-folders, with no file in it."""

        self.library_trash.load_accounts()
        account = self.library_trash.account_of(path / "_")
        if account is None:
            return False
        folder = path_key(account[2])
        if path_key(path) != folder and not (
                path_key(path.parent) == folder and path.name.lower() in SUBFOLDERS):
            return False
        return not any(not is_residual(name) for _, _, names in os.walk(path) for name in names)

    def _set_read_only(self) -> None:
        """Without the catalog the library cannot be changed."""

        self.large.delete_button.setVisible(self.writable() or self.library_trash is not None)
        self.delete_button.setEnabled(False)

    # -- requests from the app ----------------------------------------------
    def show_folder(self, path: Path) -> None:
        """Go to ``path``, leaving the large view."""

        if not path.is_dir():
            self.toast(t("viewer.gone"))
            return
        if self.pages.currentWidget() is self.large:
            self.large.close_view()
        self.search.clear()
        self.open_folder(path)

    def listen(self, requests: Path) -> None:
        self._requests = Path(requests)
        self._request_timer = QTimer(self, interval=400)
        self._request_timer.timeout.connect(self._read_request)
        self._request_timer.start()

    def _read_request(self) -> None:
        try:
            wanted = self._requests.read_text(encoding="utf-8").strip()
            self._requests.unlink()
        except OSError:
            return
        self.setWindowState((self.windowState() & ~Qt.WindowState.WindowMinimized)
                            | Qt.WindowState.WindowActive)
        self.raise_()
        self.activateWindow()
        if wanted:
            self.show_folder(Path(wanted))

    # -- listing -----------------------------------------------------------
    def current_view(self):
        return self.views.currentWidget()

    def open_folder(self, path: Path) -> None:
        self.thumbs.cancel()
        self._leave_duplicates()
        self._leave_show_only()
        self.folder = Path(path)
        self.model.set_entries([])
        self.tree_panel.select_path(self.folder)
        self._set_read_only()
        self._update_crumbs()
        self._list(keep=False)

    def refresh(self) -> None:
        """Something changed on disk: list again without losing the place."""

        if self.criterion:  # a search is only run again when asked (F5)
            self.reload_tree()
            return
        if section_of(self.folder) and not self.category:
            self.open_folder(self.folder)
            return
        if self.category and any(f.is_dir() for f in self.scope):
            self.scope = [f for f in self.scope if f.is_dir()]
            if self._listing:
                self._changed_again = True
            else:
                self._collect(keep=True)
            self.reload_tree()
            return
        folder, top = self.folder, self.section_root(self.folder)
        while folder != top and not folder.is_dir() and folder.parent != folder:
            folder = folder.parent
        if not folder.is_dir() and top != self.root:  # G: went away
            folder = self.root
        if folder != self.folder or self.category:
            if self.pages.currentWidget() is self.large:
                self.large.close_view()
            self.open_folder(folder)
        elif self._listing:
            self._changed_again = True
        else:
            self._list(keep=True)
        self.reload_tree()

    def _on_disk_change(self) -> None:
        """Only the downloads are watched: the library is listed again with F5."""

        if self.writable():
            self.refresh()
        else:
            self.reload_tree()

    def reload(self) -> None:
        self.thumbs.clear()
        self.reload_library()
        if self.criterion:
            self.find_duplicates(self.criterion, self.scope)
        elif self.category:
            self.show_only(self.category, self.scope)
        elif not section_of(self.folder) and not self.folder.is_dir():
            self.refresh()
        else:
            self.open_folder(self.folder)
        self.reload_tree()

    def reload_tree(self) -> None:
        root, label = self.root, t("viewer.downloads")
        self.tree_loader.cancel()
        self.tree_loader.submit(None, lambda: build_tree(root, label))

    def _on_tree(self, _tag, node, error) -> None:
        if node is not None and not error:
            self.tree_panel.fill(0, node)
            self._mark_tree()

    def _list(self, keep: bool) -> None:
        self._listing_token += 1
        self._listing, self._changed_again = True, False
        folder, together = self.folder, self.together_box.isChecked()
        self.lister.cancel()
        if section := section_of(folder):  # from the catalog: nothing to read from disk
            self._listing = False
            index, mode = self.index, self.tree_panel.mode()
            self._apply(section_entries(index, section, mode) if index else [], keep)
            return
        hidden = None
        if not self.in_downloads(folder):
            hidden = hidden_keys(self.index, self.tree_panel.mode()) if self.index else set()
            if is_hidden(folder, hidden):  # opened on purpose: show what it has
                hidden = set()
        self.lister.submit((self._listing_token, keep), lambda: (
            list_folder(folder, together) if hidden is None
            else visible(list_folder(folder, together), hidden)))
        if not keep:
            self.status.setText(t("viewer.loading"))

    def _on_listed(self, tag, entries, error) -> None:
        token, keep = tag
        if token != self._listing_token:
            return
        self._listing = False
        if self._changed_again:
            QTimer.singleShot(0, lambda: self._list(keep=True))
        self._apply(entries or [], keep)

    def _apply(self, entries: list[Entry], keep: bool) -> None:
        before = {e.key: e.signature for e in self.model.entries}
        after = {e.key: e.signature for e in entries}
        if keep and before == after:
            return
        for key, signature in before.items():
            if after.get(key) != signature:
                self.thumbs.forget(key)
        if keep:
            self._replace_keeping_place(entries)
        else:
            self.model.set_entries(entries)
            self.grid.apply_size()
            if not self.root.is_dir():
                self.toast(t("viewer.missing_folder", path=self.root))
        self._on_selection()
        if self.pages.currentWidget() is self.large:
            self.large.sync()

    # -- show only -----------------------------------------------------------
    def show_only(self, category: str, folders: list[Path] | None = None) -> None:
        """All the files of ``category`` below ``folders``: by default the selected ones, else
        the ones already being shown, else the open folder."""

        folders = folders or [e.path for e in self.selected() if e.is_dir]
        folders = list(folders or (self.scope if self.category or self.criterion else [self.folder]))
        self._leave_duplicates()
        if len(folders) == 1:
            self.folder = folders[0]
        if self._sort_before is None:
            self._sort_before = (self.model.sort_field, self.model.descending)
        # by account, so that each batch goes at the end
        self.model.sort_field, self.model.descending = "origin", False
        self.thumbs.cancel()
        self.lister.cancel()
        self.search.clear()
        self.category, self.scope = category, folders
        self.model.by_account = True
        self.model.set_entries([])
        self.tree_panel.tree.blockSignals(True)
        self.tree_panel.tree.setCurrentItem(None)
        self.tree_panel.tree.blockSignals(False)
        self.account_sort.setVisible(True)
        self._update_crumbs()
        self._update_bar_texts()
        self._set_read_only()
        self._collect(keep=False)

    def _leave_show_only(self) -> None:
        if not self.category:
            return
        self.collector.cancel()
        self.category, self.scope, self._progress = "", [], ""
        self._give_back_order()

    def _give_back_order(self) -> None:
        self.model.by_account = False
        self.account_sort.setVisible(False)
        if self._sort_before:
            (self.model.sort_field, self.model.descending), self._sort_before = self._sort_before, None
        self._update_bar_texts()

    # -- duplicates ----------------------------------------------------------
    def _duplicates_menu(self, menu: QMenu, folders: list[Path] | None) -> QMenu:
        for criterion in CRITERIA:
            menu.addAction(t(f"viewer.duplicates.by_{criterion}"),
                           lambda _=False, c=criterion: self.find_duplicates(c, folders))
        return menu

    def find_duplicates(self, criterion: str, folders: list[Path] | None = None) -> None:
        """Below ``folders``: by default the selected ones, else what is being shown."""

        folders = folders or [e.path for e in self.selected() if e.is_dir]
        searching = self.category or self.criterion
        folders = list(folders or (self.scope if searching else [self.folder]))
        kind = self.category or (self._searched if self.criterion else None) or None
        if len({self.in_downloads(f) for f in folders}) > 1:
            self.toast(t("viewer.duplicates.mixed"))
            return
        if len(folders) == 1:
            self.folder = folders[0]
        if self.pages.currentWidget() is self.large:
            self.large.close_view()
        self.thumbs.cancel()
        self.lister.cancel()
        self.collector.cancel()
        self.search.clear()
        self._forget_results()
        self.category, self._progress, self._summary = "", "", ""
        self.criterion, self.scope, self._searched = criterion, folders, kind
        if self._sort_before is None:
            self._sort_before = (self.model.sort_field, self.model.descending)
        self.model.sort_field, self.model.descending = "group", False
        self.model.by_account = True
        self.account_sort.setVisible(False)
        self.model.set_entries([])
        self.delegate.groups = True
        self._show_group_columns()
        self.tree_panel.tree.blockSignals(True)
        self.tree_panel.tree.setCurrentItem(None)
        self.tree_panel.tree.blockSignals(False)
        self._update_crumbs()
        self._update_bar_texts()
        self._set_read_only()
        self.grid.apply_size()

        self._listing_token += 1
        self._listing, self._changed_again = True, False
        self.status.setText(t("viewer.duplicates.searching"))
        self.cancel_button.show()
        if self.in_downloads(folders[0]):
            root = base = self.root
            source = lambda cancelled: collect(folders, kind, root, cancelled)  # noqa: E731
        else:
            base = self.library
            units = library_units(self.index, folders, self.tree_panel.mode()) if self.index else []
            source = lambda cancelled: collect_units(units, kind, cancelled)  # noqa: E731
        self._finder = Finder(criterion, base)
        self.search_thread.start(self._listing_token, source, self._finder, self._hash_path)

    def _on_search_progress(self, token: int, number: int, total: int, files: int) -> None:
        if token == self._listing_token and self.criterion:
            key = "viewer.duplicates.progress" if total else "viewer.duplicates.grouping"
            self.status.setText(t(key, number=number, total=total, files=files))

    def _on_planned(self, token: int, plan, error: str) -> None:
        """The folders are read; the content is compared only if it is not too much, or if agreed."""

        if token != self._listing_token or not self.criterion:
            return
        if plan is None:
            self._on_searched(token, None, error)
            return
        if plan.bytes_max > CONFIRM_BYTES and not self.ask(t(
                "viewer.duplicates.plan", files=plan.files, cached=plan.cached, to_read=plan.to_read,
                least=human_size(plan.bytes_min), most=human_size(plan.bytes_max))):
            self.cancel_search()
            return
        self.status.setText(t("viewer.duplicates.comparing"))
        self.search_thread.compare(token, self._finder, self._hash_path)

    def _on_hashing(self, token: int, stage: int, done: int, total: int, read: int) -> None:
        if token == self._listing_token and self.criterion:
            self.status.setText(t("viewer.duplicates.hashing", stage=stage, done=done, total=total,
                                  size=human_size(read)))

    def _on_searched(self, token: int, result, error: str) -> None:
        if token != self._listing_token or not self.criterion:
            return
        self._listing = False
        self.cancel_button.hide()
        if result is None:
            self._summary = t("viewer.duplicates.failed", error=error)
        else:
            self._found = result
            self._show_results()
            if not result.groups:
                self.toast(t("viewer.duplicates.none"))
        self._on_selection()

    def _current_results(self):
        return self._found.without(self._dup_gone)

    def _show_results(self) -> None:
        shown = self._current_results()
        self._summary = self._summary_of(shown)
        self.model.set_entries(shown.entries)
        self.grid.apply_size()
        self.mark_button.setVisible(self.criterion in MARKABLE and bool(shown.spare))

    def _results_changed(self) -> None:
        """After deleting from the results: take off the files that are alone now."""

        shown = self._current_results()
        left = {e.key for e in shown.entries}
        self.model.remove({e.key for e in self.model.entries if e.key not in left})
        self._summary = self._summary_of(shown)
        self.mark_button.setVisible(self.criterion in MARKABLE and bool(shown.spare))
        self.grid.apply_size()
        self.grid.viewport().update()
        self._on_selection()
        if self.pages.currentWidget() is self.large:
            self.large.sync()

    def mark_spare(self) -> None:
        """Select what is left over; nothing is deleted."""

        if self.criterion not in MARKABLE or self._found is None:
            return
        keys = {e.key for e in self._current_results().spare}
        if not self.select_box.isChecked():  # a click must not lose the marks
            self.select_box.setChecked(True)
            self._marked_mode = True
        self.current_view().clearSelection()
        self._select_keys(keys)
        self._on_selection()
        self.toast(t("viewer.duplicates.marked", count=len(self.selected())))

    def _forget_results(self) -> None:
        self._found, self._dup_gone = None, set()
        self.mark_button.hide()
        if self._marked_mode:
            self._marked_mode = False
            self.select_box.setChecked(False)

    def _summary_of(self, result) -> str:
        spare = result.spare
        parts = [t("viewer.duplicates.found", groups=len(result.groups), files=result.files),
                 t("viewer.duplicates.spare", count=len(spare),
                   size=human_size(sum(e.size for e in spare)))]
        if result.cross_groups:
            parts.append(t("viewer.duplicates.cross_groups", count=result.cross_groups))
        if self.criterion == "media_id" and result.without_id:
            parts.append(t("viewer.duplicates.without_id", count=result.without_id))
        if result.unread:
            parts.append(t("viewer.duplicates.unread", count=result.unread))
        return " · ".join(parts)

    def cancel_search(self) -> None:
        if self.criterion:
            self.open_folder(self.folder)

    def _leave_duplicates(self) -> None:
        if not self.criterion:
            return
        self.search_thread.cancel()
        self.cancel_button.hide()
        self._finder = None
        self._forget_results()
        self.criterion, self.scope, self._summary, self._searched = "", [], "", None
        self.delegate.groups = False
        self._show_group_columns()
        self.grid.apply_size()
        self._give_back_order()

    def _show_group_columns(self) -> None:
        for column in DUPLICATE_COLUMNS:
            self.details.setColumnHidden(column, not self.criterion)
            if self.criterion and self.details.columnWidth(column) < 60:
                self.details.setColumnWidth(column, COLUMNS[column][2])

    def _collect(self, keep: bool) -> None:
        self._listing_token += 1
        self._listing, self._changed_again = True, False
        self._gathered, self._keeping = [], keep
        if not keep:
            self.status.setText(t("viewer.loading"))
        folders, category = list(self.scope), self.category
        if all(self.in_downloads(f) for f in folders):
            root = self.root
            source = lambda cancelled: collect(folders, category, root, cancelled)  # noqa: E731
        else:
            units = library_units(self.index, folders, self.tree_panel.mode()) if self.index else []
            source = lambda cancelled: collect_units(units, category, cancelled)  # noqa: E731
        self.collector.start(self._listing_token, source)

    def _on_batch(self, token: int, entries: list, number: int, total: int) -> None:
        if token != self._listing_token or not self.category:
            return
        self._gathered += entries
        if self._keeping:  # a refresh replaces the list once, when it has everything
            return
        self._progress = t("viewer.show.progress", number=number, total=total)
        # Each insertion lays the whole list out again: add in blocks that grow with it.
        if len(self._gathered) * 4 >= len(self.model.entries):
            self._add_gathered()
        self._on_selection()

    def _add_gathered(self) -> None:
        if not self._gathered:
            return
        few = len(self.model.rows) < 50
        self.model.append(self._gathered)
        self._gathered = []
        if few:  # the column width only depends on the count while there are few
            self.grid.apply_size()
        if self.pages.currentWidget() is self.large:
            self.large.sync()

    def _on_collected(self, token: int) -> None:
        if token != self._listing_token or not self.category:
            return
        self._listing, self._progress = False, ""
        if self._keeping:
            self._apply(self._gathered, keep=True)
            self._gathered = []
        else:
            self._add_gathered()
            if not self.model.in_order:  # another order was chosen, or the walk was not by account
                self._reorder()
        self._on_selection()
        if self._changed_again:
            QTimer.singleShot(0, self.refresh)

    def _mark_tree(self) -> None:
        if not self.category and not self.criterion:
            self.tree_panel.select_path(self.folder)

    def _show_menu(self, menu: QMenu, folders: list[Path] | None) -> QMenu:
        for category in CATEGORIES:
            menu.addAction(t(f"viewer.show.{category}"),
                           lambda _=False, c=category: self.show_only(c, folders))
        return menu

    def _replace_keeping_place(self, entries: list[Entry]) -> None:
        view = self.current_view()
        selected = {e.key for e in self.selected()}
        index = view.currentIndex()
        current = self.model.rows[index.row()].key if index.isValid() else None
        scroll = view.verticalScrollBar().value()
        self.model.set_entries(entries)
        self.grid.apply_size()
        if current and (row := self.model.row_of(current)) >= 0:
            view.selectionModel().setCurrentIndex(self.model.index(row, 0),
                                                  QItemSelectionModel.SelectionFlag.NoUpdate)
        self._select_keys(selected)
        QTimer.singleShot(0, lambda: view.verticalScrollBar().setValue(scroll))

    def _update_crumbs(self) -> None:
        while self.crumbs.count():
            widget = self.crumbs.takeAt(0).widget()
            if widget:
                widget.hide()
                widget.deleteLater()
        top = self.section_root(self.folder)
        section = section_of(top)
        name = (f"viewer.section.{section}" if section
                else "viewer.downloads" if top == self.root else "viewer.library")
        parts = [(t(name), top)]
        if not section and self.folder.is_relative_to(top):
            path = top
            for name in self.folder.relative_to(top).parts:
                path = path / name
                parts.append((name, path))
        if self.category:
            label = t(f"viewer.show.{self.category}")
            if len(self.scope) > 1:
                label += " " + t("viewer.show.folders", count=len(self.scope))
            elif path_key(self.scope[0]) != path_key(self.folder):
                label += f" · {self.scope[0].name}"  # the folder itself is already in the path
            parts.append((label, None))
        if self.criterion:
            label = t("viewer.duplicates.title", criterion=t(f"viewer.duplicates.by_{self.criterion}"))
            if self._searched:
                label += " · " + t(f"viewer.show.{self._searched}")
            if len(self.scope) > 1:
                label += " " + t("viewer.show.folders", count=len(self.scope))
            elif path_key(self.scope[0]) != path_key(self.folder):
                label += f" · {self.scope[0].name}"
            parts.append((label, None))
        for number, (label, path) in enumerate(parts):
            if number:
                self.crumbs.addWidget(QLabel("›"))
            button = QPushButton(label, flat=True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if path is None:
                button.setEnabled(False)
            else:
                button.clicked.connect(lambda _=False, p=path: self.open_folder(p))
            self.crumbs.addWidget(button)
        self.crumbs.addStretch(1)

    # -- navigation --------------------------------------------------------
    def go_up(self) -> None:
        if self.category or self.criterion:
            self.open_folder(self.folder)
        elif path_key(self.folder) != path_key(self.section_root(self.folder)):
            self.open_folder(self.folder.parent)

    def activate(self, row: int) -> None:
        if not 0 <= row < len(self.model.rows):
            return
        entry = self.model.rows[row]
        if entry.is_dir:
            self.search.clear()
            self.open_folder(entry.path)
            return
        self.pages.setCurrentWidget(self.large)
        self.large.show_row(row)
        self.large.setFocus()

    def activate_current(self) -> None:
        self.activate(self.current_view().currentIndex().row())

    def _close_large(self) -> None:
        if self.isFullScreen():
            self.toggle_fullscreen()
        entry, self.large.entry = self.large.entry, None
        self.pages.setCurrentIndex(0)
        row = self.model.row_of(entry.key) if entry else -1
        if row < 0:
            row = min(self.large.row, len(self.model.rows) - 1)
        if row >= 0:
            index = self.model.index(row, 0)
            self.current_view().setCurrentIndex(index)
            self.current_view().scrollTo(index)
        self.current_view().setFocus()

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showMaximized() if self._was_maximized else self.showNormal()
        elif self.pages.currentWidget() is self.large:
            self._was_maximized = self.isMaximized()
            self.showFullScreen()

    # -- selection ---------------------------------------------------------
    def selected(self) -> list[Entry]:
        rows: set[int] = set()
        for span in self.current_view().selectionModel().selection():
            rows.update(range(span.top(), span.bottom() + 1))
        return [self.model.rows[r] for r in sorted(rows) if r < len(self.model.rows)]

    def _select_keys(self, keys: set[str]) -> None:
        """Select those entries, grouping contiguous rows (fast with thousands)."""

        rows = sorted(r for r in (self.model.row_of(k) for k in keys) if r >= 0)
        selection = QItemSelection()
        start = 0
        for i in range(1, len(rows) + 1):
            if i == len(rows) or rows[i] != rows[i - 1] + 1:
                selection.select(self.model.index(rows[start], 0), self.model.index(rows[i - 1], 0))
                start = i
        flags = QItemSelectionModel.SelectionFlag.ClearAndSelect
        if self.current_view() is self.details:
            flags |= QItemSelectionModel.SelectionFlag.Rows
        self.current_view().selectionModel().select(selection, flags)

    def invert_selection(self) -> None:
        chosen = {e.key for e in self.selected()}
        self._select_keys({e.key for e in self.model.rows} - chosen)
        self._on_selection()

    def _on_selection(self) -> None:
        chosen = self.selected()
        text = t("viewer.status.items", count=len(self.model.rows))
        if chosen:
            text += " · " + t("viewer.status.selected", count=len(chosen))
        text += " · " + human_size(sum(e.size for e in chosen) if chosen else self.model.size)
        if self._progress:
            text += " · " + self._progress
        if self.criterion:
            if self._listing:
                return  # the progress of the search is there
            text = " · ".join(p for p in (text, self._summary) if p)
        self.status.setText(text)
        self.delete_button.setEnabled(self.deletable(chosen))
        self.move_button.setEnabled(self.renamable(chosen) or self.library_selection_movable(chosen))
        self.rename_button.setEnabled(self.renamable(chosen))
        index = self.current_view().currentIndex()
        entry = self.model.rows[index.row()] if 0 <= index.row() < len(self.model.rows) else None
        if self.preview.isHidden():
            entry = None
        shown = self.preview.entry
        if (entry is None) != (shown is None) or (
                entry and (entry.key, entry.signature) != (shown.key, shown.signature)):
            self.preview.show_entry(entry)

    def set_select_mode(self, on: bool) -> None:
        mode = (QAbstractItemView.SelectionMode.MultiSelection if on
                else QAbstractItemView.SelectionMode.ExtendedSelection)
        self.grid.setSelectionMode(mode)
        self.details.setSelectionMode(mode)
        self.delegate.checks = on
        if not on:
            self.current_view().clearSelection()
        self.grid.viewport().update()

    # -- delete and trash ---------------------------------------------------
    def ask(self, text: str) -> bool:
        answer = QMessageBox.question(self, t("viewer.delete.title"), text)
        return answer == QMessageBox.StandardButton.Yes

    def _confirm_delete(self, entries: list[Entry]) -> bool:
        """Only asks for whole folders and for media that cannot be remembered."""

        lines = []
        folders = [e for e in entries if e.is_dir]
        if folders:
            files = [f for e in folders for f in e.path.rglob("*") if f.is_file()]
            if files:
                lines.append(t("viewer.delete.folders", count=len(folders), files=len(files),
                               size=human_size(sum(f.stat().st_size for f in files))))
        unknown = self.trash.without_media_id(entries)
        if unknown:
            lines.append(t("viewer.delete.no_id", count=len(unknown)))
        return not lines or self.ask("\n\n".join([*lines, t("viewer.delete.to_trash")]))

    def delete_selected(self) -> None:
        self.delete(self.selected())

    def delete(self, entries: list[Entry]) -> None:
        if not entries:
            return
        if self.criterion:
            self._delete_duplicates(entries)
            return
        if all(self.in_downloads(e.path) for e in entries):
            if self._confirm_delete(entries):
                self._delete_with(self.trash, entries, "")
                self.refresh()
            return
        if self.library_trash is None or any(self.in_downloads(e.path) for e in entries):
            self.toast(t("viewer.delete.read_only"))
            return
        if all(e.is_dir for e in entries):
            self._delete_library_folders(entries)
            return
        if any(e.is_dir for e in entries):  # before reading anything
            self.toast(t("viewer.delete.library_folders"))
            return
        if allowed := self._confirm_library_delete(entries):
            result = self._delete_with(self.library_trash, allowed, LIBRARY_REF)
            self._reindex()
            if result.pruned:
                self._after_folders()

    def _delete_duplicates(self, entries: list[Entry]) -> None:
        """Only with the copy that stays still there, and without discarding what remains."""

        if self._found is None:
            return
        library = not self.in_downloads(entries[0].path)
        if library and self.library_trash is None:
            self.toast(t("viewer.delete.read_only"))
            return
        checked = review(self._current_results(), {e.key for e in entries})
        if not checked.allowed:
            if checked.refused:
                name, reason = checked.refused[0]
                self.toast(t("viewer.delete.skipped", name=name, reason=t(f"viewer.reason.{reason}")))
            return
        notes = []
        if checked.emptied:
            notes.append(t("viewer.duplicates.emptied", count=checked.emptied))
        if checked.refused:
            reasons = sorted({t(f"viewer.reason.{reason}") for _, reason in checked.refused})
            notes.append(t("viewer.duplicates.refused", count=len(checked.refused),
                           reasons=", ".join(reasons)))
        allowed = checked.allowed
        if library:
            allowed = self._confirm_library_delete(allowed, notes)
        elif len(allowed) > 1 or notes or self.trash.without_media_id(allowed):
            lines = [t("viewer.duplicates.delete", count=len(allowed),
                       size=human_size(sum(e.size for e in allowed))), *notes]
            if unknown := self.trash.without_media_id(allowed):
                lines.append(t("viewer.delete.no_id", count=len(unknown)))
            if not self.ask("\n\n".join([*lines, t("viewer.delete.to_trash")])):
                return
        if not allowed:
            return
        service = self.library_trash if library else self.trash
        with self._busy(t("viewer.delete.working", count=len(allowed))):
            result = self._delete_with(service, allowed, LIBRARY_REF if library else "", checked.kept)
        self._dup_gone |= {path_key(p) for p in result.deleted}
        self._forget_hashes(result.deleted)
        self._results_changed()
        if library:
            self._reindex()
            if result.pruned:
                self._after_folders()

    def _forget_hashes(self, paths: list[Path]) -> None:
        """They are in the trash now: their hashes are of no use."""

        if self.criterion == CONTENT:
            self._forget_paths(paths)

    def _forget_paths(self, paths: list[Path]) -> None:
        if not self._hash_path.exists():
            return
        try:
            store = HashStore(self._hash_path)
            try:
                store.forget([path_key(p) for p in paths])
            finally:
                store.close()
        except sqlite3.Error:  # only a cache
            pass

    @contextmanager
    def _busy(self, text: str):
        """Thousands of files take a while: say so instead of just not answering."""

        self.status.setText(text)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
        try:
            yield
        finally:
            QApplication.restoreOverrideCursor()

    def _delete_library_folders(self, entries: list[Entry]) -> None:
        """Empty folders: nothing goes to the trash, the operation is journaled and can be undone."""

        prunes, skipped = self.library_trash.empty_folders(entries)
        if not prunes:
            name, reason = skipped[0]
            self.toast(t("viewer.delete.skipped", name=name, reason=t(f"viewer.reason.{reason}")))
            return
        folders = [folder for prune in prunes for folder in prune.folders]
        lines = [t("viewer.delete.folders", count=len(folders)), self._short([f"  {f}" for f in folders])]
        lines += self._card_lines(prunes)
        if skipped:
            lines.append(t("viewer.delete.left", count=len(skipped)))
        if not self.ask("\n\n".join(lines)):
            return
        removed, groups = self.library_trash.remove_folders(prunes)
        if removed:
            self._undo.append([FOLDER_REF + group for group in groups])
            self._drop_from_view(removed, None)
            self.toast(" · ".join((t("viewer.delete.pruned", count=len(removed)), t("viewer.delete.undo_hint"))))
        self._show_warnings()
        self._reindex()
        self._after_folders()

    @staticmethod
    def _short(lines: list[str], limit: int = 8) -> str:
        return "\n".join(lines[:limit]) + ("\n  …" if len(lines) > limit else "")

    def _card_lines(self, prunes: list) -> list[str]:
        lines = []
        for card, key in ((DELETE_CARD, "viewer.delete.card_off"), ("keep", "viewer.delete.card_kept")):
            if names := [f"  @{p.username}" for p in prunes if p.card == card]:
                lines.append(t(key, count=len(names)) + "\n" + self._short(names))
        return lines

    def _show_warnings(self) -> None:
        if warnings := self.library_trash.warnings:
            self.toast(t("viewer.delete.folder_failed", error=warnings[0]))
            warnings.clear()

    def _after_folders(self) -> None:
        """Library folders disappeared or came back: the tree, and the place we are standing on."""

        self.reload_library()
        if self.writable() or self.criterion:
            return
        if self.category:
            self.scope = [f for f in self.scope if section_of(f) or f.is_dir()]
            return
        if section_of(self.folder) or self.folder.is_dir():
            return
        folder = self.folder
        while folder != self.library and not folder.is_dir() and folder.parent != folder:
            folder = folder.parent
        if self.pages.currentWidget() is self.large:
            self.large.close_view()
        self.open_folder(folder)

    def _confirm_library_delete(self, entries: list[Entry], notes: list[str] = ()) -> list[Entry]:
        """The preview of what will move and where; the files to delete, or none."""

        allowed, skipped, accounts = self.library_trash.plan(entries)
        if not allowed:
            name, reason = skipped[0]
            self.toast(t("viewer.delete.skipped", name=name, reason=t(f"viewer.reason.{reason}")))
            return []
        lines = [t("viewer.delete.library", count=len(allowed),
                   size=human_size(sum(e.size for e in allowed)), accounts=len(accounts))]
        lines += notes
        most = sorted(accounts.items(), key=lambda item: -item[1])
        lines.append("\n".join(f"  @{name}: {count}" for name, count in most[:8])
                     + ("\n  …" if len(most) > 8 else ""))
        lines.append("\n".join(f"  {e.name}" for e in allowed[:5]) + ("\n  …" if len(allowed) > 5 else ""))
        if unknown := self.library_trash.without_media_id(allowed):
            lines.append(t("viewer.delete.no_id", count=len(unknown)))
        if skipped:
            lines.append(t("viewer.delete.left", count=len(skipped)))
        if prunes := self.library_trash.preview_prunes(allowed):
            folders = [f"  {folder}" for prune in prunes for folder in prune.folders]
            lines.append(t("viewer.delete.will_prune", count=len(folders)) + "\n" + self._short(folders))
            lines += self._card_lines(prunes)
        lines.append(t("viewer.delete.library_trash", path=self.library_trash.trash))
        return allowed if self.ask("\n\n".join(lines)) else []

    def _delete_with(self, service: TrashService, entries: list[Entry], prefix: str,
                     kept: set[tuple[str, str]] = frozenset()):
        keys = {e.key for e in entries}
        rows = [r for r in (self.model.row_of(k) for k in keys) if r >= 0]
        large_open = self.pages.currentWidget() is self.large
        if large_open:
            self.large.release()
        result = service.delete(entries, kept=kept)
        if result.refs:
            self._undo.append([prefix + ref for ref in result.refs])
            self._drop_from_view(result.deleted + result.pruned, min(rows) if rows else None)
        elif large_open:
            self.large.show_row(self.large.row)
        self.toast(self._delete_message(result))
        if service is self.library_trash:
            self._show_warnings()
        return result

    def _reindex(self) -> None:
        affected, self.library_trash.affected = self.library_trash.affected, set()
        self.reindexer.schedule(affected)

    def _on_reindexed(self, error: str) -> None:
        if error:
            self.toast(t("viewer.library.index_failed", error=error))
            return
        try:
            self.index = load_library(self._database, self.library)
        except sqlite3.Error:
            return
        mode = self.tree_panel.mode()
        self.tree_panel.update_counts(
            [section_tree(self.index, s, "", mode) for s in SECTIONS]
            + [library_tree(self.index, "", mode)])

    def _drop_from_view(self, deleted: list[Path], row: int | None) -> None:
        """Take them off the list at once and stand on the next element."""

        gone = {path_key(p) for p in deleted}
        self.thumbs.cancel()
        for key in gone:
            self.thumbs.forget(key)
        scroll = self.current_view().verticalScrollBar().value()
        self.model.remove(gone)
        self.grid.apply_size()
        if row is not None and self.model.rows:
            index = self.model.index(min(row, len(self.model.rows) - 1), 0)
            flags = (QItemSelectionModel.SelectionFlag.NoUpdate if self.select_box.isChecked()
                     else QItemSelectionModel.SelectionFlag.ClearAndSelect
                     | QItemSelectionModel.SelectionFlag.Rows)
            self.current_view().selectionModel().setCurrentIndex(index, flags)
        view = self.current_view()
        QTimer.singleShot(0, lambda: view.verticalScrollBar().setValue(scroll))
        self._on_selection()
        if self.pages.currentWidget() is self.large:
            self.large.sync()

    def _delete_message(self, result) -> str:
        parts = []
        if result.refs:
            parts.append(t("viewer.delete.done", count=len(result.refs)))
            if result.pruned:
                parts.append(t("viewer.delete.pruned", count=len(result.pruned)))
            parts.append(t("viewer.delete.undo_hint"))
        if result.skipped:
            name, reason = result.skipped[0]
            parts.append(t("viewer.delete.skipped", name=name, reason=t(f"viewer.reason.{reason}")))
            if len(result.skipped) > 1:
                parts.append(t("viewer.delete.skipped_more", count=len(result.skipped) - 1))
        if result.warnings:
            parts.append(t("viewer.delete.no_record"))
        return " · ".join(parts)

    def undo(self) -> None:
        if not self._undo:
            self.toast(t("viewer.undo.nothing"))
            return
        refs = self._undo.pop()
        with self._busy(t("viewer.restore.working", count=len(refs))):
            self.restore(refs)

    def restore(self, refs: list[str]) -> None:
        downloads = [r for r in refs if not r.startswith(LIBRARY_REF)]
        library = [r.removeprefix(LIBRARY_REF) for r in refs if r.startswith(LIBRARY_REF)]
        downloads = [r for r in downloads if not r.startswith((FOLDER_REF, MOVE_REF))]
        if renames := [r.removeprefix(RENAME_REF) for r in refs if r.startswith(RENAME_REF)]:
            self._undo_renames(renames)
            return
        if files := [r.removeprefix(FILES_REF) for r in refs if r.startswith(FILES_REF)]:
            self._undo_files(files)
            return
        if conversions := [r.removeprefix(CONVERT_REF) for r in refs if r.startswith(CONVERT_REF)]:
            self._undo_conversions(conversions)
            return
        if moves := [r.removeprefix(MOVE_REF) for r in refs if r.startswith(MOVE_REF)]:
            self._undo_moves(moves)
            return
        if groups := [r.removeprefix(FOLDER_REF) for r in refs if r.startswith(FOLDER_REF)]:
            self._restore_folders(groups)
            return
        result = self.trash.restore(downloads)
        if library and self.library_trash is not None:
            if self.library_trash.running():
                self.toast(t("viewer.reason.busy"))
                return
            other = self.library_trash.restore(library)
            result.restored += other.restored
            result.failed += other.failed
            self._reindex()
            self._show_warnings()
            self.reload_library()  # a restored file can bring its folder and card back
        done = set(refs)
        for operation in self._undo:
            operation[:] = [r for r in operation if r not in done]
        self._undo = [operation for operation in self._undo if operation]
        if result.failed:
            self.toast(t("viewer.restore.failed", names=", ".join(result.failed[:3])))
        else:
            self.toast(t("viewer.restore.done", count=len(refs)))
        if self.criterion:
            if self._found is not None:
                self._dup_gone -= {path_key(p) for p in result.restored}
                self._show_results()
                self._on_selection()
        elif library and not self.writable():  # the library is not watched: list it again
            if self.category:
                self.show_only(self.category, self.scope)
            else:
                self.open_folder(self.folder)
        else:
            self.refresh()

    def _restore_folders(self, groups: list[str]) -> None:
        if self.library_trash.running():
            self.toast(t("viewer.reason.busy"))
            return
        done = sum(self.library_trash.undo_folders(group) for group in reversed(groups))
        if done:
            self.toast(t("viewer.restore.folders", count=done))
        self._show_warnings()
        self.reload_library()
        if not self.writable():
            if self.category:
                self.show_only(self.category, self.scope)
            else:
                self.open_folder(self.folder)

    # -- rename files (feat-uc2-45 and 46) -------------------------------------
    def renamable(self, entries: list[Entry]) -> bool:
        """Files of one tree, outside the duplicates view (its results would no longer be true)."""

        if not entries or self.criterion or any(e.is_dir for e in entries):
            return False
        downloads = {self.in_downloads(e.path) for e in entries}
        return downloads == {True} or (downloads == {False} and "l" in self.renamers)

    def _renamer_of(self, entry: Entry) -> tuple[str, FileRenamer]:
        tag = "d" if self.in_downloads(entry.path) else "l"
        if tag == "l":
            self.library_trash.load_accounts()
        return tag, self.renamers[tag]

    def rename_selected(self) -> None:
        chosen = self.selected()
        if not self.renamable(chosen):
            return
        if len(chosen) == 1:
            self.rename(chosen[0])
        else:
            self.rename_many(chosen)

    def rename(self, entry: Entry, initial: str = "", select_extension: bool = False) -> None:
        if not self.renamable([entry]):
            return
        tag, renamer = self._renamer_of(entry)
        plan = ask_rename(entry.name, initial or entry.name, lambda name: renamer.plan(entry.path, name),
                          select_extension, self)
        if plan is None:
            return
        self._free_files()
        self.preview.show_entry(None)
        try:
            done = renamer.execute(plan)
        except RenameError as exc:
            self._rename_error(exc)
            self._on_selection()
            return
        self._undo.append([f"{RENAME_REF}{tag}/{done.operation}"])
        self._after_rename([done])
        self.toast(t("viewer.rename.done", name=done.target.name))

    def rename_many(self, entries: list[Entry], extension: str = "", focus_extension: bool = False) -> None:
        if not self.renamable(entries):
            return
        tag, renamer = self._renamer_of(entries[0])
        paths = [e.path for e in entries]
        plans = ask_rename_many(
            len(paths), lambda pattern, ending, start: renamer.plan_batch(paths, pattern, ending, start),
            extension, focus_extension, self)
        if not plans:
            return
        self._free_files()
        self.preview.show_entry(None)
        try:
            with self._busy(t("viewer.rename.working", count=len(plans))):
                batch = renamer.execute_batch(plans)
        except RenameError as exc:
            self._rename_error(exc)
            self._on_selection()
            return
        if batch.done:
            self._undo.append([f"{RENAME_REF}{tag}/{batch.operation}"])
            self._after_rename(list(batch.done))
        else:
            self._on_selection()
        self.toast(self._batch_message("viewer.rename.done_many", batch))

    def _batch_message(self, key: str, batch) -> str:
        parts = [t(key, count=len(batch.done))] if batch.done else []
        if batch.failed:
            name, code = batch.failed[0]
            parts.append(t("viewer.rename.left", count=len(batch.failed), name=name,
                           reason=t(f"viewer.rename.block.{code}")))
        return " · ".join(parts)

    def _rename_error(self, error: RenameError) -> None:
        self.toast(t("viewer.rename.failed", reason=t(f"viewer.rename.block.{error.code}")))

    def _after_rename(self, done: list) -> None:
        """Hashes, index and the list on screen follow the new names."""

        self._forget_paths([p for item in done for p in (item.source, item.target)])
        if accounts := {item.account_id for item in done if item.account_id is not None}:
            self.reindexer.schedule(accounts)
        targets = {path_key(item.source): item.target for item in done}
        self.thumbs.cancel()
        for key in targets:
            self.thumbs.forget(key)
        self.preview.entry = None
        renamed: set[str] = set()
        entries = []
        for entry in self.model.entries:
            if target := targets.get(path_key(entry.path)):
                entry = replace(entry, path=target)
                renamed.add(entry.key)
            entries.append(entry)
        if len(renamed) < len(targets) and not self.category and not self.criterion:
            self._list(keep=True)  # some were not on screen
        if not renamed:
            return
        self.model.entries = entries
        self._reorder()
        shown = [row for key in renamed if (row := self.model.row_of(key)) >= 0]
        if shown:
            index = self.model.index(min(shown), 0)
            self._select_keys(renamed)
            self.current_view().selectionModel().setCurrentIndex(
                index, QItemSelectionModel.SelectionFlag.NoUpdate)
            self.current_view().scrollTo(index)
        self._on_selection()

    def _undo_renames(self, refs: list[str]) -> None:
        for ref in reversed(refs):
            tag, _, operation = ref.removeprefix(RENAME_REF).partition("/")
            renamer = self.renamers.get(tag)
            if renamer is None:
                continue
            if tag == "l":
                self.library_trash.load_accounts()
            self._free_files()
            self.preview.show_entry(None)
            try:
                batch = renamer.undo_batch(operation)
            except RenameError as exc:
                self._rename_error(exc)
                continue
            if batch.left:  # not lost: Ctrl+Z tries again
                self._undo.append([ref if ref.startswith(RENAME_REF) else RENAME_REF + ref])
            if batch.done:
                self._after_rename(list(batch.done))
            if len(batch.done) == 1 and not batch.failed:
                self.toast(t("viewer.rename.undone", name=batch.done[0].target.name))
            else:
                self.toast(self._batch_message("viewer.rename.undone_many", batch))

    # -- convert (feat-uc2-47) -------------------------------------------------
    def convertible(self, entries: list[Entry]) -> bool:
        return self.renamable(entries) and any(e.kind in ("image", "video") for e in entries)

    def _converter_of(self, tag: str) -> Converter:
        return Converter(self.renamers[tag], self.trash if tag == "d" else self.library_trash)

    def convert(self, entries: list[Entry]) -> None:
        if not self.convertible(entries):
            return
        tag, _ = self._renamer_of(entries[0])
        converter = self._converter_of(tag)
        with self._busy(t("viewer.convert.checking")):
            plans = converter.plan([e.path for e in entries])
        plans, reencode = ask_convert(plans, self)
        if not plans:
            return
        self._free_files()
        self.preview.show_entry(None)
        try:
            operation = converter.start()
        except OSError as exc:
            self.toast(t("viewer.convert.failed", error=exc))
            self._on_selection()
            return
        run = run_conversion(converter, plans, operation, reencode, self)
        if converter.finish(operation):
            self._undo.append([f"{CONVERT_REF}{tag}/{operation}"])
        self._after_convert(tag, run.done_items)
        parts = [t("viewer.convert.done", count=len(run.done_items))] if run.done_items else []
        if run.encoded:
            parts.append(t("viewer.convert.encoded", count=run.encoded))
        if run.cancelled:
            parts.append(t("viewer.convert.cancelled"))
        if run.failed:
            name, code = run.failed[0]
            parts.append(t("viewer.convert.left", count=len(run.failed), name=name,
                           reason=t(f"viewer.convert.block.{code}")))
        self.toast(" · ".join(parts))

    def _after_convert(self, tag: str, done: list) -> None:
        if not done:
            self._on_selection()
            return
        self._after_rename(done)
        for item in done:  # the same name can have new content
            self.thumbs.forget(path_key(item.target))
        if tag == "l":
            self._reindex()
        if not self.category:
            self._list(keep=True)  # sizes changed

    def _undo_conversions(self, refs: list[str]) -> None:
        for ref in reversed(refs):
            tag, _, operation = ref.partition("/")
            if tag not in self.renamers:
                continue
            if tag == "l":
                self.library_trash.load_accounts()
            self._free_files()
            self.preview.show_entry(None)
            try:
                batch = self._converter_of(tag).undo(operation)
            except RenameError as exc:
                self.toast(t("viewer.convert.failed", error=t(f"viewer.convert.block.{exc.code}")))
                continue
            if batch.left:
                self._undo.append([CONVERT_REF + ref])
            self._after_convert(tag, list(batch.done))
            parts = [t("viewer.convert.undone", count=len(batch.done))] if batch.done else []
            if batch.failed:
                name, code = batch.failed[0]
                parts.append(t("viewer.convert.left", count=len(batch.failed), name=name,
                               reason=t(f"viewer.convert.block.{code}")))
            self.toast(" · ".join(parts))

    # -- move files (feat-uc2-48) ------------------------------------------------
    def _mover_of(self, tag: str) -> FileMover:
        return FileMover(self.renamers[tag], self.trash if tag == "d" else self.library_trash)

    def _move_choices(self, tag: str) -> list[tuple[str, Path, bool]]:
        """``(label, folder, has media sub-folders)`` offered as destination."""

        if tag == "l":
            found = [(os.path.relpath(folder, self.library), folder, True)
                     for _, _, folder in self.library_trash._accounts.values()]
            return sorted(found, key=lambda item: item[0].casefold())
        try:
            folders = [p for p in self.root.iterdir() if p.is_dir() and p.name.lower() not in SUBFOLDERS]
        except OSError:
            folders = []
        return [(t("viewer.movefiles.downloads_root"), self.root, False),
                *((p.name, p, True) for p in sorted(folders, key=lambda p: p.name.casefold()))]

    def _move_notes(self, tag: str, mover: FileMover, plans: list) -> list[str]:
        """What happens to the folders left without files."""

        lines = []
        if emptied := mover.emptied(plans):
            names = [f"  {os.path.relpath(p, mover.root)}" for p in emptied]
            lines.append(t("viewer.delete.will_prune", count=len(names)) + "\n" + self._short(names))
        if tag == "l":
            self.library_trash.load_accounts()
            folders = {name: folder for _, name, folder in self.library_trash._accounts.values()}
            keys = {path_key(f) for f in emptied}
            prunes = self.library_trash.preview_prunes([Entry(p.source) for p in plans if p.can_run])
            lines += self._card_lines([p for p in prunes if path_key(folders[p.username]) in keys])
        return lines

    def move_files(self, entries: list[Entry], destination: Path | None = None) -> None:
        if not self.renamable(entries):
            return
        tag, _ = self._renamer_of(entries[0])
        mover = self._mover_of(tag)
        paths = [e.path for e in entries]

        def relative(path: Path) -> str:
            text = os.path.relpath(path, mover.root)
            return t("viewer.movefiles.downloads_root") if text == "." else text

        plans = ask_move(len(paths), lambda folder: mover.plan(paths, folder),
                         lambda plans: self._move_notes(tag, mover, plans),
                         [] if destination else self._move_choices(tag), destination, relative, self)
        if not plans:
            return
        self._free_files()
        self.preview.show_entry(None)
        try:
            with self._busy(t("viewer.movefiles.working", count=len(plans))):
                moved = mover.execute(plans)
        except RenameError as exc:
            self.toast(t("viewer.movefiles.failed", reason=t(f"viewer.movefiles.block.{exc.code}")))
            self._on_selection()
            return
        if moved.done:
            self._undo.append([f"{FILES_REF}{tag}/{moved.operation}"])
        self._after_files(tag, moved)
        self.toast(self._files_message("viewer.movefiles.done", moved))

    def _files_message(self, key: str, moved) -> str:
        parts = [t(key, count=len(moved.done))] if moved.done else []
        if moved.pruned:
            parts.append(t("viewer.delete.pruned", count=len(moved.pruned)))
        if moved.failed:
            name, code = moved.failed[0]
            parts.append(t("viewer.movefiles.left", count=len(moved.failed), name=name,
                           reason=t(f"viewer.movefiles.block.{code}")))
        if moved.warnings:
            parts.append(t("viewer.delete.folder_failed", error=moved.warnings[0]))
        return " · ".join(parts)

    def _after_files(self, tag: str, moved) -> None:
        """Hashes, index, tree and the list on screen follow the files."""

        if not moved.done:
            self._on_selection()
            return
        self._forget_paths([p for item in moved.done for p in (item.source, item.target)])
        if moved.accounts:
            self.reindexer.schedule(set(moved.accounts))
        self.preview.entry = None
        self._drop_from_view([item.source for item in moved.done] + list(moved.pruned), None)
        if tag == "l":
            self._after_folders()
        if self.category:
            self._show_again()
        elif tag == "d":
            self.refresh()
        elif not section_of(self.folder) and self.folder.is_dir():
            self._list(keep=True)

    def _undo_files(self, refs: list[str]) -> None:
        for ref in reversed(refs):
            tag, _, operation = ref.partition("/")
            if tag not in self.renamers:
                continue
            if tag == "l":
                self.library_trash.load_accounts()
            self._free_files()
            self.preview.show_entry(None)
            try:
                moved = self._mover_of(tag).undo(operation)
            except RenameError as exc:
                if exc.code != GONE:  # nothing was touched: Ctrl+Z tries again
                    self._undo.append([FILES_REF + ref])
                self.toast(t("viewer.movefiles.failed", reason=t(f"viewer.movefiles.block.{exc.code}")))
                continue
            if moved.left:
                self._undo.append([FILES_REF + ref])
            self._after_files(tag, moved)
            self.toast(self._files_message("viewer.movefiles.undone", moved))

    # -- create and move folders (feat-uc2-42) --------------------------------
    def _mover_error(self, error: MoveError) -> None:
        text = t(f"viewer.move.reason.{error.code}", detail=error.detail)
        self.toast(text if text != f"viewer.move.reason.{error.code}" else
                   t("viewer.move.failed", error=error.detail or error.code))

    def _free_files(self) -> None:
        """Nothing of the library stays open while a folder moves."""

        if self.pages.currentWidget() is self.large:
            self.large.close_view()
        else:
            self.large.release()

    def library_folder(self, path: Path) -> bool:
        """A folder of the catalog (a group or person folder, not an account) that can be changed."""

        if self.mover is None or self.in_downloads(path) or section_of(path):
            return False
        try:
            return self.mover.folder_id(Path(path)) is not None
        except (MoveError, sqlite3.Error):
            return False

    def _run_operation(self, preview) -> bool:
        """Preview, confirmation, execution and undo step; ``True`` when it ran."""

        if not confirm_plan(preview, self):
            return False
        self._free_files()
        try:
            with self._busy(t("viewer.move.working")):
                done = self.mover.execute(preview)
        except (MoveError, sqlite3.Error) as exc:
            self._mover_error(exc if isinstance(exc, MoveError) else MoveError("execute", str(exc)))
            return False
        self._undo.append([MOVE_REF + done.group])
        self._arrivals[done.group] = preview.targets
        self._forget_moved(preview.sources)
        for message in done.messages:
            self.toast(message)
        return True

    def _forget_moved(self, folders: list[Path]) -> None:
        """Their hashes are filed by path: moved folders are read again when they are compared."""

        if not folders or not self._hash_path.exists():
            return
        try:
            store = HashStore(self._hash_path)
            try:
                store.forget_under([path_key(p) for p in folders])
            finally:
                store.close()
        except sqlite3.Error:  # only a cache
            pass

    def new_folder(self, parent: Path) -> bool:
        if self.mover is None:
            self.toast(t("viewer.move.reason.not_catalog"))
            return False
        name, ok = QInputDialog.getText(self, t("viewer.menu.new_folder").rstrip("…"),
                                        t("viewer.move.new_name", parent=Path(parent).name))
        if not ok or not name.strip():
            return False
        try:
            preview = self.mover.plan_new_folder(Path(parent), name)
        except MoveError as exc:
            self._mover_error(exc)
            return False
        if not self._run_operation(preview):
            return False
        self.toast(" · ".join((t("viewer.move.created", name=name.strip()), t("viewer.delete.undo_hint"))))
        self._after_operation()
        return True

    def library_movable(self, path: Path) -> bool:
        """An account or a folder of the catalog: what «Mover a…» takes."""

        if self.mover is None or self.in_downloads(path) or section_of(path):
            return False
        try:
            return self.mover.can_move(Path(path))
        except (MoveError, sqlite3.Error):
            return False

    def move_to(self, path: Path) -> None:
        self.move_many([Path(path)])

    def move_selected(self) -> None:
        chosen = self.selected()
        if self.renamable(chosen):
            self.move_files(chosen)
        else:
            self.move_many([e.path for e in chosen])

    def library_selection_movable(self, entries: list[Entry]) -> bool:
        """Cheap check for the button: folders of the library. ``move_many`` checks the catalog."""

        return (self.mover is not None and bool(entries) and all(e.is_dir for e in entries)
                and not self.in_downloads(entries[0].path) and not section_of(entries[0].path))

    def move_many(self, paths: list[Path]) -> None:
        """Pick the destination, preview (with the change of status of the accounts) and move."""

        paths = [Path(p) for p in paths]
        try:
            movable = (self.mover is not None and bool(paths) and (
                self.library_movable(paths[0]) if len(paths) == 1 else bool(self.mover.resolve(paths))))
            if not movable:  # with several, what the catalog does not know is left out of the plan
                self.toast(t("viewer.move.reason.not_catalog"))
                return
            if reason := self.mover.blocked():
                self._mover_error(MoveError(reason))
                return
            what = paths[0].name if len(paths) == 1 else t("viewer.move.items", count=len(paths))
            destination = pick_destination(what, lambda: self.mover.destinations(paths), self.library,
                                           self.new_folder, self)
        except MoveError as exc:
            self._mover_error(exc)
            return
        if destination is not None:
            self._move_into(paths, destination)

    def _move_into(self, paths: list[Path], destination: int) -> None:
        """Preview, confirmation and the move itself; the destination is already chosen."""

        try:
            preview = self.mover.plan_move_many(paths, destination)
        except MoveError as exc:
            self._mover_error(exc)
            return
        if not self._run_operation(preview):
            return
        name = paths[0].name if len(paths) == 1 else t("viewer.move.items", count=len(preview.sources))
        self.toast(" · ".join((t("viewer.move.moved", name=name), t("viewer.delete.undo_hint"))))
        self._after_operation()

    def drop_target_ok(self, path: Path, dragged: list[Path] | None = None) -> bool:
        """Can ``dragged`` be dropped on this folder of the tree? Folders: library folders of the
        catalog; files: a folder of their tree that can hold them."""

        if dragged and all(p.is_file() for p in dragged):
            if section_of(path) or all(path_key(p.parent) == path_key(path) for p in dragged):
                return False
            tag = "d" if self.in_downloads(path) else "l"
            if tag not in self.renamers or any(self.in_downloads(p) != (tag == "d") for p in dragged):
                return False
            if tag == "l":
                self.library_trash.load_accounts()
            return not self._mover_of(tag).destination_problem(path)
        return (self.mover is not None and not section_of(path) and not self.in_downloads(path)
                and self.mover.is_destination(Path(path)))

    def drop_on(self, paths: list[Path], target: Path) -> None:
        """Something was dropped on a folder of the tree. It is always previewed and confirmed."""

        if paths and all(p.is_file() for p in paths):
            self.move_files([Entry(p) for p in paths], Path(target))
            return
        if self.mover is None or not paths:
            return
        try:
            if reason := self.mover.blocked():
                raise MoveError(reason)
            destination = self.mover.folder_id(Path(target))
            if destination is None or not self.mover.resolve(paths):
                raise MoveError("not_catalog")
        except MoveError as exc:
            self._mover_error(exc)
            return
        self._move_into(paths, destination)

    def _after_operation(self) -> None:
        """The tree from the catalog and the folder on screen listed again."""

        self._after_folders()
        if self.writable() or self.criterion or self.category:
            return
        if section_of(self.folder) or self.folder.is_dir():
            self.open_folder(self.folder)

    def _undo_moves(self, groups: list[str]) -> None:
        done = 0
        for group in reversed(groups):
            try:
                if reason := self.mover.undo_reason(group):
                    self.toast(t(f"viewer.move.reason.{reason}", detail=reason))
                    continue
                self._free_files()
                self.mover.undo(group)
                self._forget_moved(self._arrivals.pop(group, []))
                done += 1
            except (MoveError, sqlite3.Error) as exc:
                self._mover_error(exc if isinstance(exc, MoveError) else MoveError("undo", str(exc)))
        if done:
            self.toast(t("viewer.move.undone", count=done))
        self._after_operation()

    def trash_items(self) -> list:
        """Both trashes, newest first; the library ones keep their mark in the ref."""

        items = self.trash.items()
        if self.library_trash is not None and self.library_trash.trash.is_dir():
            items += [replace(i, ref=LIBRARY_REF + i.ref, place=t("viewer.trash.library"))
                      for i in self.library_trash.items()]
        return sorted(items, key=lambda i: i.date, reverse=True)

    def empty_trash(self) -> None:
        self.trash.empty()
        if self.library_trash is not None and self.library_trash.trash.is_dir():
            self.library_trash.empty()
        self._undo.clear()

    def show_trash(self) -> None:
        TrashDialog(self).exec()

    # -- options -----------------------------------------------------------
    def set_view(self, number: int) -> None:
        chosen = {e.key for e in self.selected()}
        index = self.current_view().currentIndex()
        self.views.setCurrentIndex(number)
        self.grid_button.setChecked(number == 0)
        self.details_button.setChecked(number == 1)
        if index.isValid():
            self.current_view().selectionModel().setCurrentIndex(
                self.model.index(index.row(), 0), QItemSelectionModel.SelectionFlag.NoUpdate)
        self._select_keys(chosen)
        self._on_selection()

    def set_side(self, side: int) -> None:
        current = self.grid.currentIndex()
        self.delegate.side = side
        self.thumbs.cancel()
        self.grid.apply_size()
        self.grid.doItemsLayout()
        if current.isValid():
            self.grid.scrollTo(current)

    def set_names(self, on: bool) -> None:
        self.delegate.show_names = on
        self.grid.apply_size()
        self.grid.doItemsLayout()

    def _reorder(self) -> None:
        chosen = {e.key for e in self.selected()}
        self.model.refresh()
        self.grid.apply_size()
        self._select_keys(chosen)
        self._update_bar_texts()
        self._on_selection()

    def set_sort(self, field: str) -> None:
        self.model.sort_field = field
        self._reorder()

    def toggle_direction(self) -> None:
        self.model.descending = not self.model.descending
        self._reorder()

    def sort_by_column(self, column: int) -> None:
        if self.criterion:
            self.details.show_sort(self.model.sort_field, self.model.descending)
            return
        field = COLUMNS[column][1]
        if field:
            header = self.details.header()
            self.model.sort_field = field
            self.model.descending = header.sortIndicatorOrder() == Qt.SortOrder.DescendingOrder
        self._reorder()

    def set_filter(self, kinds: str) -> None:
        self.model.kinds = kinds
        self._reorder()

    def set_search(self, text: str) -> None:
        self.model.text = text
        self._reorder()

    def set_preview(self, visible: bool) -> None:
        self.preview.setVisible(visible)
        self.preview.entry = None
        self._on_selection()

    def set_dark(self, dark: bool) -> None:
        self.dark = dark
        apply_theme(QApplication.instance(), dark)

    # -- context menus -------------------------------------------------------
    def toast(self, text: str) -> None:
        self.message.setText(text)
        self.message_timer.start()
        if self.pages.currentWidget() is self.large:
            self.large.notice(text)

    def copy(self, text: str) -> None:
        QApplication.clipboard().setText(text)
        self.toast(t("viewer.copied"))

    def show_in_explorer(self, path: Path) -> None:
        if not path.exists():
            self.toast(t("viewer.gone"))
            return
        arguments = ["explorer", str(path)] if path.is_dir() else ["explorer", "/select,", str(path)]
        subprocess.Popen(arguments)  # noqa: S603 - Windows only app

    def folder_menu(self, path: Path) -> QMenu:
        menu = QMenu(self)
        menu.addAction(t("viewer.menu.open"), lambda: self.open_folder(path))
        downloads = self.in_downloads(path)
        self._show_menu(menu.addMenu(t("viewer.menu.show_only")), [Path(path)])
        self._duplicates_menu(menu.addMenu(t("viewer.menu.duplicates")), [Path(path)])
        if section_of(path):
            return menu
        can_create, can_move = self.library_folder(Path(path)), self.library_movable(Path(path))
        if can_create or can_move:
            menu.addSeparator()
            if can_create:
                menu.addAction(t("viewer.menu.new_folder"), lambda: self.new_folder(Path(path)))
            if can_move:
                menu.addAction(t("viewer.menu.move_to"), lambda: self.move_to(Path(path)))
        menu.addSeparator()
        menu.addAction(t("viewer.menu.copy_path"), lambda: self.copy(str(path)))
        menu.addAction(t("viewer.menu.explorer"), lambda: self.show_in_explorer(path))
        if (downloads and path_key(path) != path_key(self.root)) or (
                not downloads and self.library_trash is not None and self._account_folder(Path(path))):
            menu.addSeparator()
            menu.addAction(t("viewer.menu.delete"),
                           lambda: self.delete([Entry(Path(path), is_dir=True)]))
        return menu

    def file_menu(self, entries: list[Entry]) -> QMenu:
        menu = QMenu(self)
        entry = entries[0]
        many = len(entries) > 1 and self.renamable(entries)
        if len(entries) > 1:
            first = next((e for e in entries if not e.is_dir), entry)
            menu.addAction(t("viewer.menu.view_many", count=len(entries)),
                           lambda: self.activate(self.model.row_of(first.key)))
            menu.addAction(t("viewer.menu.copy_paths"),
                           lambda: self.copy("\n".join(str(e.path) for e in entries)))
            folders = [e.path for e in entries if e.is_dir]
            if folders:
                self._show_menu(menu.addMenu(t("viewer.menu.show_only")), folders)
                self._duplicates_menu(menu.addMenu(t("viewer.menu.duplicates")), folders)
            if self.library_selection_movable(entries):
                menu.addSeparator()
                menu.addAction(t("viewer.menu.move_many", count=len(entries)), self.move_selected)
            if many:
                menu.addSeparator()
                menu.addAction(t("viewer.menu.move_many", count=len(entries)),
                               lambda: self.move_files(entries))
                menu.addAction(t("viewer.menu.rename_many", count=len(entries)),
                               lambda: self.rename_many(entries))
                self._extension_menu(menu.addMenu(t("viewer.menu.extension")), entries)
                if self.convertible(entries):
                    menu.addAction(t("viewer.menu.convert_many", count=len(entries)),
                                   lambda: self.convert(entries))
            if self.deletable(entries):
                menu.addSeparator()
                menu.addAction(t("viewer.menu.delete"), lambda: self.delete(entries))
            return menu
        menu.addAction(t("viewer.menu.view"), self.activate_current)
        menu.addAction(t("viewer.menu.fullscreen"),
                       lambda: (self.activate_current(), self.toggle_fullscreen()))
        menu.addSeparator()
        copy = menu.addMenu(t("viewer.menu.copy"))
        copy.addAction(t("viewer.info.name"), lambda: self.copy(entry.name))
        copy.addAction(t("viewer.info.path"), lambda: self.copy(str(entry.path)))
        copy.addAction(t("viewer.info.media_id"), lambda: self.copy(entry.media_id)).setEnabled(
            bool(entry.media_id))
        menu.addAction(t("viewer.menu.explorer"), lambda: self.show_in_explorer(entry.path))
        if self.renamable(entries):
            menu.addSeparator()
            menu.addAction(t("viewer.menu.move_to"), lambda: self.move_files(entries))
            menu.addAction(t("viewer.menu.rename"), lambda: self.rename(entry))
            self._extension_menu(menu.addMenu(t("viewer.menu.extension")), [entry])
            if self.convertible(entries):
                menu.addAction(t("viewer.menu.convert"), lambda: self.convert(entries))
        if self.deletable(entries):
            menu.addSeparator()
            menu.addAction(t("viewer.menu.delete"), lambda: self.delete(entries))
        return menu

    def _extension_menu(self, menu: QMenu, entries: list[Entry]) -> None:
        kinds = {e.kind for e in entries}
        offered = {"image": ("jpeg", "jpg"), "video": ("mp4",)}.get(kinds.pop(), ()) if len(kinds) == 1 else ()
        for extension in offered:
            if any(e.extension != extension for e in entries):
                if len(entries) == 1:
                    entry = entries[0]
                    name = f"{Path(entry.name).stem if entry.extension else entry.name}.{extension}"
                    slot = lambda entry=entry, name=name: self.rename(entry, name)
                else:
                    slot = lambda extension=extension: self.rename_many(entries, extension)
                menu.addAction(f".{extension}", slot)
        menu.addSeparator()
        menu.addAction(t("viewer.menu.extension_other"),
                       (lambda: self.rename(entries[0], select_extension=True)) if len(entries) == 1
                       else (lambda: self.rename_many(entries, focus_extension=True)))

    def _view_menu(self, view, position) -> None:
        index = view.indexAt(position)
        if not index.isValid():
            return
        entry = self.model.rows[index.row()]
        if entry.key not in {e.key for e in self.selected()}:
            view.setCurrentIndex(index)
        entries = self.selected() or [entry]
        menu = (self.folder_menu(entry.path) if len(entries) == 1 and entry.is_dir
                else self.file_menu(entries))
        menu.exec(view.viewport().mapToGlobal(position))

    def _tree_menu(self, position) -> None:
        item = self.tree_panel.tree.itemAt(position)
        if item is not None:
            self.folder_menu(item.data(0, PATH_ROLE)).exec(
                self.tree_panel.tree.viewport().mapToGlobal(position))
