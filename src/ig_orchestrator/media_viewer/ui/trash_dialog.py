"""The viewer's trash: restore or empty."""

from __future__ import annotations

from pathlib import PurePosixPath

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from ig_orchestrator.media_viewer.texts import t
from ig_orchestrator.media_viewer.view import human_size

REF_ROLE = Qt.ItemDataRole.UserRole


class TrashDialog(QDialog):
    def __init__(self, window) -> None:
        super().__init__(window)
        self.window_ = window
        self.setWindowTitle(t("viewer.trash.title"))
        self.resize(820, 460)
        self.list = QTreeWidget()
        self.list.setHeaderLabels([t("viewer.col.name"), t("viewer.trash.origin"),
                                   t("viewer.col.size"), t("viewer.trash.date")])
        self.list.setRootIsDecorated(False)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.total = QLabel()
        buttons = QHBoxLayout()
        buttons.addWidget(self.total, 1)
        for text, slot in (("viewer.trash.restore", self.restore_selected),
                           ("viewer.trash.empty", self.empty),
                           ("viewer.trash.close", self.accept)):
            button = QPushButton(t(text))
            button.setAutoDefault(False)
            button.clicked.connect(lambda _=False, s=slot: s())
            buttons.addWidget(button)
        layout = QVBoxLayout(self)
        layout.addWidget(self.list)
        layout.addLayout(buttons)
        self.fill()

    def fill(self) -> None:
        self.items = self.window_.trash_items()
        self.list.clear()
        for item in self.items:
            folder = str(PurePosixPath(item.original).parent)
            name = f"📁 {item.name}" if item.is_dir else item.name
            where = " · ".join(filter(None, (item.place, "" if folder == "." else folder)))
            row = QTreeWidgetItem([name, where, human_size(item.size), item.date])
            row.setData(0, REF_ROLE, item.ref)
            self.list.addTopLevelItem(row)
        for column, width in enumerate((300, 260, 90, 120)):
            self.list.setColumnWidth(column, width)
        self.total.setText(t("viewer.trash.total", count=len(self.items),
                             size=human_size(sum(i.size for i in self.items))))

    def restore_selected(self) -> None:
        refs = [row.data(0, REF_ROLE) for row in self.list.selectedItems()]
        if refs:
            self.window_.restore(refs)
            self.fill()

    def confirm(self, text: str) -> bool:
        answer = QMessageBox.question(self, t("viewer.trash.title"), text,
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def empty(self) -> None:
        if not self.items:
            return
        size = human_size(sum(i.size for i in self.items))
        if self.confirm(t("viewer.trash.confirm", count=len(self.items), size=size)):
            self.window_.empty_trash()
            self.fill()
