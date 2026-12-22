"""Where to move some files, with a preview of what would happen (feat-uc2-48)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ig_orchestrator.media_viewer.file_move import MovePlan
from ig_orchestrator.media_viewer.file_ops import NO_CHANGE
from ig_orchestrator.media_viewer.files import MEDIA_SUBFOLDERS
from ig_orchestrator.media_viewer.texts import t

MAX_ROWS = 400


class MoveDialog(QDialog):
    def __init__(self, count: int, plan: Callable[[Path], list[MovePlan]],
                 notes: Callable[[list[MovePlan]], list[str]], folders: list[tuple[str, Path, bool]],
                 destination: Path | None = None, relative: Callable[[Path], str] = str,
                 parent: QWidget | None = None) -> None:
        """``folders``: ``(label, path, has media sub-folders)``. With ``destination`` (a drop on the
        tree) there is nothing to choose."""

        super().__init__(parent)
        self._plan, self._notes, self._relative = plan, notes, relative
        self._fixed = Path(destination) if destination else None
        self.plans: list[MovePlan] = []  # the ones that will run
        self.setWindowTitle(t("viewer.movefiles.title", count=count))
        self.resize(920, 680)
        layout = QVBoxLayout(self)
        self.search = QLineEdit(placeholderText=t("viewer.movefiles.search"), clearButtonEnabled=True)
        self.folders = QListWidget()
        self.subfolder = QComboBox()
        self.subfolder.addItem(t("viewer.movefiles.account_root"), "")
        for name in MEDIA_SUBFOLDERS:
            self.subfolder.addItem(name, name)
        for label, path, has_media in folders:
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, (str(path), has_media))
            self.folders.addItem(item)
        if self._fixed is None:
            layout.addWidget(self.search)
            layout.addWidget(self.folders, 1)
            layout.addWidget(self.subfolder)
        self.where = QLabel()
        self.where.setTextFormat(Qt.TextFormat.PlainText)
        self.where.setStyleSheet("font-weight: 600")
        layout.addWidget(self.where)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            [t("plan.col.from"), t("plan.col.to"), t("viewer.rename.col.notes")])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setMaximumHeight(130)
        layout.addWidget(self.notes)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.run = buttons.addButton("", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.search.textChanged.connect(self._filter)
        self.folders.currentItemChanged.connect(lambda *_: self.refresh())
        self.subfolder.currentIndexChanged.connect(lambda _: self.refresh())
        self.refresh()
        if self._fixed is None:
            self.search.setFocus()

    def _filter(self, text: str) -> None:
        words = text.casefold().split()
        for row in range(self.folders.count()):
            item = self.folders.item(row)
            item.setHidden(not all(word in item.text().casefold() for word in words))

    def destination(self) -> Path | None:
        if self._fixed is not None:
            return self._fixed
        item = self.folders.currentItem()
        if item is None:
            return None
        path, has_media = item.data(Qt.ItemDataRole.UserRole)
        self.subfolder.setEnabled(has_media)
        name = self.subfolder.currentData() if has_media else ""
        return Path(path) / name if name else Path(path)

    def refresh(self) -> None:
        folder = self.destination()
        plans = []
        if folder is not None:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                plans = self._plan(folder)
                lines = self._notes(plans)
            finally:
                QApplication.restoreOverrideCursor()
        else:
            lines = []
        self.plans = [p for p in plans if p.can_run]
        same = sum(p.problems == (NO_CHANGE,) for p in plans)
        self.where.setText(t("viewer.movefiles.choose") if folder is None else t(
            "viewer.movefiles.summary", folder=self._relative(folder), count=len(self.plans),
            blocked=len(plans) - len(self.plans) - same, same=same))
        shown = sorted(plans, key=lambda p: (p.can_run, not p.warnings))[:MAX_ROWS]
        self.table.setRowCount(len(shown))
        for row, plan in enumerate(shown):
            notes = ["✖ " + t(f"viewer.movefiles.block.{code}") for code in plan.problems]
            notes += [t(f"viewer.movefiles.warn.{code}") for code in plan.warnings]
            texts = (self._relative(plan.source), self._relative(plan.target) if plan.can_run else "",
                     " · ".join(notes))
            for column, text in enumerate(texts):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                self.table.setItem(row, column, item)
        if len(plans) > MAX_ROWS:
            lines = [t("viewer.rename.more", count=len(plans) - MAX_ROWS), *lines]
        self.notes.setPlainText("\n".join(lines))
        self.run.setText(t("viewer.movefiles.ok", count=len(self.plans)))
        self.run.setEnabled(bool(self.plans))


def ask_move(count: int, plan, notes, folders, destination: Path | None = None, relative=str,
             parent: QWidget | None = None) -> list[MovePlan]:
    """The confirmed plans, or none."""

    dialog = MoveDialog(count, plan, notes, folders, destination, relative, parent)
    return dialog.plans if dialog.exec() == QDialog.DialogCode.Accepted else []
