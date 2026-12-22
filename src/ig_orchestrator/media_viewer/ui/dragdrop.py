"""Drag folders, accounts (feat-gui-75) and files (feat-uc2-48) onto the tree.

Dropping never moves anything by itself: the tree only says *what* was dropped *where*; the window
shows the preview and asks, as for «Mover a…».
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QMimeData, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QTreeWidget, QTreeWidgetItem

MIME = "application/x-ig-viewer-paths"
PATH_ROLE = Qt.ItemDataRole.UserRole


def encode(paths: list[Path]) -> QMimeData:
    data = QMimeData()
    data.setData(MIME, "\n".join(str(p) for p in paths).encode("utf-8"))
    return data


def decode(data: QMimeData) -> list[Path]:
    if not data.hasFormat(MIME):
        return []
    text = bytes(data.data(MIME)).decode("utf-8")
    return [Path(line) for line in text.split("\n") if line]


def _inside(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


class DropTree(QTreeWidget):
    """Also a source: its folders can be dragged to another folder of the same tree."""

    dropped = Signal(list, object)  # paths, folder they were dropped on

    def __init__(self) -> None:
        super().__init__()
        self.accepts: Callable[[Path, list[Path]], bool] = lambda _path, _dragged: False  # set by the window
        self._paths: list[Path] = []
        self._verdicts: dict[str, bool] = {}
        self.setAcceptDrops(True)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDropIndicatorShown(True)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)

    # -- as a source ---------------------------------------------------------
    def mimeTypes(self) -> list[str]:
        return [MIME]

    def mimeData(self, items: list[QTreeWidgetItem]) -> QMimeData:
        paths = [i.data(0, PATH_ROLE) for i in items if not str(i.data(0, PATH_ROLE)).startswith("?")]
        return encode([Path(p) for p in paths])

    # -- as a target ---------------------------------------------------------
    def _verdict(self, item: QTreeWidgetItem | None) -> bool:
        if item is None:
            return False
        target = Path(item.data(0, PATH_ROLE))
        key = str(target)
        if key not in self._verdicts:  # asked once per folder in each drag
            self._verdicts[key] = (not any(_inside(target, p) for p in self._paths)  # not into itself
                                   and bool(self._paths) and self.accepts(target, self._paths))
        return self._verdicts[key]

    def dragEnterEvent(self, event) -> None:
        self._paths, self._verdicts = decode(event.mimeData()), {}
        if self._paths:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        item = self.itemAt(event.position().toPoint())
        super().dragMoveEvent(event)  # the indicator and the scrolling
        if self._verdict(item):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._paths, self._verdicts = [], {}
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        item = self.itemAt(event.position().toPoint())
        paths, ok = list(self._paths), self._verdict(item)
        self._paths, self._verdicts = [], {}
        self.setState(QAbstractItemView.State.NoState)
        self.viewport().update()
        if not ok:
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()  # nothing moves inside the widget: the window decides
        self.dropped.emit(paths, Path(item.data(0, PATH_ROLE)))
