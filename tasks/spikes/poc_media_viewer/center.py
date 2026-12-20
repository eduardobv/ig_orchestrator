"""Modelo de la carpeta abierta, rejilla de miniaturas y vista de detalles."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QAbstractTableModel, QMimeData, QModelIndex, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QListView, QStyle, QStyledItemDelegate, QTreeView)

from data_source import Entry, key
from style import draw_folder, draw_play, human_duration, human_size
from thumbs import Thumbnails

MIME = "application/x-visor-poc"
COLUMNS = ["", "Nombre", "Tipo", "Fecha del nombre", "Fecha del archivo", "Tamaño", "Dimensiones", "Origen"]
KIND_NAMES = {"dir": "Carpeta", "image": "Foto", "video": "Vídeo", "other": "Otro"}


class EntryModel(QAbstractTableModel):
    def __init__(self, thumbs: Thumbnails) -> None:
        super().__init__()
        self.thumbs = thumbs
        self.all: list[Entry] = []
        self.rows: list[Entry] = []
        self.sort_by, self.descending = "age", True
        self.kinds, self.text = "all", ""
        self.groups: dict[str, int] = {}  # duplicados: pkey -> grupo
        self._rows_by_key: dict[str, int] = {}
        self.thumbs.changed.connect(self._on_thumb)

    def set_entries(self, entries: list[Entry]) -> None:
        self.all = list(entries)
        self.refresh()

    def _filtered(self, entries: list[Entry]) -> list[Entry]:
        text = self.text.casefold()
        return [e for e in entries
                if (not text or text in e.name.casefold() or text in e.origin.casefold())
                and (not self.groups or e.pkey in self.groups)
                and (self.kinds == "all" or e.is_dir or e.kind == self.kinds)]

    def append(self, entries: list[Entry]) -> None:
        """Carga por tandas: se añade al final sin mover lo que ya se ve."""
        self.all += entries
        rows = self._filtered(entries)
        if not rows:
            return
        start = len(self.rows)
        self.beginInsertRows(QModelIndex(), start, start + len(rows) - 1)
        self.rows += rows
        self._rows_by_key.update((e.pkey, start + i) for i, e in enumerate(rows))
        self.endInsertRows()

    def refresh(self) -> None:
        self.beginResetModel()
        if self.groups:  # un grupo con un solo superviviente ya no es duplicado
            counts: dict[int, int] = {}
            for entry in self.all:
                number = self.groups.get(entry.pkey)
                if number:
                    counts[number] = counts.get(number, 0) + 1
            self.groups = {k: n for k, n in self.groups.items() if counts.get(n, 0) > 1} or {"": 0}
        rows = self._filtered(self.all)
        getter = {
            "name": lambda e: e.name.casefold(), "age": lambda e: e.age, "size": lambda e: e.size,
            "kind": lambda e: (e.kind, e.ext), "mtime": lambda e: e.mtime,
            "origin": lambda e: (e.origin.casefold(), e.age),
            "namedate": lambda e: e.name_date, "dims": lambda e: (e.dims or (0, 0))[0] * (e.dims or (0, 0))[1],
        }[self.sort_by]
        folders = sorted((e for e in rows if e.is_dir), key=lambda e: e.name.casefold())
        files = sorted((e for e in rows if not e.is_dir), key=getter, reverse=self.descending)
        if self.groups:
            folders = []
            files = sorted((e for e in rows if not e.is_dir),
                           key=lambda e: (self.groups[e.pkey], -e.size, e.mtime, e.pkey))
        self.rows = folders + files
        self._rows_by_key = {e.pkey: i for i, e in enumerate(self.rows)}
        self.endResetModel()

    def sort(self, column: int, order=Qt.SortOrder.AscendingOrder) -> None:
        field = {1: "name", 2: "kind", 3: "namedate", 4: "mtime", 5: "size", 6: "dims", 7: "origin"}.get(column)
        if field:
            self.sort_by, self.descending = field, order == Qt.SortOrder.DescendingOrder
            self.refresh()

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return COLUMNS[section]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        entry, column = self.rows[index.row()], index.column()
        if role == Qt.ItemDataRole.ToolTipRole:
            return f"{entry.name}\n{human_size(entry.size)}" if not entry.is_dir else entry.name
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if column == 1:
            return entry.name
        if column == 2:
            return KIND_NAMES[entry.kind] + (f" · {entry.ext}" if entry.ext else "")
        if column == 3:
            if entry.name_date:
                return entry.name_date
            return f"≈ {datetime.fromtimestamp(entry.age):%Y-%m-%d}" if entry.media_id else ""
        if column == 4:
            return f"{datetime.fromtimestamp(entry.mtime):%Y-%m-%d %H:%M}" if entry.mtime else ""
        if column == 5:
            return "" if entry.is_dir else human_size(entry.size)
        if column == 6:
            return f"{entry.dims[0]}×{entry.dims[1]}" if entry.dims else ""
        if column == 7:
            return entry.origin
        return None

    def flags(self, index):
        flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        return flags | Qt.ItemFlag.ItemIsDragEnabled if index.isValid() else flags

    def mimeTypes(self):
        return [MIME]

    def mimeData(self, indexes):
        data = QMimeData()
        data.setData(MIME, b"files")
        return data

    def row_of(self, path: str) -> int:
        return self._rows_by_key.get(key(path), -1)

    def _on_thumb(self, path_key: str) -> None:
        row = self._rows_by_key.get(path_key)
        if row is not None and row < len(self.rows):
            self.dataChanged.emit(self.index(row, 0), self.index(row, len(COLUMNS) - 1))


class TileDelegate(QStyledItemDelegate):
    def __init__(self, thumbs: Thumbnails, parent=None) -> None:
        super().__init__(parent)
        self.thumbs = thumbs
        self.side = 220
        self.show_names = True
        self.checks = False

    def sizeHint(self, option, index):
        return QSize(self.side + 8, self.side + 8 + (20 if self.show_names else 0))

    def paint(self, painter: QPainter, option, index) -> None:
        entry: Entry = index.model().rows[index.row()]
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        cell = QRectF(option.rect).adjusted(2, 2, -2, -2)
        image_rect = QRectF(cell.center().x() - self.side / 2, cell.top() + 2, self.side, self.side)
        tile = option.palette.color(QPalette.ColorRole.AlternateBase)
        if selected:
            tile = QColor(37, 99, 235, 60)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(tile)
        painter.drawRoundedRect(cell, 6, 6)
        number = index.model().groups.get(entry.pkey)
        if number and not selected:  # fondo alterno para ver dónde acaba cada grupo
            painter.setBrush(QColor(245, 158, 11, 70) if number % 2 else QColor(16, 185, 129, 70))
            painter.drawRoundedRect(cell, 6, 6)
        kind = entry.kind
        if kind == "dir":
            draw_folder(painter, image_rect)
        elif kind == "other":
            self._label(painter, option, image_rect, "📄\n" + (entry.ext.upper() or "?"))
        else:
            pix = self.thumbs.get(entry, self.side)
            if pix is None:
                failed = key(entry.path) in self.thumbs.failed
                self._label(painter, option, image_rect, "sin vista" if failed else "…")
            else:
                size = pix.size().scaled(int(self.side), int(self.side), Qt.AspectRatioMode.KeepAspectRatio)
                target = QRectF(image_rect.center().x() - size.width() / 2,
                                image_rect.center().y() - size.height() / 2, size.width(), size.height())
                painter.drawPixmap(target, pix, QRectF(pix.rect()))
            if kind == "video":
                draw_play(painter, image_rect.center(), max(12, self.side * 0.11))
                if entry.duration:
                    self._badge(painter, image_rect, human_duration(entry.duration), right=True)
        if entry.origin and entry.origin != "raíz":
            self._badge(painter, image_rect, entry.origin, right=False)
        if number:
            text = f"grupo {number}"
            width = painter.fontMetrics().horizontalAdvance(text) + 10
            badge = QRectF(image_rect.right() - width - 4, image_rect.top() + 4, width, 18)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 160))
            painter.drawRoundedRect(badge, 4, 4)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, text)
        if self.checks:
            box = QRectF(image_rect.left() + 6, image_rect.top() + 6, 20, 20)
            painter.setPen(QColor("#ffffff"))
            painter.setBrush(QColor("#2563EB") if selected else QColor(0, 0, 0, 90))
            painter.drawRoundedRect(box, 4, 4)
            if selected:
                painter.drawText(box, Qt.AlignmentFlag.AlignCenter, "✓")
        if selected:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            pen = painter.pen()
            pen.setColor(QColor("#2563EB"))
            pen.setWidth(3)
            painter.setPen(pen)
            painter.drawRoundedRect(cell, 6, 6)
        if self.show_names:
            painter.setPen(option.palette.color(QPalette.ColorRole.Text))
            name_rect = QRectF(cell.left() + 4, image_rect.bottom() + 1, cell.width() - 8, 18)
            text = option.fontMetrics.elidedText(entry.name, Qt.TextElideMode.ElideMiddle, int(name_rect.width()))
            painter.drawText(name_rect, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

    @staticmethod
    def _label(painter, option, rect, text) -> None:
        painter.setPen(option.palette.color(QPalette.ColorRole.Mid))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    @staticmethod
    def _badge(painter, rect, text, right: bool) -> None:
        if not right:  # que un nombre de cuenta largo no pise la duración
            text = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(rect.width() * 0.6))
        width = painter.fontMetrics().horizontalAdvance(text) + 10
        x = rect.right() - width - 4 if right else rect.left() + 4
        box = QRectF(x, rect.bottom() - 22, width, 18)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 160))
        painter.drawRoundedRect(box, 4, 4)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)


class DetailThumbDelegate(QStyledItemDelegate):
    def __init__(self, thumbs: Thumbnails, parent=None) -> None:
        super().__init__(parent)
        self.thumbs = thumbs

    def sizeHint(self, option, index):
        return QSize(60, 56)

    def paint(self, painter, option, index) -> None:
        super().paint(painter, option, index)
        entry = index.model().rows[index.row()]
        rect = QRectF(option.rect).adjusted(3, 2, -3, -2)
        painter.save()
        if entry.is_dir:
            draw_folder(painter, rect)
        elif entry.kind in ("image", "video"):
            pix = self.thumbs.get(entry, 128)
            if pix is not None:
                size = pix.size().scaled(rect.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
                target = QRectF(rect.center().x() - size.width() / 2, rect.center().y() - size.height() / 2,
                                size.width(), size.height())
                painter.drawPixmap(target, pix, QRectF(pix.rect()))
            if entry.kind == "video":
                draw_play(painter, rect.center(), 9)
        else:
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "📄")
        painter.restore()


class Grid(QListView):
    zoom = Signal(int)

    def __init__(self, model: EntryModel, delegate: TileDelegate) -> None:
        super().__init__()
        self.delegate = delegate
        self.setModel(model)
        self.setItemDelegate(delegate)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setLayoutMode(QListView.LayoutMode.Batched)
        self.setBatchSize(500)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSelectionRectVisible(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.apply_size()

    def apply_size(self) -> None:
        hint = self.delegate.sizeHint(None, None)
        width = hint.width() + 6
        available = self.viewport().width() - 2
        columns = max(1, available // width)
        if self.model().rowCount() >= columns:
            width = max(width, available // columns)
        self.setGridSize(QSize(width, hint.height() + 6))
        self.verticalScrollBar().setSingleStep(max(20, self.delegate.side // 3))

    def resizeEvent(self, event) -> None:
        self.apply_size()
        super().resizeEvent(event)

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom.emit(24 if event.angleDelta().y() > 0 else -24)
            event.accept()
        else:
            super().wheelEvent(event)

    def startDrag(self, actions) -> None:  # sin imagen de arrastre de cientos de elementos
        indexes = self.selectedIndexes()
        if indexes:
            from PySide6.QtGui import QDrag

            drag = QDrag(self)
            drag.setMimeData(self.model().mimeData(indexes))
            drag.exec(Qt.DropAction.MoveAction)


class Details(QTreeView):
    def __init__(self, model: EntryModel, thumbs: Thumbnails) -> None:
        super().__init__()
        self.setModel(model)
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.setItemDelegateForColumn(0, DetailThumbDelegate(thumbs, self))
        header = self.header()
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.sectionClicked.connect(lambda c: model.sort(c, header.sortIndicatorOrder()))
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for column, width in enumerate((66, 250, 80, 135, 125, 70, 90, 70)):
            self.setColumnWidth(column, width)


class ScrollCanceller:
    """Al desplazar, olvida las lecturas pendientes; el repintado vuelve a pedir lo visible."""

    def __init__(self, view, thumbs: Thumbnails) -> None:
        self.timer = QTimer(view, singleShot=True, interval=60)
        self.timer.timeout.connect(lambda: (thumbs.cancel(), view.viewport().update()))
        view.verticalScrollBar().valueChanged.connect(lambda _: self.timer.isActive() or self.timer.start())
