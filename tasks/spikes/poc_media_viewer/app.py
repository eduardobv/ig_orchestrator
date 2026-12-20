"""Prototipo visual del visor multimedia (POC). Solo lectura; las acciones son simuladas."""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import os
import sys
import time
from pathlib import Path

from PySide6.QtCore import QItemSelection, QItemSelectionModel, QItemSelectionRange, QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QDialog, QDialogButtonBox, QFrame,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
                               QPushButton, QSlider, QSplitter, QStackedWidget, QToolButton, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from center import Details, EntryModel, Grid, ScrollCanceller, TileDelegate
from collect import Collector, DupFinder
from data_source import FOLDER_MODES, DataSource, Entry, Node, key
from panels import NODE_ROLE, Preview, TrashDialog, TreePanel
from style import apply_theme, human_size
from thumbs import ImageLoader, Thumbnails
from viewer import Viewer

HERE = Path(__file__).resolve().parent
STATE_FILE = HERE / "ui_state.ini"
SORTS = [("age", "Antigüedad"), ("name", "Nombre"), ("size", "Tamaño"), ("origin", "Cuenta")]
CATEGORIES = [("story", "storys"), ("reels", "reels"), ("posts", "posts"), ("highlights", "highlights")]
CRITERIA = [("media_id", "Mismo media id"), ("size", "Mismo tamaño y extensión"),
            ("content", "Contenido idéntico (lee los ficheros)")]
SECTIONS = {"favs": "★ Favs", "inactive": "Inactivas", "deleted": "Deleted"}
KINDS = [("all", "Todo"), ("image", "Fotos"), ("video", "Vídeos"), ("other", "Otros")]


def memory_mb() -> int:
    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.wintypes.DWORD), ("faults", ctypes.wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("peak", "working", "a", "b", "c", "d", "pagefile", "peak_pagefile")]

    counters = Counters(cb=ctypes.sizeof(Counters))
    kernel, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    kernel.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.wintypes.HANDLE, ctypes.c_void_p, ctypes.wintypes.DWORD]
    psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
    return counters.working // (1024 * 1024)


class Window(QMainWindow):
    def __init__(self, source: DataSource, state_file: Path = STATE_FILE) -> None:
        super().__init__()
        self.source = source
        self.settings = QSettings(str(state_file), QSettings.Format.IniFormat)
        self.dark = self._setting("dark", "1" if source.theme == "dark" else "0") == "1"
        apply_theme(QApplication.instance(), self.dark)
        self.setWindowTitle("Visor multimedia — PROTOTIPO (solo lectura, acciones simuladas)")
        self.resize(1500, 900)

        self.thumbs = Thumbnails(source)
        self.model = EntryModel(self.thumbs)
        self.current_path = ""
        self.virtual_section: str | None = None
        self.category: str | None = None  # «mostrar solo…» activo
        self.loading = ""
        self.collector = Collector(source)
        self.collector.batch.connect(self._on_batch)
        self.scope: list[str] | None = None  # carpetas seleccionadas para «mostrar solo…»
        self.finder = DupFinder(source)
        self.finder.progress.connect(self._on_dup_progress)
        self.finder.done.connect(self._on_duplicates)
        self.list_token = 0
        self.listing_seconds = 0.0
        self.raw: list[Entry] = []  # último listado real de la carpeta abierta
        self.lister = ImageLoader(workers=1)
        self.lister.done.connect(self._on_listed)
        self.tree_timer = QTimer(self, singleShot=True, interval=600)
        self.tree_timer.timeout.connect(self.rebuild_tree)

        self.tree_panel = TreePanel()
        self.tree = self.tree_panel.tree
        self.delegate = TileDelegate(self.thumbs, self)
        self.grid = Grid(self.model, self.delegate)
        self.details = Details(self.model, self.thumbs)
        self.views = QStackedWidget()
        self.views.addWidget(self.grid)
        self.views.addWidget(self.details)
        self._cancellers = [ScrollCanceller(v, self.thumbs) for v in (self.grid, self.details)]
        self.preview = Preview(source, self.thumbs)

        self.crumbs = QHBoxLayout()
        self.crumbs.setSpacing(0)
        crumbs_holder = QWidget()
        crumbs_holder.setLayout(self.crumbs)
        middle = QWidget()
        middle_layout = QVBoxLayout(middle)
        middle_layout.setContentsMargins(0, 0, 0, 0)
        middle_layout.addWidget(crumbs_holder)
        middle_layout.addWidget(self.views)

        self.splitter = QSplitter()
        for widget in (self.tree_panel, middle, self.preview):
            self.splitter.addWidget(widget)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([320, 880, 300])
        self.splitter.setChildrenCollapsible(False)

        browser = QWidget()
        layout = QVBoxLayout(browser)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addLayout(self._build_bar())
        layout.addLayout(self._build_actions())
        layout.addWidget(self.splitter, 1)
        line = QFrame(frameShape=QFrame.Shape.HLine)
        layout.addWidget(line)
        layout.addLayout(self._build_bottom())

        self.viewer = Viewer(source, self.thumbs, self.model)
        self.viewer.closed.connect(self._close_viewer)
        self.viewer.delete_requested.connect(lambda e: self.delete([e]))
        self.viewer.undo_requested.connect(self.undo)
        self.viewer.fullscreen_requested.connect(self.toggle_fullscreen)
        self.pages = QStackedWidget()
        self.pages.addWidget(browser)
        self.pages.addWidget(self.viewer)
        self.setCentralWidget(self.pages)
        self._connect()
        self._restore_layout()
        self.rebuild_tree()
        self.open_folder(source.roots["downloads"])
        if source.db_error:
            QTimer.singleShot(0, lambda: self.toast(f"No se pudo leer la base: {source.db_error}"))

    # ------------------------------------------------------------------ barras
    def _build_bar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(4)

        def button(text, slot, checkable=False, tip=""):
            b = QPushButton(text)
            b.setCheckable(checkable)
            b.setToolTip(tip)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setFixedWidth(b.fontMetrics().horizontalAdvance(text) + 22)
            b.clicked.connect(lambda checked=False: slot(checked) if checkable else slot())
            bar.addWidget(b)
            return b

        def menu_button(options, current, slot):
            b = QToolButton(popupMode=QToolButton.ToolButtonPopupMode.InstantPopup)
            menu = QMenu(b)
            group = QActionGroup(menu)
            for code, label in options:
                action = QAction(label, menu, checkable=True)
                action.setData(code)
                action.setChecked(code == current)
                group.addAction(action)
                menu.addAction(action)
            group.triggered.connect(lambda a: slot(a.data()))
            b.setMenu(menu)
            b.group = group
            bar.addWidget(b)
            return b

        button("⟳ Recargar", self.reload, tip="F5 · vuelve a leer y deshace todo lo simulado")
        self.grid_button = button("Miniaturas", lambda _: self.set_view(0), True)
        self.details_button = button("Detalles", lambda _: self.set_view(1), True)
        bar.addWidget(QLabel("  Tamaño"))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(96, 512)
        self.slider.setFixedWidth(120)
        self.slider.setValue(int(self._setting("side", 220)))
        bar.addWidget(self.slider)
        self.names_box = QCheckBox("Nombres")
        self.names_box.setChecked(self._setting("names", "1") == "1")
        bar.addWidget(self.names_box)

        self.model.sort_by = self._setting("sort", "age")
        self.model.descending = self._setting("descending", "1") == "1"
        self.sort_button = menu_button(SORTS, self.model.sort_by, self.set_sort)
        self.direction_button = button("", self.toggle_direction)
        self.filter_button = menu_button(KINDS, "all", self.set_filter)
        self.folder_mode = self._setting("folder_mode", "normal")
        self.mode_button = menu_button(FOLDER_MODES, self.folder_mode, self.set_folder_mode)
        self.search = QLineEdit(placeholderText="Buscar en esta carpeta…", clearButtonEnabled=True)
        self.search.setMinimumWidth(170)
        self.search.setMaximumWidth(260)
        bar.addWidget(self.search, 1)
        self.together_box = QCheckBox("Ver todo junto")
        self.together_box.setToolTip("Raíz, reels, story y highlights en una sola rejilla")
        self.together_box.setChecked(self._setting("together", "0") == "1")
        bar.addWidget(self.together_box)
        self.select_box = QCheckBox("Seleccionar")
        bar.addWidget(self.select_box)
        bar.addStretch(1)
        self.preview_button = button("Vista previa", self.toggle_preview, True)
        self.dark_button = button("🌙", self.toggle_theme, True, "Tema oscuro")
        self.dark_button.setChecked(self.dark)
        button("🗑 Papelera", self.show_trash)
        self.direction_button.setFixedWidth(34)
        self.dark_button.setFixedWidth(34)
        self._update_bar_texts()
        return bar

    def _update_bar_texts(self) -> None:
        self.sort_button.setText(f"Ordenar: {dict(SORTS).get(self.model.sort_by, 'columna')}")
        self.direction_button.setText("↓" if self.model.descending else "↑")
        self.direction_button.setToolTip("Descendente" if self.model.descending else "Ascendente")
        self.filter_button.setText(f"Filtro: {dict(KINDS)[self.model.kinds]}")
        self.mode_button.setText(f"Carpetas: {dict(FOLDER_MODES)[self.folder_mode]}")

    def _build_actions(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(6)

        def button(text, slot=None, tip=""):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if slot:
                b.clicked.connect(lambda _=False: slot())
            bar.addWidget(b)
            return b

        self.action_buttons = [button("🗑  Eliminar", self.delete_selected, "Supr"),
                               button("📂  Mover…", self.ask_move),
                               button("✏  Renombrar…", self.ask_rename, "F2")]
        bar.addSpacing(18)

        show = button("🎞  Mostrar solo", tip="De las carpetas seleccionadas; si no hay, de lo que estás viendo")
        menu = QMenu(show)
        for code, label in CATEGORIES:
            menu.addAction(f"Mostrar solo {label}", lambda c=code: self.show_only(c))
        show.setMenu(menu)

        dups = button("⧉  Duplicados", tip="Busca repetidos entre lo que estás viendo")
        dup_menu = QMenu(dups)
        for code, label in CRITERIA:
            dup_menu.addAction(label, lambda c=code: self.find_duplicates(c))
        dups.setMenu(dup_menu)
        self.mark_button = button("☑  Marcar sobrantes", self.mark_extras,
                                  "Selecciona todos menos el primero de cada grupo")
        self.end_dups_button = button("✕  Salir de duplicados", self.end_duplicates)
        self.mark_button.hide()
        self.end_dups_button.hide()
        bar.addStretch(1)
        return bar

    # ------------------------------------------------------------------ duplicados
    def find_duplicates(self, criterion: str) -> None:
        if self.loading:
            self.toast("Espera a que termine de cargar")
            return
        self.end_duplicates()
        files = [e for e in self.model.all if not e.is_dir]
        if not files:
            self.toast("Aquí no hay ficheros: usa antes «Mostrar solo…» o abre una carpeta")
            return
        self.loading = "Buscando duplicados…"
        self._on_selection()
        self.finder.start(self.list_token, files, criterion)

    def _on_dup_progress(self, token: int, done: int, total: int) -> None:
        if token == self.list_token:
            self.loading = f"Comparando contenido… {done} de {total}"
            self._on_selection()

    def _on_duplicates(self, token: int, groups: dict) -> None:
        if token != self.list_token:
            return
        self.loading = ""
        if not groups:
            self.toast("No se han encontrado duplicados")
        else:
            self.view().clearSelection()
            self.model.groups = groups
            self.model.refresh()
            self.grid.apply_size()
            self.grid.scrollToTop()
            self.mark_button.show()
            self.end_dups_button.show()
        self._on_selection()

    def end_duplicates(self) -> None:
        self.finder.cancel()
        self.mark_button.hide()
        self.end_dups_button.hide()
        if self.model.groups:
            self.model.groups = {}
            self.model.refresh()
            self.grid.apply_size()
            self._on_selection()

    def mark_extras(self) -> None:
        spans: dict[int, list[int]] = {}
        for row, entry in enumerate(self.model.rows):
            spans.setdefault(self.model.groups.get(entry.pkey), []).append(row)
        picked = QItemSelection()
        manual = 0
        for rows in spans.values():  # cada grupo va seguido: un solo tramo desde el segundo
            # entre cuentas distintas elige el usuario (solo «Mostrar solo» mezcla cuentas)
            if self.category and len({self.model.rows[r].origin for r in rows}) > 1:
                manual += 1
            elif len(rows) > 1:
                picked.append(QItemSelectionRange(self.model.index(rows[1], 0), self.model.index(rows[-1], 0)))
        flags = QItemSelectionModel.SelectionFlag.ClearAndSelect
        if self.view() is self.details:
            flags |= QItemSelectionModel.SelectionFlag.Rows
        self.view().selectionModel().select(picked, flags)
        self._on_selection()
        self.toast("Marcados los sobrantes: revisa y pulsa Supr"
                   + (f" · {manual} grupos entre cuentas distintas sin marcar: elígelos tú" if manual else ""))

    def show_only(self, category: str) -> None:
        folders = [e.path for e in self.selected() if e.is_dir]
        if not folders and self.category:
            folders = self.scope
        self.open_category(self.current_path, self.virtual_section, category, folders)

    def _build_bottom(self) -> QHBoxLayout:
        bottom = QHBoxLayout()
        self.status = QLabel()
        self.message = QLabel()
        self.message.setStyleSheet("color:#2563EB; font-weight:600")
        self.memory = QLabel()
        self.memory.setStyleSheet("color:#8b929a")
        bottom.addWidget(self.status)
        bottom.addWidget(self.message, 1, Qt.AlignmentFlag.AlignCenter)
        bottom.addWidget(self.memory)
        self.message_timer = QTimer(self, singleShot=True, interval=4000)
        self.message_timer.timeout.connect(self.message.clear)
        self.memory_timer = QTimer(self, interval=1000)
        self.memory_timer.timeout.connect(lambda: self.memory.setText(
            f"lista {self.listing_seconds:.2f} s · memoria {memory_mb()} MB · miniaturas {self.thumbs.bytes >> 20} MB   "))
        self.memory_timer.start()
        return bottom

    def _connect(self) -> None:
        self.tree.currentItemChanged.connect(self._on_tree_selected)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        self.tree.dropped.connect(self._on_drop)
        for view in (self.grid, self.details):
            view.doubleClicked.connect(lambda i: self.activate(i.row()))
            view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            view.customContextMenuRequested.connect(lambda pos, v=view: self._file_menu(v, pos))
            view.selectionModel().selectionChanged.connect(lambda *_: self._on_selection())
            view.selectionModel().currentChanged.connect(lambda *_: self._on_selection())
            for keys, slot in ((Qt.Key.Key_Return, self.activate_current), (Qt.Key.Key_Enter, self.activate_current),
                               (Qt.Key.Key_Delete, self.delete_selected), (Qt.Key.Key_Backspace, self.go_up)):
                QShortcut(QKeySequence(keys), view, activated=slot, context=Qt.ShortcutContext.WidgetShortcut)
        browser = self.pages.widget(0)
        for keys, slot in ((QKeySequence.StandardKey.Undo, self.undo), (QKeySequence("F5"), self.reload),
                           (QKeySequence("Ctrl+I"), self.invert_selection), (QKeySequence("F2"), self.ask_rename)):
            QShortcut(QKeySequence(keys), browser, activated=slot,
                      context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.grid.zoom.connect(lambda d: self.slider.setValue(self.slider.value() + d))
        self.slider.valueChanged.connect(self.set_side)
        self.names_box.toggled.connect(self.set_names)
        self.search.textChanged.connect(self.set_search)
        self.together_box.toggled.connect(
            lambda _: self.category or self.open_folder(self.current_path, self.virtual_section))
        self.select_box.toggled.connect(self.set_select_mode)
        self.preview.open_requested.connect(self.activate_current)

    # ------------------------------------------------------------------ disposición
    def _setting(self, name: str, default):
        return self.settings.value(name, str(default))

    def _restore_layout(self) -> None:
        for name, restore in (("geometry", self.restoreGeometry), ("splitter", self.splitter.restoreState),
                              ("header", self.details.header().restoreState)):
            value = self.settings.value(name)
            if value is not None:
                restore(value)
        self.delegate.side = self.slider.value()
        self.delegate.show_names = self.names_box.isChecked()
        self.grid.apply_size()
        visible = self._setting("preview", "1") == "1"
        self.preview.setVisible(visible)
        self.preview_button.setChecked(visible)
        self.set_view(int(self._setting("view", 0)))

    def closeEvent(self, event) -> None:
        self.collector.cancel()
        self.finder.cancel()
        self.viewer.release()
        if self.isFullScreen():
            self.showMaximized()
        for name, value in (
            ("geometry", self.saveGeometry()), ("splitter", self.splitter.saveState()),
            ("header", self.details.header().saveState()), ("side", self.slider.value()),
            ("names", int(self.names_box.isChecked())), ("view", self.views.currentIndex()),
            ("preview", int(not self.preview.isHidden())), ("dark", int(self.dark)),
            ("sort", self.model.sort_by), ("descending", int(self.model.descending)),
            ("folder_mode", self.folder_mode), ("together", int(self.together_box.isChecked())),
        ):
            self.settings.setValue(name, value if name in ("geometry", "splitter", "header") else str(value))
        super().closeEvent(event)

    # ------------------------------------------------------------------ navegación
    def view(self):
        return self.views.currentWidget()

    def rebuild_tree(self) -> None:
        self.tree.fill(self.source.build_tree(self.folder_mode))
        self.tree.search(self.tree_panel.search.text())

    def _on_tree_selected(self, item, _previous=None) -> None:
        if item is None:
            return
        node: Node = item.data(0, NODE_ROLE)
        if node.disabled:
            return
        if node.kind == "section":
            self.open_folder("", node.ident)
        else:
            self.open_folder(node.path)

    def _leave(self, path: str, section: str | None, category: str | None) -> None:
        self.thumbs.cancel()
        self.lister.cancel()
        self.collector.cancel()
        self.finder.cancel()
        self.model.groups = {}
        self.mark_button.hide()
        self.end_dups_button.hide()
        self.scope = None
        self.current_path, self.virtual_section, self.category = path, section, category
        self.loading = ""
        self.list_token += 1
        self._update_crumbs()

    def open_category(self, path: str, section: str | None, category: str,
                      folders: list[str] | None = None) -> None:
        """Ficheros de un apartado (storys, reels…) bajo una carpeta, una sección o varias carpetas."""
        if folders:
            found = {key(t[0]): t for f in folders for t in self.source.category_targets(f, None, self.folder_mode)}
            targets = list(found.values())
        else:
            targets = self.source.category_targets(path, section, self.folder_mode)
        self._leave(path, section, category)
        self.scope = folders
        self._update_crumbs()
        self.search.clear()
        self.tree.blockSignals(True)
        self.tree.setCurrentItem(None)  # así un clic en cualquier carpeta vuelve a la vista normal
        self.tree.blockSignals(False)
        self.raw = []
        self.model.set_entries([])
        self.loading = f"Buscando {dict(CATEGORIES)[category]}…"
        self.started = time.perf_counter()
        self._on_selection()
        self.collector.start(self.list_token, targets, category)

    def _on_batch(self, token: int, entries, done: int, total: int, finished: bool) -> None:
        if token != self.list_token:
            return
        first = not self.model.rows
        self.raw += entries
        self.model.append(self.source.apply_overlays_many(entries))
        if first:
            self.grid.apply_size()
        self.listing_seconds = time.perf_counter() - self.started
        self.loading = "" if finished else f"Cargando… carpeta {done} de {total}"
        if finished:
            self._resort()
            if not self.model.rows:
                self.toast(f"No hay {dict(CATEGORIES)[self.category]} aquí")
        self._on_selection()

    def _resort(self) -> None:
        """Ordena lo cargado por tandas sin perder la selección."""
        view = self.view()
        selected = {e.pkey for e in self.selected()}
        current = view.currentIndex()
        current_key = self.model.rows[current.row()].pkey if current.isValid() else None
        scroll = view.verticalScrollBar().value()
        viewer_key = None
        if self.pages.currentWidget() is self.viewer and 0 <= self.viewer.position < len(self.model.rows):
            viewer_key = self.model.rows[self.viewer.position].pkey
        self.model.refresh()
        self.grid.apply_size()
        if viewer_key:
            self.viewer.position = self.model.row_of(viewer_key)
        if current_key:
            row = self.model.row_of(current_key)
            flags = QItemSelectionModel.SelectionFlag.NoUpdate
            view.selectionModel().setCurrentIndex(self.model.index(row, 0), flags)
        if selected:
            picked = QItemSelection()
            rows = [i for i, e in enumerate(self.model.rows) if e.pkey in selected]
            start = 0
            for i in range(1, len(rows) + 1):
                if i == len(rows) or rows[i] != rows[i - 1] + 1:
                    picked.select(self.model.index(rows[start], 0), self.model.index(rows[i - 1], 0))
                    start = i
            flags = QItemSelectionModel.SelectionFlag.Select
            if view is self.details:
                flags |= QItemSelectionModel.SelectionFlag.Rows
            view.selectionModel().select(picked, flags)
        if selected or current_key:
            QTimer.singleShot(0, lambda: view.verticalScrollBar().setValue(scroll))

    def open_folder(self, path: str, section: str | None = None) -> None:
        self._leave(path, section, None)
        if section:
            node = next((n for n in (i.data(0, NODE_ROLE) for i in self.tree.items()) if n.ident == section), None)
            entries = [self.source.folder_entry(c.path) for c in (node.children if node else [])]
            self.model.set_entries(entries)
            self._after_load(None)
            return
        self.tree.select_path(path)
        self.raw = []
        self.model.set_entries([])
        self.status.setText("Cargando…")
        together = self.together_box.isChecked()
        started = time.perf_counter()
        self.lister.submit((self.list_token, path, together, None, started),
                           lambda: self.source.list_folder(path, together))

    def _on_listed(self, tag, entries, error) -> None:
        token, path, together, keep, started = tag
        if token != self.list_token:
            return
        self.listing_seconds = time.perf_counter() - started
        self.raw = entries or []
        self.model.set_entries(self.source.apply_overlays(path, self.raw, together))
        self._after_load(keep)

    def _after_load(self, keep) -> None:
        if keep and self.model.rows:
            row, scroll = keep
            index = self.model.index(min(max(row, 0), len(self.model.rows) - 1), 0)
            self._select_row(index.row())
            view = self.view()
            view.scrollTo(index)
            QTimer.singleShot(0, lambda: view.verticalScrollBar().setValue(scroll))
        self._on_selection()
        if self.pages.currentWidget() is not self.viewer:
            self.view().setFocus()

    def refresh(self) -> None:
        """Tras una acción simulada: árbol y carpeta, sin perder la posición."""
        self.tree_timer.start()  # el árbol se rehace después, para no frenar el borrado
        if self.category:
            keep = (self.view().currentIndex().row(), self.view().verticalScrollBar().value())
            self.model.set_entries(self.source.apply_overlays_many(self.raw))
            self._after_load(keep)
        elif self.virtual_section:
            self.rebuild_tree()
            self.open_folder("", self.virtual_section)
        else:
            keep = (self.view().currentIndex().row(), self.view().verticalScrollBar().value())
            together = self.together_box.isChecked()
            self.model.set_entries(self.source.apply_overlays(self.current_path, self.raw, together))
            self._after_load(keep)
        if self.pages.currentWidget() is self.viewer:
            self.viewer.reshow()

    def _update_crumbs(self) -> None:
        while self.crumbs.count():
            widget = self.crumbs.takeAt(0).widget()
            if widget:
                widget.hide()
                widget.deleteLater()
        parts: list[tuple[str, str]] = []
        if self.virtual_section:
            parts = [(SECTIONS[self.virtual_section], "")]
        else:
            for label, root in (("Descargas", self.source.roots["downloads"]),
                                ("Biblioteca", self.source.roots["library"])):
                if key(self.current_path) == key(root) or key(self.current_path).startswith(key(root) + os.sep):
                    parts = [(label, root)]
                    rest = os.path.relpath(self.current_path, root)
                    path = root
                    for name in ([] if rest == "." else rest.split(os.sep)):
                        path = os.path.join(path, name)
                        parts.append((name, path))
                    break
            else:
                parts = [(self.current_path, self.current_path)]
        if self.category:
            if self.scope:
                what = os.path.basename(self.scope[0]) if len(self.scope) == 1 else f"{len(self.scope)} carpetas seleccionadas"
                parts.append((what, ""))
            where = "" if self.scope else " (todas las cuentas de aquí)"
            parts.append((f"Solo {dict(CATEGORIES)[self.category]}{where}", ""))
        for i, (label, path) in enumerate(parts):
            if i:
                self.crumbs.addWidget(QLabel("›"))
            button = QPushButton(label, flat=True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if path:
                button.clicked.connect(lambda _=False, p=path: self.open_folder(p))
            elif self.category and i == 0:
                button.clicked.connect(lambda _=False, s=self.virtual_section: self.open_folder("", s))
            self.crumbs.addWidget(button)
        self.crumbs.addStretch(1)

    def go_up(self) -> None:
        if self.category:
            self.open_folder(self.current_path, self.virtual_section)
            return
        roots = [key(r) for r in self.source.roots.values()]
        if self.current_path and key(self.current_path) not in roots:
            self.open_folder(os.path.dirname(self.current_path))

    def activate(self, row: int) -> None:
        if not 0 <= row < len(self.model.rows):
            return
        entry = self.model.rows[row]
        if entry.is_dir:
            self.search.clear()
            self.open_folder(entry.path)
            return
        self.pages.setCurrentWidget(self.viewer)
        self.viewer.show_row(row)
        self.viewer.setFocus()

    def activate_current(self) -> None:
        self.activate(self.view().currentIndex().row())

    def _close_viewer(self, path: str) -> None:
        if self.isFullScreen():
            self.showMaximized()
        self.pages.setCurrentIndex(0)
        row = self.model.row_of(path) if path else -1
        if row < 0:
            row = min(self.viewer.position, len(self.model.rows) - 1)
        if row >= 0:
            self._select_row(row)
            self.view().scrollTo(self.model.index(row, 0))
        self.view().setFocus()

    def toggle_fullscreen(self) -> None:
        if self.pages.currentWidget() is not self.viewer:
            return
        if self.isFullScreen():
            self.showMaximized() if self._was_maximized else self.showNormal()
        else:
            self._was_maximized = self.isMaximized()
            self.showFullScreen()

    # ------------------------------------------------------------------ selección
    def selected(self) -> list[Entry]:
        rows: set[int] = set()
        for span in self.view().selectionModel().selection():
            rows.update(range(span.top(), span.bottom() + 1))
        return [self.model.rows[r] for r in sorted(rows) if r < len(self.model.rows)]

    def _select_row(self, row: int) -> None:
        index = self.model.index(row, 0)
        flags = QItemSelectionModel.SelectionFlag.ClearAndSelect
        if self.view() is self.details:
            flags |= QItemSelectionModel.SelectionFlag.Rows
        if self.select_box.isChecked():
            flags = QItemSelectionModel.SelectionFlag.NoUpdate
        self.view().selectionModel().setCurrentIndex(index, flags)

    def _on_selection(self) -> None:
        entries = self.selected()
        text = f"{len(self.model.rows)} elementos"
        if entries:
            text += f" · {len(entries)} seleccionados · {human_size(sum(e.size for e in entries))}"
        else:
            text += f" · {human_size(sum(e.size for e in self.model.rows if not e.is_dir))}"
        if self.loading:
            text = f"{self.loading} · {text}"
        self.status.setText(text)
        for button in self.action_buttons:
            button.setEnabled(bool(entries))
        current = self.view().currentIndex()
        entry = self.model.rows[current.row()] if 0 <= current.row() < len(self.model.rows) else None
        if entry is not self.preview.entry:
            self.preview.show_entry(entry if not self.preview.isHidden() else None)

    def invert_selection(self) -> None:
        model = self.view().selectionModel()
        if self.model.rows:
            span = QItemSelection(self.model.index(0, 0), self.model.index(len(self.model.rows) - 1, 0))
            flags = QItemSelectionModel.SelectionFlag.Toggle
            if self.view() is self.details:
                flags |= QItemSelectionModel.SelectionFlag.Rows
            model.select(span, flags)

    def set_select_mode(self, on: bool) -> None:
        mode = QAbstractItemView.SelectionMode.MultiSelection if on else QAbstractItemView.SelectionMode.ExtendedSelection
        self.grid.setSelectionMode(mode)
        self.details.setSelectionMode(mode)
        self.delegate.checks = on
        if not on:
            self.view().clearSelection()
        self.grid.viewport().update()
        if on:
            self.toast("Clic marca y desmarca · Ctrl+A todo · Ctrl+I invertir")

    # ------------------------------------------------------------------ opciones
    def set_view(self, index: int) -> None:
        paths = [e.path for e in self.selected()] if self.views.currentIndex() != index else []
        self.views.setCurrentIndex(index)
        self.grid_button.setChecked(index == 0)
        self.details_button.setChecked(index == 1)
        if paths:
            model = self.view().selectionModel()
            model.clear()
            flags = QItemSelectionModel.SelectionFlag.Select
            if index == 1:
                flags |= QItemSelectionModel.SelectionFlag.Rows
            for path in paths:
                model.select(self.model.index(self.model.row_of(path), 0), flags)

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

    def set_sort(self, code: str) -> None:
        self.model.sort_by = code
        self.model.refresh()
        self._update_bar_texts()
        self._on_selection()

    def toggle_direction(self) -> None:
        self.model.descending = not self.model.descending
        self.model.refresh()
        self._update_bar_texts()
        self._on_selection()

    def set_filter(self, code: str) -> None:
        self.model.kinds = code
        self.model.refresh()
        self._update_bar_texts()
        self._on_selection()

    def set_search(self, text: str) -> None:
        self.model.text = text
        self.model.refresh()
        self._on_selection()

    def set_folder_mode(self, code: str) -> None:
        self.folder_mode = code
        self._update_bar_texts()
        self.rebuild_tree()
        if self.category:
            self.open_category(self.current_path, self.virtual_section, self.category, self.scope)

    def toggle_preview(self, checked: bool) -> None:
        self.preview.setVisible(checked)
        self.preview.entry = None
        self._on_selection()

    def toggle_theme(self, checked: bool) -> None:
        self.dark = checked
        apply_theme(QApplication.instance(), checked)

    def reload(self) -> None:
        self.source.reload()
        self.thumbs.clear()
        self.preview.show_entry(None)
        self.rebuild_tree()
        if self.category:
            self.open_category(self.current_path, self.virtual_section, self.category, self.scope)
        else:
            self.open_folder(self.current_path, self.virtual_section)
        self.toast("Recargado: se deshizo todo lo simulado")

    # ------------------------------------------------------------------ acciones (simuladas)
    def toast(self, text: str) -> None:
        self.message.setText(text)
        self.message_timer.start()
        if self.pages.currentWidget() is self.viewer:
            self.viewer.title.setText(f"  {text}   ·   {self.viewer.title.text().strip()}")

    def delete(self, entries: list[Entry]) -> None:
        if not entries:
            return
        before = self.source.dropped_count()
        pruned = self.source.delete(entries)
        if self.pages.currentWidget() is self.viewer:
            self.viewer.release()
        self._after_change()
        extra = f" · {len(pruned)} carpetas vacías eliminadas" if pruned else ""
        if dropped := self.source.dropped_count() - before:
            extra += f" · {dropped} fichas del catálogo eliminadas"
        self.toast(f"Eliminado {len(entries)} (simulado){extra} · Ctrl+Z deshace")

    def _after_change(self) -> None:
        """Si la carpeta abierta ha quedado vacía y ya no existe, sube a la primera que siga."""
        if not self.category and not self.virtual_section and self.source.is_gone(self.current_path):
            path = self.current_path
            while self.source.is_gone(path):
                path = os.path.dirname(path)
            if self.pages.currentWidget() is self.viewer:
                self._close_viewer("")
            self.tree_timer.stop()
            self.rebuild_tree()
            self.open_folder(path)
        else:
            self.refresh()

    def delete_selected(self) -> None:
        self.delete(self.selected())

    def undo(self) -> None:
        label = self.source.undo()
        if not label:
            self.toast("Nada que deshacer")
            return
        self.refresh()
        self.toast(f"Deshecho: {label} (simulado)")

    def choose_folder(self) -> str | None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Mover a… (simulado)")
        dialog.resize(480, 560)
        search = QLineEdit(placeholderText="Buscar carpeta o cuenta…")
        tree = QTreeWidget(headerHidden=True)

        def clone(node: Node) -> QTreeWidgetItem:
            item = QTreeWidgetItem([node.label])
            item.setData(0, NODE_ROLE, node)
            item.addChildren([clone(c) for c in node.children])
            item.setDisabled(node.disabled)
            return item

        for node in self.source.build_tree("both"):
            if node.kind != "section":
                tree.addTopLevelItem(clone(node))

        def filter_items(text: str) -> None:
            text = text.casefold()

            def visit(item) -> bool:
                match = text in item.text(0).casefold()
                hits = [visit(item.child(i)) for i in range(item.childCount())]
                item.setHidden(not (match or any(hits)))
                item.setExpanded(bool(text) and any(hits))
                return match or any(hits)

            for i in range(tree.topLevelItemCount()):
                visit(tree.topLevelItem(i))

        search.textChanged.connect(filter_items)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Mover aquí")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout = QVBoxLayout(dialog)
        layout.addWidget(search)
        layout.addWidget(tree)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted and tree.currentItem():
            return tree.currentItem().data(0, NODE_ROLE).path
        return None

    def ask_move(self, entries: list[Entry] | None = None) -> None:
        entries = entries or self.selected()
        dest = self.choose_folder() if entries else None
        if dest:
            self.apply_move(entries, dest)

    def apply_move(self, entries: list[Entry], dest: str) -> None:
        moved = self.source.move(entries, dest)
        if moved:
            self._after_change()
            self.toast(f"Movido {moved} a {os.path.basename(dest)} (simulado) · Ctrl+Z deshace")

    def _on_drop(self, dest: str, folder: str | None) -> None:
        entries = [self.source.folder_entry(folder)] if folder else self.selected()
        if not entries or all(key(e.folder) == key(dest) or key(e.path) == key(dest) for e in entries):
            return
        what = entries[0].name if len(entries) == 1 else f"{len(entries)} elementos"
        answer = QMessageBox.question(self, "Mover (simulado)",
                                      f"¿Mover {what} a\n{dest}?\n\nSimulado: no se mueve nada.")
        if answer == QMessageBox.StandardButton.Yes:
            self.apply_move(entries, dest)

    def ask_rename(self, entries: list[Entry] | None = None) -> None:
        entries = entries or self.selected()
        if not entries:
            return
        if len(entries) == 1:
            name, ok = QInputDialog.getText(self, "Renombrar (simulado)", "Nombre nuevo:", text=entries[0].name)
            renames = [(entries[0], name.strip())] if ok and name.strip() and name.strip() != entries[0].name else []
        else:
            base, ok = QInputDialog.getText(self, "Renombrar (simulado)",
                                            f"Nombre base para {len(entries)} elementos (se añade 001, 002…):")
            renames = [(e, f"{base.strip()} {i:03d}" + (f".{e.ext}" if e.ext else ""))
                       for i, e in enumerate(entries, 1)] if ok and base.strip() else []
        if renames:
            self.source.rename(renames)
            self.refresh()
            self.toast(f"Renombrado {len(renames)} (simulado)")

    def change_extension(self, entries: list[Entry], ext: str) -> None:
        renames = [(e, f"{e.name.rsplit('.', 1)[0]}.{ext}") for e in entries if e.ext and e.ext != ext]
        if renames:
            self.source.rename(renames, "cambiar extensión")
            self.refresh()
            self.toast(f"Extensión .{ext} en {len(renames)} (simulado)")

    def copy(self, text: str) -> None:
        QApplication.clipboard().setText(text)
        self.toast("Copiado al portapapeles")

    def simulated(self, what: str) -> None:
        self.toast(f"{what} (simulado)")

    def open_explorer(self, path: str) -> None:
        if os.path.isdir(path):
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            self.toast("Esa carpeta no existe en disco (simulada)")

    def show_trash(self) -> None:
        dialog = TrashDialog(self.source, self)
        dialog.exec()
        if dialog.changed:
            self.refresh()

    # ------------------------------------------------------------------ menús contextuales
    def file_menu(self, entries: list[Entry]) -> QMenu:
        menu = QMenu(self)
        entry = entries[0]
        add = lambda target, text, slot: target.addAction(text, lambda: slot())
        if len(entries) > 1:
            add(menu, f"Visualizar ({len(entries)})", lambda: self.view_selection(entries))
            add(menu, "Mover…", lambda: self.ask_move(entries))
            add(menu, "Renombrar…", lambda: self.ask_rename(entries))
            if any(e.is_dir for e in entries):
                menu.addSeparator()
                for code, label in CATEGORIES:
                    add(menu, f"Mostrar solo {label}", lambda c=code: self.show_only(c))
            menu.addSeparator()
            add(menu, "Eliminar\tSupr", lambda: self.delete(entries))
            return menu
        add(menu, "Ver\tEnter", self.activate_current)
        add(menu, "Pantalla completa", lambda: (self.activate_current(), self.toggle_fullscreen()))
        menu.addSeparator()
        add(menu, "Renombrar…\tF2", lambda: self.ask_rename(entries))
        extensions = menu.addMenu("Cambiar extensión")
        for ext in ("jpg", "jpeg", "png", "webp", "mp4"):
            add(extensions, f".{ext}", lambda ext=ext: self.change_extension(entries, ext))
        add(menu, "Mover a…", lambda: self.ask_move(entries))
        copy = menu.addMenu("Copiar")
        add(copy, "Nombre", lambda: self.copy(entry.name))
        add(copy, "Ruta", lambda: self.copy(os.path.join(entry.folder, entry.name)))
        add(copy, "Media id", lambda: self.copy(entry.media_id))
        copy.actions()[-1].setEnabled(bool(entry.media_id))
        add(menu, "Abrir en Instagram", lambda: self.simulated("Abrir en Instagram"))
        menu.addSeparator()
        add(menu, "Eliminar\tSupr", lambda: self.delete(entries))
        return menu

    def view_selection(self, entries: list[Entry]) -> None:
        """Vista grande sobre la primera de la selección."""
        first = next((e for e in entries if not e.is_dir), None)
        if first:
            self.activate(self.model.row_of(first.path))

    def add_category_actions(self, menu: QMenu, path: str, section: str | None) -> None:
        for code, label in CATEGORIES:
            menu.addAction(f"Mostrar solo {label}", lambda c=code: self.open_category(path, section, c))

    def section_menu(self, section: str) -> QMenu:
        menu = QMenu(self)
        menu.addAction("Abrir", lambda: self.open_folder("", section))
        menu.addSeparator()
        self.add_category_actions(menu, "", section)
        return menu

    def folder_menu(self, path: str, node: Node | None) -> QMenu:
        menu = QMenu(self)
        add = lambda target, text, slot: target.addAction(text, lambda: slot())
        account = node.account if node and node.account else next(
            (a for a in self.source.accounts
             if key(os.path.join(self.source.roots["library"], a["rel_path"])) == key(path)), None)
        add(menu, "Abrir", lambda: self.open_folder(path))
        add(menu, "Ficha", lambda: self.show_card(path, account))
        menu.addSeparator()
        if os.path.basename(path).lower() not in ("reels", "story", "highlights"):
            self.add_category_actions(menu, path, None)
            menu.addSeparator()
        root = key(path) in {key(r) for r in self.source.roots.values()}
        add(menu, "Mover a…", lambda: self.ask_move([self.source.folder_entry(path)]))
        add(menu, "Nueva carpeta…", lambda: self.ask_new_folder(path))
        marks_menu = menu.addMenu("Marcas")
        state_menu = menu.addMenu("Estado")
        if account:
            marks = self.source.marks(account)
            for code, label in (("favorite", "Favorita"), ("private", "Privada")):
                action = marks_menu.addAction(label, lambda c=code: self.set_marks(account, **{c: not marks[c]}))
                action.setCheckable(True)
                action.setChecked(marks[code])
            for code, label in (("ENABLED", "Activa"), ("INACTIVE", "Inactiva"), ("DELETED", "Eliminada"),
                                ("ARCHIVED", "Archivada")):
                action = state_menu.addAction(label, lambda c=code: self.set_marks(account, status=c))
                action.setCheckable(True)
                action.setChecked(marks["status"] == code)
        marks_menu.setEnabled(bool(account))
        state_menu.setEnabled(bool(account))
        menu.addSeparator()
        add(menu, "Abrir en Explorador", lambda: self.open_explorer(path))
        add(menu, "Eliminar", lambda: self.delete([self.source.folder_entry(path)]))
        if root:  # las raíces no se mueven ni se eliminan
            for action in menu.actions():
                if action.text() in ("Mover a…", "Eliminar"):
                    action.setVisible(False)
        return menu

    def set_marks(self, account: dict, **changes) -> None:
        self.source.set_marks(account["username"], **changes)
        self.refresh()
        self.toast(f"{account['username']}: cambiado (simulado)")

    def ask_new_folder(self, parent: str) -> None:
        name, ok = QInputDialog.getText(self, "Nueva carpeta (simulado)", "Nombre:")
        if ok and name.strip():
            self.source.new_folder(parent, name.strip())
            self.refresh()
            self.toast("Carpeta creada (simulado)")

    def show_card(self, path: str, account: dict | None) -> None:
        if account:
            marks = self.source.marks(account)
            rows = [("Cuenta", account["username"]), ("Id de Instagram", account["instagram_user_id"] or "—"),
                    ("Estado", marks["status"]), ("Favorita", "sí" if marks["favorite"] else "no"),
                    ("Privada", "sí" if marks["private"] else "no"), ("Posts", account["posts_count"]),
                    ("Reels", account["reels_count"]), ("Story", account["story_count"]),
                    ("Highlights", account["highlights_count"]), ("Último contenido", account["last_media_at"] or "—"),
                    ("Notas", account["notes"] or "—"), ("Ruta", path)]
        else:
            rows = [("Carpeta", os.path.basename(path)), ("Ruta", path)]
        QMessageBox.information(self, "Ficha", "\n".join(f"{k}: {v}" for k, v in rows))

    def _file_menu(self, view, pos) -> None:
        index = view.indexAt(pos)
        if not index.isValid():
            return
        entry = self.model.rows[index.row()]
        if entry not in self.selected():
            self._select_row(index.row())
        entries = self.selected() or [entry]
        menu = self.folder_menu(entry.path, None) if entry.is_dir and len(entries) == 1 else self.file_menu(entries)
        menu.exec(view.viewport().mapToGlobal(pos))

    def _tree_menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        if item is None:
            return
        node: Node = item.data(0, NODE_ROLE)
        if node.kind == "section":
            self.section_menu(node.ident).exec(self.tree.viewport().mapToGlobal(pos))
        elif node.path and not node.disabled:
            self.folder_menu(node.path, node).exec(self.tree.viewport().mapToGlobal(pos))


def main() -> None:
    if sys.stderr is None:
        sys.stdout = sys.stderr = open(HERE / "visor.log", "w", encoding="utf-8", buffering=1)
    app = QApplication(sys.argv)
    window = Window(DataSource())
    window.showMaximized() if not STATE_FILE.exists() else window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
