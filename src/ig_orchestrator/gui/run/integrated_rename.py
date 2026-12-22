"""Mixin: run the integrated renamer from the main window (preview -> run in background -> result)."""

from __future__ import annotations

import queue
import threading
from pathlib import Path
from tkinter import messagebox

from ig_orchestrator.filesystem.run_lock import execution_mark, library_lock_folder, lock_folder_for
from ig_orchestrator.db import connect
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.quarantine.mixin import QuarantineRenameScope
from ig_orchestrator.gui.run.selective_rename_dialog import show_selective_rename_dialog
from ig_orchestrator.gui.run.pending_folders_dialog import resolve_pending
from ig_orchestrator.gui.run.rename_preview_dialog import confirm_blocked, show_rename_dialog
from ig_orchestrator.renaming import NewAccountSpec, RenameJob, RenamePreview, RenameResult, RenameService
from ig_orchestrator.renaming.settings import preview_required


def describe_result(result: RenameResult) -> str:
    lines = [t("rename.result.summary", summary=result.summary())]
    for account in result.accounts:
        flags = []
        if account.moved:
            flags.append(t("rename.result.moved"))
        if account.deleted_duplicates:
            flags.append(t("rename.result.deleted", count=account.deleted_duplicates))
        detail = f" - {account.detail}" if account.detail else ""
        lines.append(
            f"  @{account.username}: {account.status} · {account.renamed} renombrados · {account.duplicated} duplicados"
            + (f" · {', '.join(flags)}" if flags else "")
            + detail
        )
        lines.extend(f"      ! {w}" for w in account.warnings[:3])
    return "\n".join(lines)


class IntegratedRenameMixin:
    _rename_cancel: threading.Event | None = None

    def _open_selective_rename(self) -> None:
        """feat-run-42: rename chosen folders of the Telegram folder, each as new or already registered."""

        if self.active_process_kind is not None:
            messagebox.showwarning(t("rename.sel.title"), t("rename.sel.busy"), parent=self.root)
            return

        def proceed(start_now: str, specs: tuple, chosen: tuple[str, ...]) -> None:
            self._start_integrated_rename(
                start_now, specs, only_usernames=chosen, scope="selective", force_new=True
            )

        show_selective_rename_dialog(
            self.root, self.connection, working_folder=str(self.settings.working_folder), on_continue=proceed
        )

    def _finish_selective_rename(self, result: RenameResult) -> None:
        self.active_process_kind = None
        self._set_process_running(False)
        message = t("rename.sel.done", ok=sum(1 for a in result.accounts if a.status not in ("SKIPPED", "ERROR", "MOVE_CONFLICT")),
                    problems=len(result.problems))
        self._set_status(message)
        self._write_console(message + "\n")

    def _confirm_rename_without_library(self) -> bool:
        """False when the user cancels: the library (G:) is offline, so folders are renamed in place only."""

        if self._fsops_online():
            return True
        return messagebox.askokcancel(
            t("rename.dialog.title"), t("rename.offline_confirm"), icon="warning", parent=self.root
        )

    def _start_integrated_rename(
        self,
        start_now_date: str,
        new_accounts: tuple,
        *,
        only_usernames: tuple[str, ...] | None = None,
        skip_usernames: tuple[str, ...] = (),
        scope=None,
        force_new: bool = False,
        source_folder: str | None = None,
        quarantine_plan=None,
    ) -> None:
        def execute(preview: RenamePreview) -> None:
            self._rename_scope = scope  # set only when the user confirms the preview
            self._rename_quarantine_plan = quarantine_plan
            self._run_integrated_rename(preview)

        if not self._confirm_rename_without_library():
            self._set_status(t("rename.offline_cancelled"))
            return
        working = source_folder or str(self.settings.working_folder)
        if preview_required(self.connection):
            show_rename_dialog(
                self.root,
                self.connection,
                working_folder=working,
                start_now_date=start_now_date,
                new_accounts=new_accounts,
                on_execute=execute,
                only_usernames=only_usernames,
                skip_usernames=skip_usernames,
                force_new=force_new,
                lock_source=source_folder is not None,
            )
            return
        specs = tuple(NewAccountSpec(a.username, a.owner_id, a.start_init_date, a.destination_path, a.renew) for a in new_accounts)
        job = RenameJob(working, start_now_date, specs, only_usernames=only_usernames, skip_usernames=skip_usernames,
                        force_new=force_new)
        try:
            preview = RenameService(self.connection).preview(job)
        except ValueError as exc:
            messagebox.showerror(t("rename.dialog.title"), str(exc), parent=self.root)
            return
        service = RenameService(self.connection)
        while preview.pending:  # cases 1 and 3: the user picks a start date per folder (or leaves the account out)
            if not resolve_pending(self.root, preview):
                self._set_status(t("rename.blocked.cancelled"))
                return
            try:
                preview = service.preview(preview.job, seed=preview.seed, now=preview.now)
            except ValueError as exc:
                messagebox.showerror(t("rename.dialog.title"), str(exc), parent=self.root)
                return
        if not confirm_blocked(self.root, preview):
            self._set_status(t("rename.blocked.cancelled"))
            return
        execute(preview)

    def _run_integrated_rename(self, preview: RenamePreview) -> None:
        gui_db = Path(self.settings.sqlite_gui_db_path)
        results: queue.Queue = queue.Queue()
        self._rename_cancel = threading.Event()
        self.active_process_kind = "rename"
        self._set_process_running(True)
        self._set_status(t("rename.running"))
        self._write_console(
            t("rename.start_console", source=preview.job.source_folder, date=preview.job.start_now_date, seed=preview.seed) + "\n"
        )

        def progress(index: int, total: int, username: str) -> None:
            results.put(("progress", f"[{index}/{total}] @{username}"))

        marks = lock_folder_for(self.settings.telegram_desktop_download_folder)
        library_marks = library_lock_folder(self.settings.telegram_desktop_download_folder)

        def work() -> None:
            try:
                connection = connect(gui_db)
                try:
                    with execution_mark(marks, "-rename"), execution_mark(library_marks, "-rename"):
                        results.put(("done", RenameService(connection).run(preview, progress=progress, cancel_event=self._rename_cancel)))
                finally:
                    connection.close()
            except Exception as exc:  # noqa: BLE001 - shown to the user
                results.put(("error", f"{type(exc).__name__}: {exc}"))

        def poll() -> None:
            try:
                while True:
                    kind, payload = results.get_nowait()
                    if kind == "progress":
                        self._write_console(payload + "\n")
                        self._set_status(t("rename.running") + " " + payload)
                        continue
                    if kind == "error":
                        self._write_console(payload + "\n")
                        messagebox.showerror(t("rename.dialog.title"), payload, parent=self.root)
                        scope, self._rename_scope = getattr(self, "_rename_scope", None), None
                        self._rename_quarantine_plan = None
                        if isinstance(scope, QuarantineRenameScope):
                            self.active_process_kind = None
                            self._set_process_running(False)
                        else:
                            self._handle_rename_complete(1)
                    else:
                        self._finish_integrated_rename(payload)
                    return
            except queue.Empty:
                pass
            self.root.after(200, poll)

        threading.Thread(target=work, name="integrated-rename", daemon=True).start()
        self.root.after(200, poll)

    def _finish_integrated_rename(self, result: RenameResult) -> None:
        text = describe_result(result)
        self._write_console(text + "\n")
        self._refresh_staging_hint()
        getattr(self, "_auto_discards", lambda: None)()  # feat-uc4-12: the workers get the new state
        plan, self._rename_quarantine_plan = getattr(self, "_rename_quarantine_plan", None), None
        if plan is not None:  # feat-uc2-33: continued accounts leave quarantine once renamed
            self._release_after_rename(plan, result)
        self._reload_catalog()
        self._rename_cancel = None
        scope, self._rename_scope = getattr(self, "_rename_scope", None), None
        if isinstance(scope, QuarantineRenameScope):
            self._finish_quarantine_rename(scope, result)
        elif scope == "selective":
            self._finish_selective_rename(result)
        elif scope is not None:
            self._finish_scoped_rename(scope, result)  # never closes the whole batch
        else:
            self._handle_rename_complete(0 if result.ok else 1)
        if result.cancelled:
            messagebox.showinfo(t("rename.dialog.title"), t("rename.result.cancelled"), parent=self.root)
        elif result.problems:
            messagebox.showwarning(t("rename.dialog.title"), text, parent=self.root)
