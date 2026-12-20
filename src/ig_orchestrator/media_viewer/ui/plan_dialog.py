"""Preview of a disk operation of the library: what moves, what is left out, what changes of state."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHeaderView, QLabel, QPlainTextEdit, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ig_orchestrator.media_viewer.library_move import Preview
from ig_orchestrator.media_viewer.texts import t

STATUS_TEXT = {"DELETE": "plan.status_deleted", "INACTIVATE": "plan.status_inactive",
               "ACTIVATE": "plan.status_active"}
MAX_ROWS = 400  # the dialog is a summary; the journal keeps every step


class PlanDialog(QDialog):
    def __init__(self, preview: Preview, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        plan = preview.plan
        self.setWindowTitle(t("viewer.move.title"))
        self.resize(820, 520)
        layout = QVBoxLayout(self)
        title = QLabel(plan.title)
        title.setWordWrap(True)
        title.setStyleSheet("font-weight: 600")
        layout.addWidget(title)

        table = QTableWidget(min(len(plan.steps), MAX_ROWS), 3)
        table.setHorizontalHeaderLabels([t("plan.col.action"), t("plan.col.from"), t("plan.col.to")])
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for row, step in enumerate(plan.steps[:MAX_ROWS]):
            for column, text in enumerate((step.op_type.value, step.src_rel or "", step.dst_rel or "")):
                table.setItem(row, column, QTableWidgetItem(text))
        self.table = table
        layout.addWidget(table, 1)
        if len(plan.steps) > MAX_ROWS:
            layout.addWidget(QLabel(t("viewer.move.more", count=len(plan.steps) - MAX_ROWS)))

        lines = [t("plan.affected", accounts=plan.affected_accounts, folders=plan.affected_folders)]
        if preview.status:
            lines.append("")
            lines.append(t("viewer.move.status", count=len(preview.status)))
            lines += [f"  {name}: {t(STATUS_TEXT[kind])}" for name, kind in preview.status[:MAX_ROWS]]
        if plan.conflicts:
            lines.append("")
            lines += [("✖ " if c.blocking else "• ") + c.message for c in plan.conflicts[:MAX_ROWS]]
        notes = QPlainTextEdit("\n".join(lines))
        notes.setReadOnly(True)
        notes.setMaximumHeight(170)
        self.notes = notes
        layout.addWidget(notes)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.run = buttons.addButton(t("plan.execute"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.run.setEnabled(plan.can_execute)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)


def confirm(preview: Preview, parent: QWidget | None = None) -> bool:
    """Show the preview; ``True`` only when the plan can run and the user accepts it."""

    return PlanDialog(preview, parent).exec() == QDialog.DialogCode.Accepted
