"""Choose the library folder something moves into."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QLineEdit, QPushButton, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from ig_orchestrator.media_viewer.library_move import Destination
from ig_orchestrator.media_viewer.texts import t

ID_ROLE = Qt.ItemDataRole.UserRole


class FolderPicker(QDialog):
    """``destinations`` is read again after «Nueva carpeta…», which ``create`` runs (``True`` if it made one)."""

    def __init__(self, what: str, destinations: Callable[[], list[Destination]], root: Path,
                 create: Callable[[Path], bool] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("viewer.move.pick_title"))
        self.resize(480, 620)
        self._destinations, self._root, self._create = destinations, Path(root), create
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(t("viewer.move.pick", what=what)))
        self.search = QLineEdit(placeholderText=t("viewer.tree.search"), clearButtonEnabled=True)
        self.search.textChanged.connect(self._filter)
        layout.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.currentItemChanged.connect(lambda *_: self._enable())
        self.tree.itemDoubleClicked.connect(lambda *_: self.accept() if self.chosen() else None)
        layout.addWidget(self.tree, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.new = QPushButton(t("viewer.menu.new_folder"))
        self.new.setVisible(create is not None)
        self.new.clicked.connect(self._new)
        buttons.addButton(self.new, QDialogButtonBox.ButtonRole.ActionRole)
        self.ok = buttons.addButton(t("viewer.move.pick_ok"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._fill()
        self._enable()

    def _fill(self, select: str = "") -> None:
        self.tree.clear()
        items: dict[int, QTreeWidgetItem] = {}
        found = self._destinations()
        known = {d.id for d in found}
        for dest in sorted(found, key=lambda d: d.rel.count("\\")):  # a parent before its children
            parent = items.get(dest.parent_id) if dest.parent_id in known else None
            item = QTreeWidgetItem(parent or self.tree.invisibleRootItem(), [dest.name])
            item.setData(0, ID_ROLE, dest.id)
            item.setToolTip(0, dest.rel)
            items[dest.id] = item
        self.tree.sortItems(0, Qt.SortOrder.AscendingOrder)
        for item in items.values():
            if item.parent() is None:
                item.setExpanded(True)
            if select and item.toolTip(0).casefold() == select.casefold():
                self.tree.setCurrentItem(item)
        self._filter(self.search.text())

    def _filter(self, text: str) -> None:
        needle = text.strip().casefold()

        def show(item: QTreeWidgetItem) -> bool:
            inside = [show(item.child(i)) for i in range(item.childCount())]
            visible = not needle or needle in item.toolTip(0).casefold() or any(inside)
            item.setHidden(not visible)
            if needle and any(inside):
                item.setExpanded(True)
            return visible

        for i in range(self.tree.topLevelItemCount()):
            show(self.tree.topLevelItem(i))

    def chosen(self) -> int | None:
        item = self.tree.currentItem()
        return None if item is None else int(item.data(0, ID_ROLE))

    def _enable(self) -> None:
        self.ok.setEnabled(self.chosen() is not None)
        self.new.setEnabled(self.chosen() is not None)

    def _new(self) -> None:
        item = self.tree.currentItem()
        if item is None or self._create is None:
            return
        parent = self._root / item.toolTip(0)
        if self._create(parent):
            self._fill(item.toolTip(0))


def pick_destination(what: str, destinations: Callable[[], list[Destination]], root: Path,
                     create: Callable[[Path], bool] | None, parent: QWidget | None = None) -> int | None:
    """The id of the chosen ``catalog_folders`` row, or ``None``."""

    dialog = FolderPicker(what, destinations, root, create, parent)
    return dialog.chosen() if dialog.exec() == QDialog.DialogCode.Accepted else None
