"""New name of a file, with a live preview of what would happen (feat-uc2-45)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit, QVBoxLayout, QWidget

from ig_orchestrator.media_viewer.file_ops import NO_CHANGE, RenamePlan
from ig_orchestrator.media_viewer.texts import t


class RenameDialog(QDialog):
    def __init__(self, name: str, initial: str, plan: Callable[[str], RenamePlan],
                 select_extension: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._plan = plan
        self.plan: RenamePlan | None = None
        self.setWindowTitle(t("viewer.rename.title"))
        self.resize(640, 240)
        layout = QVBoxLayout(self)
        current = QLabel(t("viewer.rename.current", name=name))
        current.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(current)
        self.edit = QLineEdit(initial)
        layout.addWidget(self.edit)
        self.preview = QLabel()
        self.preview.setTextFormat(Qt.TextFormat.PlainText)
        self.preview.setWordWrap(True)
        layout.addWidget(self.preview, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.run = buttons.addButton(t("viewer.rename.ok"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.edit.textChanged.connect(self.refresh)
        self.refresh()
        dot = initial.rfind(".")
        if dot > 0:
            start, length = (dot + 1, len(initial) - dot - 1) if select_extension else (0, dot)
            self.edit.setSelection(start, length)
        self.edit.setFocus()

    def refresh(self, _text: str = "") -> None:
        self.plan = plan = self._plan(self.edit.text())
        lines = []
        if plan.can_run:
            lines.append(f"{plan.source.name}  →  {plan.target.name}")
        lines += ["✖ " + t(f"viewer.rename.block.{code}") for code in plan.problems if code != NO_CHANGE]
        lines += ["• " + t(f"viewer.rename.warn.{code}", content=plan.content.upper(), name=plan.target.name)
                  for code in plan.warnings]
        self.preview.setText("\n".join(lines))
        self.run.setEnabled(plan.can_run)


def ask_rename(name: str, initial: str, plan: Callable[[str], RenamePlan], select_extension: bool = False,
               parent: QWidget | None = None) -> RenamePlan | None:
    """The confirmed plan, or ``None``."""

    dialog = RenameDialog(name, initial, plan, select_extension, parent)
    return dialog.plan if dialog.exec() == QDialog.DialogCode.Accepted else None
