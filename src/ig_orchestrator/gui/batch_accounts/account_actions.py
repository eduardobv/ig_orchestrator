"""Mixin: right-click Run / Stop / Rename on the accounts of a saved batch (feat-run-40).

Only the MAIN instance ("Master") may run or rename, and only from the context
menu of the accounts table (never from the batches modal).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import date
from tkinter import messagebox

from ig_orchestrator.db.instances_repository import InstanceRepository
from ig_orchestrator.gui.batch_resume_service import (
    AccountRuntimeProgress,
    is_batch_ready_for_rename,
    load_batch_draft,
    mark_accounts_renamed,
)
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import _new_account_rename_parameters
from ig_orchestrator.gui.theme import STATUS_TONE_ERROR, STATUS_TONE_IDLE, STATUS_TONE_SUCCESS, STATUS_TONE_WARNING
from ig_orchestrator.orchestration.processing_policy import PROCESSABLE_ACCOUNT_STATUSES
from ig_orchestrator.renaming.settings import INTEGRATED, read_engine

_RENAMED_OK = {"RENAMED", "NEW", "RENEW", "PENDING_MOVE"}
_PROCESSABLE = {status.value for status in PROCESSABLE_ACCOUNT_STATUSES}


@dataclass(frozen=True, slots=True)
class AccountActionStates:
    run: bool
    stop: bool
    rename: bool
    bot_complete: bool = False  # «Completar por bot…» (any instance, feat-gui-37)


@dataclass(slots=True)
class RenameScope:
    """Accounts renamed on their own: marked in SQLite when the rename finishes."""

    batch_id: int
    account_ids: dict[str, int]  # casefolded username -> accounts.id


def runnable_accounts(runtimes: list[AccountRuntimeProgress]) -> list[AccountRuntimeProgress]:
    """Accounts the right-click Run would process: unfinished and not renamed."""

    return [r for r in runtimes if r.status in _PROCESSABLE and not r.renamed]


def rename_eligible(runtime: AccountRuntimeProgress) -> bool:
    return runtime.status == "COMPLETED" and not runtime.renamed


class AccountActionsMixin:
    account_run_ids: frozenset[int] | None = None
    _rename_scope: RenameScope | None = None

    # ------------------------------------------------------------- state
    def _is_main_instance(self) -> bool:
        try:
            local = InstanceRepository(self.connection).get_local()
        except Exception:  # noqa: BLE001 - no instances table / not configured
            return False
        return local is not None and local.role == "MAIN"

    def _selected_runtimes(self) -> list[tuple[str, AccountRuntimeProgress]]:
        pairs: list[tuple[str, AccountRuntimeProgress]] = []
        for index in self._selected_batch_indices():
            if not 0 <= index < len(self.accounts):
                continue
            username = self.accounts[index].username
            runtime = self.runtime_progress.get(username.casefold())
            if runtime is not None:
                pairs.append((username, runtime))
        return pairs

    def _account_action_states(self) -> AccountActionStates:
        running = self.process_runner.is_running()
        account_run = running and self.account_run_ids is not None and self.active_process_kind == "batch"
        usable = (
            not self.history_readonly
            and self.active_batch_id is not None
            and self._is_main_instance()
        )
        # feat-gui-37: «Completar por bot» and «Parar ejecución cuenta» work on any instance.
        usable_any = not self.history_readonly and self.active_batch_id is not None
        http_running = self._complete_http_running()
        runtimes = [runtime for _name, runtime in self._selected_runtimes()]
        return AccountActionStates(
            run=usable and not running and bool(runnable_accounts(runtimes)),
            stop=usable_any and (bool(account_run) or http_running),
            rename=usable and not running and any(rename_eligible(r) for r in runtimes),
            bot_complete=(
                usable_any
                and not running
                and not http_running
                and len(runtimes) == 1
                and runtimes[0].failed_items > 0
                and runtimes[0].status != "QUARANTINED"
            ),
        )

    def _complete_http_running(self) -> bool:
        thread = getattr(self, "_complete_http_thread", None)
        return isinstance(thread, threading.Thread) and thread.is_alive()

    # --------------------------------------------------------------- run
    def _run_selected_accounts(self) -> None:
        if not self._account_action_states().run or self.active_batch_id is None:
            return
        pairs = self._selected_runtimes()
        runnable = runnable_accounts([runtime for _name, runtime in pairs])
        if not runnable:
            messagebox.showinfo(t("acct.run.title"), t("acct.run.none"), parent=self.root)
            return
        names = ", ".join(f"@{r.username}" for r in runnable)
        if not messagebox.askyesno(
            t("acct.run.title"),
            t("acct.run.confirm", count=len(runnable), names=names, skipped=len(pairs) - len(runnable)),
            parent=self.root,
        ):
            return
        self.paused_batch_id = None
        self._set_pause_button_mode(False)
        self._set_status_tone(STATUS_TONE_IDLE)
        self._start_batch(self.active_batch_id, account_ids=frozenset(r.account_id for r in runnable))

    def _stop_selected_accounts_run(self) -> None:
        """«Parar ejecución cuenta»: stops the account bot run or the manual HTTP completion."""

        if not self._account_action_states().stop:
            return
        if self._complete_http_running():
            event = getattr(self, "_complete_http_cancel", None)
            if event is not None:
                event.set()
            self._write_console(t("acct.stop.http_requested"))
            return
        self._cancel_process()
        self._write_console(t("acct.stop.requested"))

    # ------------------------------------------------------------ rename
    def _rename_selected_accounts(self) -> None:
        if not self._account_action_states().rename or self.active_batch_id is None:
            return
        pairs = self._selected_runtimes()
        not_eligible = [f"@{name}" for name, runtime in pairs if not rename_eligible(runtime)]
        if not_eligible:
            messagebox.showwarning(
                t("acct.rename.title"),
                t("acct.rename.not_completed", names=", ".join(not_eligible)),
                parent=self.root,
            )
            return
        if read_engine(self.connection) != INTEGRATED:
            messagebox.showerror(t("acct.rename.title"), t("acct.rename.engine"), parent=self.root)
            return
        if self._offer_pull_before_rename():
            return
        batch_id = self.active_batch_id
        try:
            persisted = load_batch_draft(self.connection, batch_id)
        except ValueError as exc:
            messagebox.showerror(t("acct.rename.title"), str(exc), parent=self.root)
            return
        start_now_date = persisted.default_start_now_date.strip()
        try:
            valid_date = date.fromisoformat(start_now_date).isoformat() == start_now_date
        except ValueError:
            valid_date = False
        if not valid_date:
            messagebox.showerror(t("acct.rename.title"), t("acct.rename.bad_date"), parent=self.root)
            self._set_status_tone(STATUS_TONE_ERROR)
            return
        wanted = {name.casefold() for name, _runtime in pairs}
        drafts = [a for a in persisted.accounts if a.username.casefold() in wanted]
        scope = RenameScope(batch_id, {r.username.casefold(): r.account_id for _name, r in pairs})
        self._write_console(
            t("acct.rename.console", count=len(pairs), names=", ".join(f"@{n}" for n, _r in pairs))
        )

        def proceed(plan) -> None:
            self._start_integrated_rename(
                start_now_date,
                _new_account_rename_parameters(drafts),
                only_usernames=tuple(name for name, _runtime in pairs),
                scope=scope,
                quarantine_plan=plan,
            )

        # feat-uc2-33: accounts continued from quarantine get their earlier files back first.
        self._prepare_quarantine_rename(batch_id, proceed, only=wanted)

    def _finish_scoped_rename(self, scope: RenameScope, result) -> None:
        """Mark the accounts renamed on their own and refresh; never closes the batch."""

        ok_ids = [
            scope.account_ids[r.username.casefold()]
            for r in result.accounts
            if r.status in _RENAMED_OK and r.username.casefold() in scope.account_ids
        ]
        mark_accounts_renamed(self.connection, batch_id=scope.batch_id, account_ids=ok_ids)
        problems = len(scope.account_ids) - len(ok_ids)
        self.active_process_kind = None
        self._set_process_running(False)
        self._refresh_runtime_progress()
        if self.active_batch_id == scope.batch_id:
            self.batch_ready_for_rename = is_batch_ready_for_rename(self.connection, scope.batch_id)
            self.rename_button.configure(state="normal" if self.batch_ready_for_rename else "disabled")
        message = t("acct.rename.done", ok=len(ok_ids), problems=problems)
        self._set_status(message)
        self._write_console(message + "\n")
        self._set_status_tone(STATUS_TONE_WARNING if problems else STATUS_TONE_SUCCESS)
