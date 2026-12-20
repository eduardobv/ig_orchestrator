"""Árbol de carpetas, vista previa y ventana de papelera."""

from __future__ import annotations

import os
from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from center import MIME
from data_source import DataSource, Entry, Node, key
from style import TONES, human_duration, human_size
from thumbs import ImageLoader, Thumbnails, decode_image

NODE_ROLE = Qt.ItemDataRole.UserRole


class FolderTree(QTreeWidget):
    dropped = Signal(object, object)  # ruta destino, ruta de carpeta arrastrada o None (ficheros)

    def __init__(self) -> None:
        super().__init__()
        self.setHeaderLabels(["Carpeta", "Nº"])
        self.header().setStretchLastSection(False)
        self.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.setUniformRowHeights(True)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.drag_node: Node | None = None

    def fill(self, nodes: list[Node]) -> None:
        expanded = {i.data(0, NODE_ROLE).ident for i in self.items() if i.isExpanded()}
        current = self.node().ident if self.node() else None
        scroll = self.verticalScrollBar().value()
        first = not self.topLevelItemCount()
        self.blockSignals(True)
        self.clear()
        for node in nodes:
            self.addTopLevelItem(self._item(node))
        for item in self.items():
            node = item.data(0, NODE_ROLE)
            if node.ident in expanded or (first and node.ident in ("downloads", "library")):
                item.setExpanded(True)
            if node.ident == current:
                self.setCurrentItem(item)
        self.blockSignals(False)
        self.verticalScrollBar().setValue(scroll)

    def _item(self, node: Node) -> QTreeWidgetItem:
        label = f"{node.label}   — {node.sublabel}" if node.sublabel else node.label
        item = QTreeWidgetItem([label, node.count])
        item.setData(0, NODE_ROLE, node)
        item.setToolTip(0, node.path or node.label)
        item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
        item.setForeground(1, QColor("#8b929a"))
        if node.disabled:
            item.setDisabled(True)
        if node.tone in TONES:
            for column in (0, 1):
                item.setBackground(column, QColor(TONES[node.tone]))
                item.setForeground(column, QColor("#1F2933"))
        for child in node.children:
            item.addChild(self._item(child))
        return item

    def items(self):
        stack = [self.topLevelItem(i) for i in range(self.topLevelItemCount())][::-1]
        while stack:
            item = stack.pop()
            yield item
            stack += [item.child(i) for i in range(item.childCount())][::-1]

    def node(self) -> Node | None:
        item = self.currentItem()
        return item.data(0, NODE_ROLE) if item else None

    def select_path(self, path: str) -> None:
        current = self.node()
        if current and current.path and key(current.path) == key(path):
            return
        for item in self.items():
            node = item.data(0, NODE_ROLE)
            if node.path and key(node.path) == key(path) and not node.ident.startswith(("favs", "inactive", "deleted")):
                self.blockSignals(True)
                self.setCurrentItem(item)
                self.scrollToItem(item)
                self.blockSignals(False)
                return
        self.blockSignals(True)
        self.setCurrentItem(None)
        self.blockSignals(False)

    def search(self, text: str) -> None:
        text = text.casefold().strip()

        def visit(item, parent_matches: bool) -> bool:
            match = bool(text) and text in item.data(0, NODE_ROLE).label.casefold()
            child_hit = False
            for i in range(item.childCount()):
                child_hit |= visit(item.child(i), parent_matches or match)
            item.setHidden(bool(text) and not (match or child_hit or parent_matches))
            if text and child_hit:
                item.setExpanded(True)
            return match or child_hit

        for i in range(self.topLevelItemCount()):
            visit(self.topLevelItem(i), False)

    # ------------------------------------------------------------------ arrastrar y soltar
    def startDrag(self, actions) -> None:
        node = self.node()
        if node and node.kind in ("folder", "account") and node.ident not in ("downloads", "library"):
            self.drag_node = node
            super().startDrag(actions)
            self.drag_node = None

    def dragEnterEvent(self, event) -> None:
        if event.source() is self or event.mimeData().hasFormat(MIME):
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        super().dragMoveEvent(event)  # auto-desplazamiento y apertura de ramas
        item = self.itemAt(event.position().toPoint())
        node = item.data(0, NODE_ROLE) if item else None
        if node and node.path and not node.disabled and (event.source() is self or event.mimeData().hasFormat(MIME)):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        item = self.itemAt(event.position().toPoint())
        node = item.data(0, NODE_ROLE) if item else None
        dragged = self.drag_node.path if event.source() is self and self.drag_node else None
        event.setDropAction(Qt.DropAction.IgnoreAction)  # Qt no debe tocar el árbol
        event.accept()
        if node and node.path:
            self.dropped.emit(node.path, dragged)


class TreePanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.search = QLineEdit(placeholderText="Buscar carpeta o cuenta…", clearButtonEnabled=True)
        self.tree = FolderTree()
        self.search.textChanged.connect(self.tree.search)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.search)
        layout.addWidget(self.tree)


class Preview(QWidget):
    open_requested = Signal()

    def __init__(self, source: DataSource, thumbs: Thumbnails) -> None:
        super().__init__()
        self.source, self.thumbs = source, thumbs
        self.entry: Entry | None = None
        self.pixmap = QPixmap()
        self.loader = ImageLoader(workers=1)
        self.loader.done.connect(self._on_loaded)
        thumbs.changed.connect(self._on_thumb)
        self.picture = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.picture.setMinimumSize(160, 200)
        self.picture.setSizePolicy(self.picture.sizePolicy().Policy.Ignored, self.picture.sizePolicy().Policy.Ignored)
        self.info = QLabel(wordWrap=True)
        self.info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.button = QPushButton("Ver en grande (Enter)")
        self.button.clicked.connect(lambda _=False: self.open_requested.emit())
        layout = QVBoxLayout(self)
        layout.addWidget(self.picture, 1)
        layout.addWidget(self.info)
        layout.addWidget(self.button)
        self.show_entry(None)

    def show_entry(self, entry: Entry | None) -> None:
        self.entry = entry
        self.pixmap = QPixmap()
        self.loader.cancel()
        self.button.setVisible(bool(entry) and not entry.is_dir)
        if entry is None:
            self.picture.setStyleSheet("")
            self.picture.setText("Vista previa")
            self.info.setText("")
            return
        self.picture.setStyleSheet("font-size:72px" if entry.is_dir or entry.kind == "other" else "")
        self.picture.setText("📁" if entry.is_dir else "…" if entry.kind != "other" else "📄")
        if entry.kind == "image" and not entry.virtual:
            path = entry.path
            self.loader.submit(path, lambda: decode_image(self.source.read_bytes(path), 1200))
        elif entry.kind == "video":
            self._on_thumb(key(entry.path), request=True)
        self._describe()

    def _describe(self) -> None:
        e = self.entry
        rows = [("Nombre", e.name)]
        if e.name_date:
            rows.append(("Fecha del nombre", e.name_date))
        elif e.media_id:
            rows.append(("Publicado (según media id)", f"{datetime.fromtimestamp(e.age):%Y-%m-%d %H:%M}"))
        if e.mtime:
            rows.append(("Fecha del archivo", f"{datetime.fromtimestamp(e.mtime):%Y-%m-%d %H:%M}"))
        if not e.is_dir:
            rows.append(("Tamaño", human_size(e.size)))
        if e.dims:
            rows.append(("Medidas", f"{e.dims[0]} × {e.dims[1]}"))
        if e.duration:
            rows.append(("Duración", human_duration(e.duration)))
        if e.media_id:
            rows.append(("Media id", e.media_id))
        rows.append(("Ruta", os.path.join(e.folder, e.name)))
        self.info.setTextFormat(Qt.TextFormat.RichText)
        html = "".join(
            f"<p style='margin:2px 0'><span style='color:#8b929a'>{k}</span><br>"
            f"{str(v).replace('&', '&amp;').replace('<', '&lt;').replace(chr(92), chr(92) + '<wbr>')}</p>"
            for k, v in rows
        )
        self.info.setText(html)

    def _on_loaded(self, path, result, error) -> None:
        if self.entry is None or self.entry.path != path:
            return
        if error:
            self.picture.setText("No se pudo leer")
            return
        image, self.entry.dims = result
        self.pixmap = QPixmap.fromImage(image)
        self._scale()
        self._describe()

    def _on_thumb(self, path_key: str, request: bool = False) -> None:
        e = self.entry
        if e is None or e.kind != "video" or key(e.path) != path_key:
            return
        pix = self.thumbs.get(e, 512)
        if pix is not None:
            self.pixmap = pix
            self._scale()
            if not request:
                self._describe()

    def _scale(self) -> None:
        if not self.pixmap.isNull():
            self.picture.setPixmap(self.pixmap.scaled(self.picture.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._scale()


class TrashDialog(QDialog):
    def __init__(self, source: DataSource, parent) -> None:
        super().__init__(parent)
        self.source = source
        self.changed = False
        self.setWindowTitle("Papelera (simulada)")
        self.resize(760, 420)
        self.list = QTreeWidget()
        self.list.setHeaderLabels(["Nombre", "Estaba en", "Tamaño", "Borrado"])
        self.list.setRootIsDecorated(False)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.total = QLabel()
        restore = QPushButton("Restaurar")
        restore.clicked.connect(lambda _=False: self._restore())
        empty = QPushButton("Vaciar…")
        empty.clicked.connect(lambda _=False: self._empty())
        close = QPushButton("Cerrar")
        close.clicked.connect(lambda _=False: self.accept())
        buttons = QHBoxLayout()
        buttons.addWidget(self.total, 1)
        for button in (restore, empty, close):
            buttons.addWidget(button)
        layout = QVBoxLayout(self)
        layout.addWidget(self.list)
        layout.addLayout(buttons)
        self._fill()

    def _fill(self) -> None:
        self.list.clear()
        for item in reversed(self.source.trash):
            row = QTreeWidgetItem([item.name + ("" if item.entry else "  (ejemplo)"), item.origin,
                                   human_size(item.size), item.date])
            row.setData(0, NODE_ROLE, item.ident)
            self.list.addTopLevelItem(row)
        for column, width in enumerate((260, 290, 80, 90)):
            self.list.setColumnWidth(column, width)
        total = sum(i.size for i in self.source.trash)
        self.total.setText(f"{len(self.source.trash)} elementos · ocupan {human_size(total)}")

    def _restore(self) -> None:
        idents = {i.data(0, NODE_ROLE) for i in self.list.selectedItems()}
        if idents:
            self.source.restore(idents)
            self.changed = True
            self._fill()

    def _empty(self) -> None:
        total = human_size(sum(i.size for i in self.source.trash))
        answer = QMessageBox.question(self, "Vaciar papelera (simulado)",
                                      f"¿Borrar definitivamente {len(self.source.trash)} elementos ({total})?\n\n"
                                      "Simulado: no se borra nada.")
        if answer == QMessageBox.StandardButton.Yes:
            self.source.empty_trash()
            self.changed = True
            self._fill()
