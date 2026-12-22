"""Preview of a conversion and its progress, away from the interface (feat-uc2-47)."""

from __future__ import annotations

import threading

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QHeaderView, QLabel, QProgressBar,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ig_orchestrator.media_viewer.convert import Cancelled, Converter, ConvertPlan
from ig_orchestrator.media_viewer.file_ops import RenameError
from ig_orchestrator.media_viewer.texts import t

MAX_ROWS = 400


class ConvertDialog(QDialog):
    def __init__(self, plans: list[ConvertPlan], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.plans = [p for p in plans if p.can_run]
        self.setWindowTitle(t("viewer.convert.title"))
        self.resize(860, 520)
        layout = QVBoxLayout(self)
        summary = QLabel(t("viewer.convert.summary", count=len(self.plans), blocked=len(plans) - len(self.plans)))
        summary.setStyleSheet("font-weight: 600")
        layout.addWidget(summary)
        shown = sorted(plans, key=lambda p: (p.can_run, not p.warnings))[:MAX_ROWS]
        self.table = QTableWidget(len(shown), 3)
        self.table.setHorizontalHeaderLabels([t(f"viewer.rename.col.{c}") for c in ("old", "new", "notes")])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for row, plan in enumerate(shown):
            notes = ["✖ " + t(f"viewer.convert.block.{code}") for code in plan.problems]
            notes += [t(f"viewer.convert.warn.{code}") for code in plan.warnings]
            for column, text in enumerate((plan.source.name, plan.target.name if plan.can_run else "",
                                           " · ".join(notes))):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                self.table.setItem(row, column, item)
        layout.addWidget(self.table, 1)
        note = QLabel(t("viewer.convert.note"))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.reencode = QCheckBox(t("viewer.convert.reencode"))
        self.reencode.setChecked(True)
        self.reencode.setVisible(any(p.kind == "video" for p in self.plans))
        layout.addWidget(self.reencode)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.run = buttons.addButton(t("viewer.convert.ok", count=len(self.plans)),
                                     QDialogButtonBox.ButtonRole.AcceptRole)
        self.run.setEnabled(bool(self.plans))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)


def ask_convert(plans: list[ConvertPlan], parent: QWidget | None = None) -> tuple[list[ConvertPlan], bool]:
    """``(confirmed plans, may encode again)``; no plans when cancelled."""

    dialog = ConvertDialog(plans, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return [], False
    return dialog.plans, dialog.reencode.isChecked()


class _Worker(QThread):
    starting = Signal(int)
    produced = Signal(int, object)  # Product, or the RenameError

    def __init__(self, converter: Converter, plans: list[ConvertPlan], operation: str, reencode: bool) -> None:
        super().__init__()
        self.converter, self.plans = converter, plans
        self.operation, self.reencode = operation, reencode
        self.cancel = threading.Event()

    def run(self) -> None:
        for number, plan in enumerate(self.plans):
            if self.cancel.is_set():
                return
            self.starting.emit(number)
            try:
                result = self.converter.produce(plan, self.operation, number + 1, self.reencode,
                                                self.cancel.is_set)
            except Cancelled:
                return
            except RenameError as exc:
                result = exc
            self.produced.emit(number, result)


class ProgressDialog(QDialog):
    """Converts in a thread; every new file is put in place by ``commit`` in this one."""

    def __init__(self, converter: Converter, plans: list[ConvertPlan], operation: str, reencode: bool,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.converter, self.plans, self.operation = converter, plans, operation
        self.done_items: list = []
        self.failed: list[tuple[str, str]] = []
        self.encoded = 0
        self.cancelled = False
        self.setWindowTitle(t("viewer.convert.title"))
        self.resize(520, 130)
        layout = QVBoxLayout(self)
        self.label = QLabel()
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.label)
        self.bar = QProgressBar()
        self.bar.setRange(0, len(plans))
        layout.addWidget(self.bar)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.worker = _Worker(converter, plans, operation, reencode)
        self.worker.starting.connect(self._on_starting)
        self.worker.produced.connect(self._on_produced)
        self.worker.finished.connect(self.accept)

    def exec(self) -> int:
        self.worker.start()
        return super().exec()

    def _on_starting(self, number: int) -> None:
        self.label.setText(t("viewer.convert.working", number=number + 1, total=len(self.plans),
                             name=self.plans[number].source.name))

    def _on_produced(self, number: int, result) -> None:
        plan = self.plans[number]
        if isinstance(result, RenameError):
            self.failed.append((plan.source.name, result.code))
        else:
            try:
                self.done_items.append(self.converter.commit(plan, self.operation, result))
                self.encoded += result.encoded
            except RenameError as exc:
                self.failed.append((plan.source.name, exc.code))
        self.bar.setValue(number + 1)

    def reject(self) -> None:
        """Cancel: stop after what is being written, which is thrown away."""

        self.cancelled = True
        self.worker.cancel.set()
        self.label.setText(t("viewer.convert.cancelling"))
        if self.worker.isFinished():
            super().reject()


def run_conversion(converter: Converter, plans: list[ConvertPlan], operation: str, reencode: bool,
                   parent: QWidget | None = None) -> ProgressDialog:
    dialog = ProgressDialog(converter, plans, operation, reencode, parent)
    dialog.exec()
    dialog.worker.wait()
    return dialog
