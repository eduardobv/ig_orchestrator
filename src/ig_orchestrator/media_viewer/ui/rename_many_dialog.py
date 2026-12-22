"""Rename several files by a pattern, with a preview of every name (feat-uc2-46)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFormLayout, QHeaderView, QLabel, QLineEdit,
                               QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ig_orchestrator.media_viewer.file_ops import CONTENT, NO_CHANGE, SUFFIXED, RenamePlan
from ig_orchestrator.media_viewer.texts import t

MAX_ROWS = 400
DELAY_MS = 400  # each preview looks at every file on disk
OWN_TEXT = (SUFFIXED, CONTENT)  # warnings worded differently for many files


def _note(plan: RenamePlan) -> str:
    lines = ["✖ " + t(f"viewer.rename.block.{code}") for code in plan.problems if code != NO_CHANGE]
    lines += [t(f"viewer.rename.warn.{code}", content=plan.content.upper(), name=plan.target.name)
              for code in plan.warnings]
    return " · ".join(lines)


class RenameManyDialog(QDialog):
    def __init__(self, count: int, plan: Callable[[str, str, int], list[RenamePlan]], extension: str = "",
                 focus_extension: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._plan = plan
        self.plans: list[RenamePlan] = []  # the ones that will run
        self.setWindowTitle(t("viewer.rename.many_title", count=count))
        self.resize(920, 620)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.pattern = QLineEdit(t("viewer.rename.pattern_default"))
        form.addRow(t("viewer.rename.pattern"), self.pattern)
        form.addRow("", QLabel(t("viewer.rename.tokens")))
        self.extension = QLineEdit(extension, placeholderText=t("viewer.rename.extension_keep"))
        form.addRow(t("viewer.rename.extension"), self.extension)
        self.start = QSpinBox(minimum=0, maximum=999999, value=1)
        form.addRow(t("viewer.rename.start"), self.start)
        layout.addLayout(form)
        self.summary = QLabel()
        self.summary.setStyleSheet("font-weight: 600")
        layout.addWidget(self.summary)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            [t(f"viewer.rename.col.{c}") for c in ("old", "new", "notes")])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)
        self.notes = QLabel()
        self.notes.setTextFormat(Qt.TextFormat.PlainText)
        self.notes.setWordWrap(True)
        layout.addWidget(self.notes)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.run = buttons.addButton("", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.timer = QTimer(self, singleShot=True, interval=DELAY_MS)
        self.timer.timeout.connect(self.refresh)
        for signal in (self.pattern.textChanged, self.extension.textChanged, self.start.valueChanged):
            signal.connect(self._changed)
        self.refresh()
        (self.extension if focus_extension else self.pattern).setFocus()

    def _changed(self, *_) -> None:
        self.run.setEnabled(False)  # what is on screen is not what would run
        self.summary.setText(t("viewer.rename.previewing"))
        self.timer.start()

    def refresh(self) -> None:
        self.timer.stop()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)  # thousands take seconds
        try:
            plans = self._plan(self.pattern.text(), self.extension.text(), self.start.value())
        finally:
            QApplication.restoreOverrideCursor()
        self.plans = [p for p in plans if p.can_run]
        same = sum(p.problems == (NO_CHANGE,) for p in plans)
        self.summary.setText(t("viewer.rename.summary", count=len(self.plans),
                               blocked=len(plans) - len(self.plans) - same, same=same))
        # left out first, then warned: they are seen even when the list is cut
        shown = sorted(plans, key=lambda p: (p.problems == (NO_CHANGE,), p.can_run, not p.warnings))[:MAX_ROWS]
        self.table.setRowCount(len(shown))
        for row, plan in enumerate(shown):
            new = plan.target.name if plan.can_run else ""
            for column, text in enumerate((plan.source.name, new, _note(plan))):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                self.table.setItem(row, column, item)
        counts: dict[str, int] = {}
        for plan in self.plans:
            for code in plan.warnings:
                counts[code] = counts.get(code, 0) + 1
        lines = ["• " + t("viewer.rename.count", count=number, text=t(
            f"viewer.rename.warn_many.{code}" if code in OWN_TEXT else f"viewer.rename.warn.{code}",
            content="", name="")) for code, number in counts.items()]
        if len(plans) > MAX_ROWS:
            lines.append(t("viewer.rename.more", count=len(plans) - MAX_ROWS))
        self.notes.setText("\n".join(lines))
        self.run.setText(t("viewer.rename.ok_many", count=len(self.plans)))
        self.run.setEnabled(bool(self.plans))


def ask_rename_many(count: int, plan: Callable[[str, str, int], list[RenamePlan]], extension: str = "",
                    focus_extension: bool = False, parent: QWidget | None = None) -> list[RenamePlan]:
    """The confirmed plans, or none."""

    dialog = RenameManyDialog(count, plan, extension, focus_extension, parent)
    return dialog.plans if dialog.exec() == QDialog.DialogCode.Accepted else []
