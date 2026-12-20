"""Model of the open folder, thumbnail grid and details table."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QListView, QStyle, QStyledItemDelegate,
                               QTreeView)

from ig_orchestrator.media_viewer.files import ROOT_ORIGIN, Entry
from ig_orchestrator.media_viewer.texts import t
from ig_orchestrator.media_viewer.ui.dragdrop import MIME, encode
from ig_orchestrator.media_viewer.ui.loading import Thumbnails
from ig_orchestrator.media_viewer.ui.style import ACCENT, draw_badge, draw_folder, draw_play
from ig_orchestrator.media_viewer.view import (filter_entries, human_duration, human_size, sort_entries,
                                               sort_key)

# (text key, sort field, width)
COLUMNS = (
    ("", None, 66),
    ("viewer.col.name", "name", 260),
    ("viewer.col.kind", "kind", 90),
    ("viewer.col.name_date", "age", 135),
    ("viewer.col.mtime", "mtime", 130),
    ("viewer.col.size", "size", 75),
    ("viewer.col.dims", "dims", 95),
    ("viewer.col.origin", "origin", 80),
    ("viewer.col.group", None, 130),  # only in the duplicates view
    ("viewer.col.place", None, 300),
)
DUPLICATE_COLUMNS = (8, 9)
_BAND = QColor(245, 158, 11, 45)  # odd groups of duplicates


def group_text(entry: Entry) -> str:
    text = t("viewer.duplicates.group", number=entry.group)
    if entry.keeper or entry.cross:
        text += " · " + t("viewer.duplicates.cross" if entry.cross else "viewer.duplicates.keeper")
    return text


def name_date_text(entry: Entry) -> str:
    if entry.name_date is not None:
        return f"{entry.name_date:%Y-%m-%d %H:%M}"
    return f"≈ {datetime.fromtimestamp(entry.age):%Y-%m-%d}" if entry.media_id else ""


class EntryModel(QAbstractTableModel):
    def __init__(self, thumbs: Thumbnails) -> None:
        super().__init__()
        self.thumbs = thumbs
        self.entries: list[Entry] = []  # everything listed
        self.rows: list[Entry] = []  # filtered and sorted
        self.sort_field, self.descending = "age", True
        self.kinds, self.text = "all", ""
        self.by_account = False  # «Mostrar solo»: the origin of an entry is its account
        self._row_by_key: dict[str, int] = {}
        self.size = 0  # bytes of the rows
        self.in_order = True  # False: something was appended out of place
        thumbs.changed.connect(self._on_thumbnail)

    def set_entries(self, entries: list[Entry]) -> None:
        self.entries = list(entries)
        self.refresh()

    def refresh(self) -> None:
        self.beginResetModel()
        self.rows = self._arrange(self.entries)
        self._row_by_key = {e.key: row for row, e in enumerate(self.rows)}
        self.size, self.in_order = sum(e.size for e in self.rows), True
        self.endResetModel()

    def _dims(self, entry: Entry):
        return self.thumbs.dims.get(entry.key)

    def _arrange(self, entries: list[Entry]) -> list[Entry]:
        return sort_entries(filter_entries(entries, self.kinds, self.text),
                            self.sort_field, self.descending, self._dims)

    def append(self, entries: list[Entry]) -> None:
        """Add files at the end without rebuilding, so hundreds of thousands stay usable."""

        self.entries.extend(entries)
        added = self._arrange(entries)
        if not added:
            return
        first = len(self.rows)
        if first:
            key = sort_key(self.sort_field, self._dims)
            last, new = key(self.rows[-1]), key(added[0])
            if (new > last) if self.descending else (new < last):
                self.in_order = False
        self.beginInsertRows(QModelIndex(), first, first + len(added) - 1)
        self.rows.extend(added)
        for row, entry in enumerate(added, first):
            self._row_by_key[entry.key] = row
        self.size += sum(e.size for e in added)
        self.endInsertRows()

    def remove(self, keys: set[str]) -> None:
        """Take entries off without rebuilding (a few blocks of rows) or sorting again."""

        self.entries = [e for e in self.entries if e.key not in keys]
        rows = sorted(r for k in keys if (r := self._row_by_key.get(k)) is not None)
        if not rows:
            return
        self.size -= sum(self.rows[r].size for r in rows)
        spans = [[rows[0], rows[0]]]
        for row in rows[1:]:
            if row == spans[-1][1] + 1:
                spans[-1][1] = row
            else:
                spans.append([row, row])
        if len(spans) > 200:  # scattered all over: one reset is cheaper
            self.beginResetModel()
            self.rows = [e for e in self.rows if e.key not in keys]
            self._row_by_key = {e.key: row for row, e in enumerate(self.rows)}
            self.endResetModel()
            return
        for first, last in reversed(spans):
            self.beginRemoveRows(QModelIndex(), first, last)
            del self.rows[first:last + 1]
            self.endRemoveRows()
        self._row_by_key = {e.key: row for row, e in enumerate(self.rows)}

    def row_of(self, key: str) -> int:
        return self._row_by_key.get(key, -1)

    def flags(self, index):
        """Only folders (accounts and groups) are dragged, to be dropped on the tree."""

        flags = super().flags(index) & ~Qt.ItemFlag.ItemIsDropEnabled
        if index.isValid() and index.row() < len(self.rows) and self.rows[index.row()].is_dir:
            return flags | Qt.ItemFlag.ItemIsDragEnabled
        return flags & ~Qt.ItemFlag.ItemIsDragEnabled

    def mimeTypes(self) -> list[str]:
        return [MIME]

    def mimeData(self, indexes):
        rows = sorted({i.row() for i in indexes if i.isValid() and i.row() < len(self.rows)})
        return encode([self.rows[r].path for r in rows if self.rows[r].is_dir])

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            key = COLUMNS[section][0]
            if self.by_account and key == "viewer.col.origin":
                key = "viewer.col.account"
            return t(key) if key else ""
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        entry = self.rows[index.row()]
        if role == Qt.ItemDataRole.ToolTipRole:
            if entry.is_dir:
                return entry.name
            text = f"{entry.name}\n{human_size(entry.size)}"
            return f"{text}\n{group_text(entry)}\n{entry.origin} · {entry.place}" if entry.group else text
        if role == Qt.ItemDataRole.BackgroundRole:
            return _BAND if entry.group % 2 else None
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        column = index.column()
        if column == 1:
            return entry.name
        if column == 2:
            kind = t(f"viewer.kind.{entry.kind}")
            return f"{kind} · {entry.extension}" if entry.extension else kind
        if column == 3:
            return name_date_text(entry)
        if column == 4:
            return f"{datetime.fromtimestamp(entry.mtime):%Y-%m-%d %H:%M}" if entry.mtime else ""
        if column == 5:
            return "" if entry.is_dir else human_size(entry.size)
        if column == 6:
            dims = self.thumbs.dims.get(entry.key)
            return f"{dims[0]}×{dims[1]}" if dims else ""
        if column == 7:
            return entry.origin
        if column == 8:
            return group_text(entry) if entry.group else ""
        if column == 9:
            return entry.place
        return None

    def _on_thumbnail(self, key: str) -> None:
        row = self._row_by_key.get(key)
        if row is not None and row < len(self.rows):
            self.dataChanged.emit(self.index(row, 0), self.index(row, len(COLUMNS) - 1))


class TileDelegate(QStyledItemDelegate):
    def __init__(self, thumbs: Thumbnails, parent=None) -> None:
        super().__init__(parent)
        self.thumbs = thumbs
        self.side = 220
        self.show_names = True
        self.checks = False
        self.groups = False  # duplicates view: two more lines under each tile

    def sizeHint(self, option, index) -> QSize:
        lines = (20 if self.show_names else 0) + (36 if self.groups else 0)
        return QSize(self.side + 8, self.side + 8 + lines)

    def paint(self, painter: QPainter, option, index) -> None:
        entry = index.model().rows[index.row()]
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        cell = QRectF(option.rect).adjusted(2, 2, -2, -2)
        area = QRectF(cell.center().x() - self.side / 2, cell.top() + 2, self.side, self.side)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(37, 99, 235, 60) if selected
                         else option.palette.color(QPalette.ColorRole.AlternateBase))
        painter.drawRoundedRect(cell, 6, 6)
        if entry.group % 2 and not selected:
            painter.setBrush(_BAND)
            painter.drawRoundedRect(cell, 6, 6)
        self._paint_content(painter, option, area, entry)
        if entry.origin and entry.origin != ROOT_ORIGIN:
            draw_badge(painter, area, entry.origin, right=False)
        if selected:
            pen = painter.pen()
            pen.setStyle(Qt.PenStyle.SolidLine)
            pen.setColor(QColor(ACCENT))
            pen.setWidth(3)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(cell, 6, 6)
        if self.checks:
            box = QRectF(area.left() + 6, area.top() + 6, 20, 20)
            painter.setPen(QColor("#ffffff"))
            painter.setBrush(QColor(ACCENT) if selected else QColor(0, 0, 0, 90))
            painter.drawRoundedRect(box, 4, 4)
            if selected:
                painter.drawText(box, Qt.AlignmentFlag.AlignCenter, "✓")
        if self.show_names:
            painter.setPen(option.palette.color(QPalette.ColorRole.Text))
            name_area = QRectF(cell.left() + 4, area.bottom() + 1, cell.width() - 8, 18)
            name = option.fontMetrics.elidedText(entry.name, Qt.TextElideMode.ElideMiddle,
                                                 int(name_area.width()))
            painter.drawText(name_area, Qt.AlignmentFlag.AlignCenter, name)
        if self.groups and entry.group:
            top = area.bottom() + 1 + (18 if self.show_names else 0)
            painter.setPen(option.palette.color(QPalette.ColorRole.Text))
            for number, text in enumerate((group_text(entry), entry.place)):
                line = QRectF(cell.left() + 4, top + 18 * number, cell.width() - 8, 18)
                text = option.fontMetrics.elidedText(text, Qt.TextElideMode.ElideMiddle, int(line.width()))
                painter.drawText(line, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

    def _paint_content(self, painter, option, area: QRectF, entry: Entry) -> None:
        if entry.kind == "dir":
            draw_folder(painter, area)
            return
        if entry.kind == "other":
            self._note(painter, option, area, "📄\n" + (entry.extension.upper() or "?"))
            return
        pixmap = self.thumbs.get(entry, self.side)
        if pixmap is None:
            self._note(painter, option, area,
                       t("viewer.no_preview") if entry.key in self.thumbs.failed else "…")
        else:
            size = pixmap.size().scaled(self.side, self.side, Qt.AspectRatioMode.KeepAspectRatio)
            target = QRectF(area.center().x() - size.width() / 2, area.center().y() - size.height() / 2,
                            size.width(), size.height())
            painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
        if entry.kind == "video":
            draw_play(painter, area.center(), max(12, self.side * 0.11))
            duration = human_duration(self.thumbs.durations.get(entry.key))
            if duration:
                draw_badge(painter, area, duration, right=True)

    @staticmethod
    def _note(painter, option, area: QRectF, text: str) -> None:
        painter.setPen(option.palette.color(QPalette.ColorRole.Mid))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, text)


class _DetailThumbnail(QStyledItemDelegate):
    def __init__(self, thumbs: Thumbnails, parent=None) -> None:
        super().__init__(parent)
        self.thumbs = thumbs

    def sizeHint(self, option, index) -> QSize:
        return QSize(60, 56)

    def paint(self, painter, option, index) -> None:
        super().paint(painter, option, index)
        entry = index.model().rows[index.row()]
        area = QRectF(option.rect).adjusted(3, 2, -3, -2)
        painter.save()
        if entry.is_dir:
            draw_folder(painter, area)
        elif entry.kind == "other":
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "📄")
        else:
            pixmap = self.thumbs.get(entry, 128)
            if pixmap is not None:
                size = pixmap.size().scaled(area.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
                target = QRectF(area.center().x() - size.width() / 2,
                                area.center().y() - size.height() / 2, size.width(), size.height())
                painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
            if entry.kind == "video":
                draw_play(painter, area.center(), 9)
        painter.restore()


class Grid(QListView):
    zoom = Signal(int)

    def __init__(self, model: EntryModel, delegate: TileDelegate) -> None:
        super().__init__()
        self.delegate = delegate
        self.setModel(model)
        self.setItemDelegate(delegate)
        # A wrapping list, not IconMode: the same look, and hundreds of thousands lay out much faster.
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setLayoutMode(QListView.LayoutMode.Batched)  # or a big list freezes the window
        self.setBatchSize(5000)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSelectionRectVisible(True)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.apply_size()

    def apply_size(self) -> None:
        """Spread the columns over the whole width."""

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


class Details(QTreeView):
    def __init__(self, model: EntryModel, thumbs: Thumbnails) -> None:
        super().__init__()
        self.setModel(model)
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.setItemDelegateForColumn(0, _DetailThumbnail(thumbs, self))
        header = self.header()
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for column, (_, _, width) in enumerate(COLUMNS):
            self.setColumnWidth(column, width)

    def show_sort(self, field: str, descending: bool) -> None:
        column = next((i for i, c in enumerate(COLUMNS) if c[1] == field), 0)
        order = Qt.SortOrder.DescendingOrder if descending else Qt.SortOrder.AscendingOrder
        self.header().setSortIndicator(column, order)


def cancel_reads_on_scroll(view: QAbstractItemView, thumbs: Thumbnails) -> None:
    """Forget pending reads while scrolling; repainting asks again for what is visible."""

    timer = QTimer(view, singleShot=True, interval=60)
    timer.timeout.connect(lambda: (thumbs.cancel(), view.viewport().update()))
    view.verticalScrollBar().valueChanged.connect(lambda _: timer.isActive() or timer.start())
