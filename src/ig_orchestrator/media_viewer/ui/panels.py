"""Folder tree (left) and preview of the current element (right)."""

from __future__ import annotations

from datetime import datetime
from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPixmap, QTextOption
from PySide6.QtWidgets import (QComboBox, QHeaderView, QLabel, QLineEdit, QPushButton, QSizePolicy,
                               QTextBrowser, QTreeWidgetItem, QVBoxLayout, QWidget)

from ig_orchestrator.media_viewer.files import Entry, path_key
from ig_orchestrator.media_viewer.library import ALL, MODES
from ig_orchestrator.media_viewer.texts import t
from ig_orchestrator.media_viewer.tree import FolderNode
from ig_orchestrator.media_viewer.ui.dragdrop import DropTree
from ig_orchestrator.media_viewer.ui.loading import Loader, Thumbnails, decode_image
from ig_orchestrator.media_viewer.ui.style import MUTED
from ig_orchestrator.media_viewer.view import human_duration, human_size

PATH_ROLE = Qt.ItemDataRole.UserRole
# same backgrounds as the catalog, with dark text so they read in both themes
TONES = {"favorite": "#d9ead3", "inactive": "#fff2cc", "deleted": "#f4cccc"}


class FolderTree(QWidget):
    folder_chosen = Signal(object)  # Path
    mode_changed = Signal(str)  # which library folders are shown

    def __init__(self) -> None:
        super().__init__()
        self.search = QLineEdit(placeholderText=t("viewer.tree.search"), clearButtonEnabled=True)
        self.tree = DropTree()
        self.tree.setHeaderLabels([t("viewer.tree.folder"), t("viewer.tree.count")])
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.setUniformRowHeights(True)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.currentItemChanged.connect(
            lambda item, _: item and self.folder_chosen.emit(item.data(0, PATH_ROLE)))
        self.search.textChanged.connect(self.apply_search)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.modes = QComboBox()
        self.modes.setToolTip(t("viewer.tree.mode_tip"))
        for mode in MODES:
            if mode == "only_deleted":
                self.modes.insertSeparator(self.modes.count())
            self.modes.addItem(t("viewer.tree.mode", value=t(f"catalog.mode.{mode}")), mode)
        self.set_mode(ALL)
        self.modes.currentIndexChanged.connect(lambda _: self.mode_changed.emit(self.mode()))
        layout.addWidget(self.search)
        layout.addWidget(self.modes)
        layout.addWidget(self.tree)

    def mode(self) -> str:
        return self.modes.currentData()

    def set_mode(self, mode: str) -> None:
        self.modes.setCurrentIndex(max(0, self.modes.findData(mode if mode in MODES else ALL)))

    def fill(self, index: int, root: FolderNode) -> None:
        """Rebuild one root (0 downloads, 1 library), keeping what was open, the current folder
        and the scroll."""

        wanted = path_key(root.path)
        found = next((i for i in range(self.tree.topLevelItemCount())
                      if path_key(self.tree.topLevelItem(i).data(0, PATH_ROLE)) == wanted), None)
        first = found is None
        expanded = {self._place(i) for i in self.items() if i.isExpanded()}
        current = self.current_path()
        scroll = self.tree.verticalScrollBar().value()
        self.tree.blockSignals(True)
        top = self._item(root)
        if first:  # the roots may arrive in any order
            self.tree.insertTopLevelItem(min(index, self.tree.topLevelItemCount()), top)
        else:
            self.tree.takeTopLevelItem(found)
            self.tree.insertTopLevelItem(found, top)
        for item in self.items():
            if self._place(item) in expanded:
                item.setExpanded(True)
        if first and index == 0:
            top.setExpanded(True)
        self.tree.blockSignals(False)
        if current:
            self.select_path(current)
        self.apply_search(self.search.text())
        self.tree.verticalScrollBar().setValue(scroll)

    @staticmethod
    def _place(item) -> tuple[str, str]:
        """An account can be under Favs, Deleted and the library at once: path and tree root."""

        top = item
        while top.parent():
            top = top.parent()
        return path_key(top.data(0, PATH_ROLE)), path_key(item.data(0, PATH_ROLE))

    def update_counts(self, roots: list[FolderNode]) -> None:
        """New numbers on the items there are: rebuilding thousands of them would stutter."""

        counts, pending = {}, [(path_key(r.path), r) for r in roots]
        while pending:
            top, node = pending.pop()
            counts[top, path_key(node.path)] = node.count
            pending += [(top, child) for child in node.children]
        for item in self.items():
            if (count := counts.get(self._place(item))) is not None:
                item.setText(1, str(count))

    def _item(self, node: FolderNode) -> QTreeWidgetItem:
        item = QTreeWidgetItem([node.label, str(node.count)])
        item.setData(0, PATH_ROLE, node.path)
        item.setToolTip(0, str(node.path))
        item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
        item.setForeground(1, QColor(MUTED))
        if node.tone:
            item.setBackground(0, QColor(TONES[node.tone]))
            item.setForeground(0, QColor("#202020"))
        item.setDisabled(not node.enabled)
        item.addChildren([self._item(child) for child in node.children])
        return item

    def items(self):
        stack = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())][::-1]
        while stack:
            item = stack.pop()
            yield item
            stack += [item.child(i) for i in range(item.childCount())][::-1]

    def current_path(self):
        item = self.tree.currentItem()
        return item.data(0, PATH_ROLE) if item else None

    def select_path(self, path) -> None:
        wanted = path_key(path)
        match = self.tree.currentItem()  # keep it if it already is that folder, wherever it hangs
        if match is None or path_key(match.data(0, PATH_ROLE)) != wanted:
            match = next((i for i in self.items() if path_key(i.data(0, PATH_ROLE)) == wanted), None)
        self.tree.blockSignals(True)
        self.tree.setCurrentItem(match)
        if match:
            self.tree.scrollToItem(match)
        self.tree.blockSignals(False)

    def apply_search(self, text: str) -> None:
        needle = text.casefold().strip()

        def visit(item, inside_match: bool) -> bool:
            match = bool(needle) and needle in item.text(0).casefold()
            below = False
            for index in range(item.childCount()):
                below |= visit(item.child(index), inside_match or match)
            item.setHidden(bool(needle) and not (match or below or inside_match))
            if needle and below:
                item.setExpanded(True)
            return match or below

        for index in range(self.tree.topLevelItemCount()):
            visit(self.tree.topLevelItem(index), False)


class Preview(QWidget):
    open_requested = Signal()

    def __init__(self, thumbs: Thumbnails) -> None:
        super().__init__()
        self.thumbs = thumbs
        self.entry: Entry | None = None
        self._pixmap = QPixmap()
        self._loader = Loader()
        self._loader.done.connect(self._on_loaded)
        thumbs.changed.connect(self._on_thumbnail)
        self.picture = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.picture.setMinimumSize(160, 200)
        self.picture.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.info = QTextBrowser()
        self.info.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.info.setFrameShape(QTextBrowser.Shape.NoFrame)
        self.info.setStyleSheet("background: transparent")
        self.info.setMinimumWidth(1)
        self.button = QPushButton(t("viewer.preview.open"))
        self.button.clicked.connect(lambda _=False: self.open_requested.emit())
        layout = QVBoxLayout(self)
        layout.addWidget(self.picture, 1)
        layout.addWidget(self.info, 1)
        layout.addWidget(self.button)
        self.show_entry(None)

    def show_entry(self, entry: Entry | None) -> None:
        self.entry = entry
        self._pixmap = QPixmap()
        self._loader.cancel()
        self.button.setVisible(entry is not None and not entry.is_dir)
        self.picture.setStyleSheet("")
        if entry is None:
            self.picture.setText(t("viewer.preview.title"))
            self.info.clear()
            return
        if entry.kind in ("dir", "other"):
            self.picture.setStyleSheet("font-size:72px")
            self.picture.setText("📁" if entry.is_dir else "📄")
        else:
            self.picture.setText("…")
        if entry.kind == "image":
            path = entry.path
            self._loader.submit(entry.key, lambda: decode_image(path.read_bytes(), 1200))
        elif entry.kind == "video":
            self._on_thumbnail(entry.key)
        self._describe()

    def stop(self) -> None:
        self._loader.stop()

    def _describe(self) -> None:
        entry = self.entry
        rows = [("viewer.info.name", entry.name)]
        if entry.name_date is not None:
            rows.append(("viewer.info.name_date", f"{entry.name_date:%Y-%m-%d %H:%M} UTC"))
        elif entry.media_id:
            rows.append(("viewer.info.published", f"{datetime.fromtimestamp(entry.age):%Y-%m-%d %H:%M}"))
        if entry.mtime:
            rows.append(("viewer.info.mtime", f"{datetime.fromtimestamp(entry.mtime):%Y-%m-%d %H:%M}"))
        if not entry.is_dir:
            rows.append(("viewer.info.size", human_size(entry.size)))
        if entry.key in self.thumbs.dims:
            width, height = self.thumbs.dims[entry.key]
            rows.append(("viewer.info.dims", f"{width} × {height}"))
        if duration := human_duration(self.thumbs.durations.get(entry.key)):
            rows.append(("viewer.info.duration", duration))
        if entry.media_id:
            rows.append(("viewer.info.media_id", entry.media_id))
        rows.append(("viewer.info.path", str(entry.path)))
        self.info.setHtml("".join(
            f"<p style='margin:2px 0'><span style='color:{MUTED}'>{t(key)}</span><br>{escape(value)}</p>"
            for key, value in rows))

    def _on_loaded(self, key, result, error) -> None:
        if self.entry is None or self.entry.key != key:
            return
        if error:
            self.picture.setText(t("viewer.no_preview"))
            return
        image, self.thumbs.dims[key] = result
        self._pixmap = QPixmap.fromImage(image)
        self._scale()
        self._describe()

    def _on_thumbnail(self, key: str) -> None:
        if self.entry is None or self.entry.kind != "video" or self.entry.key != key:
            return
        pixmap = self.thumbs.get(self.entry, 512)
        if pixmap is not None:
            self._pixmap = pixmap
            self._scale()
            self._describe()

    def _scale(self) -> None:
        if not self._pixmap.isNull():
            self.picture.setPixmap(self._pixmap.scaled(
                self.picture.size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._scale()
