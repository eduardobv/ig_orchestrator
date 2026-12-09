"""Mixin: the special ``07.QUARANTINE`` folder of the catalog and everything done from it.

Disk and network run in a worker thread with its own SQLite connection; Tk only shows results.
"""

from __future__ import annotations

import queue
import sqlite3
import threading
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from tkinter import messagebox, simpledialog

from ig_orchestrator.db import connect
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.gui.batch_resume_service import is_batch_ready_for_rename
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.library.plan_dialog import confirm_plan
from ig_orchestrator.gui.quarantine.dialogs import InfoWindow, ask_account, ask_continuation
from ig_orchestrator.gui.quarantine.text import entry_label, entry_report, tree_parent_folders
from ig_orchestrator.gui.shared.helpers import _instagram_profile_url, _open_chrome_tab, _open_path_in_explorer
from ig_orchestrator.library.account_rename import AccountRenameService
from ig_orchestrator.library.compat_lite import lite_path_from_settings
from ig_orchestrator.library.fsops import FsOpsError
from ig_orchestrator.library.paths import to_abs
from ig_orchestrator.library.rules import quarantine_folder_rel
from ig_orchestrator.orchestration.run_settings import load_run_settings
from ig_orchestrator.quarantine.actions import (
    BatchRenamePlan,
    after_selective_rename,
    batch_rename_plan,
    continuation_targets,
    continue_download,
    move_before_rename,
    public_id_mismatch,
    release_after_batch_rename,
    resolve_batch_after_quarantine,
    selective_rename_job,
)
from ig_orchestrator.quarantine.disk import QuarantineDisk
from ig_orchestrator.quarantine.service import (
    IN_QUARANTINE,
    TRIGGER_MANUAL,
    QuarantineEntry,
    QuarantineError,
    QuarantineService,
)
from ig_orchestrator.quarantine.verify import Verdict, Verification, verify_account

FOLDER_IID = "quarfolder"
ENTRY_PREFIX = "quar:"
_ERRORS = (QuarantineError, FsOpsError, OSError, ValueError, sqlite3.Error)


@dataclass(slots=True)
class QuarantineRenameScope:
    """Selective rename over the quarantine folder: never touches the active batch."""

    entry_id: int


class QuarantineMixin:
    _quarantine_busy = False
    _quarantine_info: InfoWindow | None = None
    _quarantine_stop: threading.Event | None = None

    # ------------------------------------------------------------- basics
    def _quarantine_available(self) -> bool:
        return is_gui_schema(self.connection)

    def _quarantine_service(self) -> QuarantineService:
        return QuarantineService(self.connection)

    def _quarantine_entries(self) -> list[QuarantineEntry]:
        return self._quarantine_service().list_active() if self._quarantine_available() else []

    def _quarantine_entry(self, entry_id: int) -> QuarantineEntry | None:
        try:
            entry = self._quarantine_service().get(entry_id)
        except QuarantineError:
            return None
        if entry.active:
            return entry
        messagebox.showinfo(t("quar.title"), t("quar.gone", user=entry.username), parent=self.root)
        self._after_quarantine_change()
        return None

    def _quarantine_idle(self) -> bool:
        """False (with a message) while a run or another quarantine task is working."""

        if self.process_runner.is_running() or self.active_process_kind is not None or self._complete_http_running():
            messagebox.showwarning(t("quar.title"), t("quar.stop_first"), parent=self.root)
            return False
        if self._quarantine_busy:
            messagebox.showinfo(t("quar.title"), t("quar.busy"), parent=self.root)
            return False
        return True

    def _quarantine_task(
        self, status: str, work: Callable[[sqlite3.Connection, Callable[[str], None]], object],
        done: Callable[[object], None],
    ) -> None:
        """Run ``work(connection, progress)`` off the Tk thread, then ``done(result)`` on it."""

        db_path = Path(self.settings.sqlite_gui_db_path)
        results: queue.Queue = queue.Queue()
        self._quarantine_busy = True
        self._set_status(status)

        def run() -> None:
            try:
                connection = connect(db_path)
                try:
                    results.put(("done", work(connection, lambda text: results.put(("progress", text)))))
                    connection.commit()
                finally:
                    connection.close()
            except Exception as exc:  # noqa: BLE001 - shown to the user
                results.put(("error", str(exc) or type(exc).__name__))

        def poll() -> None:
            try:
                while True:
                    kind, payload = results.get_nowait()
                    if kind == "progress":
                        self._write_console(f"{payload}\n")
                        self._set_status(payload)
                        continue
                    self._quarantine_busy = False
                    if kind == "error":
                        self._set_status(t("quar.failed"))
                        self._write_console(f"[Cuarentena] {payload}\n")
                        messagebox.showerror(t("quar.title"), payload, parent=self.root)
                        self._after_quarantine_change()
                    else:
                        self._set_status(t("quar.done"))
                        done(payload)
                    return
            except queue.Empty:
                pass
            self.root.after(200, poll)

        threading.Thread(target=run, name="quarantine", daemon=True).start()
        self.root.after(200, poll)

    def _verifier(self) -> Callable[[str], Verification]:
        """A blocking check built with the current settings (call it from a worker)."""

        settings = load_run_settings(self.connection, self.settings)
        control = settings.quarantine_control_username
        timeout = float(settings.accountcheck_timeout_seconds)
        return lambda username: verify_account(username, control=control, timeout=timeout)

    def _after_quarantine_change(self) -> None:
        self._reload_catalog()
        if self.active_batch_id is not None:
            self._refresh_runtime_progress()
            self.batch_ready_for_rename = is_batch_ready_for_rename(self.connection, self.active_batch_id)
            if not self.process_runner.is_running():
                self.rename_button.configure(state="normal" if self.batch_ready_for_rename else "disabled")
        window = self._quarantine_info
        if window is not None and window.alive():
            self._show_quarantine_info(window.entry_id)

    @staticmethod
    def _verdict_text(verification: Verification) -> str:
        return t(f"quar.verdict.{verification.verdict.value}", detail=verification.detail)

    # ------------------------------------------------------------- tree
    def _quarantine_hidden_usernames(self, entries: list[QuarantineEntry]) -> set[str]:
        """New accounts live only in the quarantine folder."""

        return {entry.username.casefold() for entry in entries if entry.is_new_account}

    def _insert_quarantine_nodes(
        self, tree, entries: list[QuarantineEntry], *, query: str, was_open: bool
    ) -> None:
        match = query.strip().lstrip("@").casefold()
        shown = [e for e in entries if not match or match in e.username.casefold()]
        if not shown:
            return
        service = self._quarantine_service()
        tree.tag_configure("quar_folder", foreground="#8a4b08")
        tree.tag_configure("quar_entry", foreground="#8a4b08")
        tree.tag_configure("quar_available", foreground="#1a7f37")
        folder_rel = quarantine_folder_rel(self.connection)
        parent = self._quarantine_tree_parent(tree, folder_rel, open_all=bool(match))
        name = folder_rel.rsplit("\\", 1)[-1]
        siblings = tree.get_children(parent)
        position = next(  # in its place among the sibling folders (06…, 07.QUARANTINE, 08…)
            (
                index for index, iid in enumerate(siblings)
                if not str(iid).startswith("folder:") or str(tree.item(iid, "text")).casefold() > name.casefold()
            ),
            len(siblings),
        )
        tree.insert(parent, position, iid=FOLDER_IID, tags=("quar_folder",), text=f"{name} ({len(entries)})")
        for entry in shown:
            tree.insert(
                FOLDER_IID, tk.END, iid=f"{ENTRY_PREFIX}{entry.id}", text=entry_label(service, entry),
                tags=("quar_available" if entry.available_again_at else "quar_entry",),
            )
        if was_open or match:
            tree.item(FOLDER_IID, open=True)

    def _quarantine_tree_parent(self, tree, folder_rel: str, *, open_all: bool) -> str:
        """Node that holds the quarantine folder: inside the library root, as on disk."""

        parent = ""
        for path, name in tree_parent_folders(QuarantineDisk(self.connection).fs.root, folder_rel):
            wanted = f"folder:{path}"
            found = next(
                (str(i) for i in tree.get_children(parent) if str(i).casefold() == wanted.casefold()), None
            )
            if found is None:  # a search or filter left the root out of the tree
                tree.insert(parent, tk.END, iid=wanted, text=name)
                found = wanted
            if open_all:
                tree.item(found, open=True)
            parent = found
        return parent

    def _selected_quarantine_entry_id(self) -> int | None:
        tree = getattr(self, "catalog_tree", None)
        if tree is None or getattr(self, "catalog_view_mode", "list") != "tree":
            return None
        selection = tree.selection()
        if not selection or not str(selection[0]).startswith(ENTRY_PREFIX):
            return None
        return int(str(selection[0])[len(ENTRY_PREFIX):])

    def _popup_quarantine_folder_menu(self, event: tk.Event) -> None:
        menu = tk.Menu(self.root, tearoff=False)
        verifying = self._quarantine_stop is not None and not self._quarantine_stop.is_set()
        menu.add_command(
            label=t("quar.menu.verify_all"), command=self._quarantine_verify_all,
            state="disabled" if verifying else "normal",
        )
        menu.add_command(
            label=t("quar.menu.verify_stop"), command=lambda: self._quarantine_stop.set(),
            state="normal" if verifying else "disabled",
        )
        menu.add_separator()
        menu.add_command(label=t("quar.menu.open_folder"), command=self._quarantine_open_base)
        menu.tk_popup(event.x_root, event.y_root)

    def _popup_quarantine_menu(self, event: tk.Event, entry_id: int) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is None:
            return
        menu = tk.Menu(self.root, tearoff=False)

        def add(key: str, command: Callable[[int], None], enabled: bool = True) -> None:
            menu.add_command(
                label=t(key), command=lambda: command(entry_id), state="normal" if enabled else "disabled"
            )

        add("quar.menu.info", self._show_quarantine_info)
        add("quar.menu.verify", self._quarantine_verify)
        add("quar.menu.rename_user", self._quarantine_change_username)
        menu.add_separator()
        add("quar.menu.continue", self._quarantine_continue)
        add("quar.menu.selective", self._quarantine_selective_rename, entry.disk_state == IN_QUARANTINE)
        add("quar.menu.unify", self._quarantine_unify)
        menu.add_separator()
        add("quar.menu.move_in", self._quarantine_move_now, entry.disk_state != IN_QUARANTINE)
        add("quar.menu.release", self._quarantine_release)
        add("quar.menu.delete", self._quarantine_delete)
        menu.add_separator()
        add("quar.menu.open_folder", self._quarantine_open_folder)
        add("quar.menu.chrome", self._quarantine_open_chrome)
        menu.tk_popup(event.x_root, event.y_root)

    # ------------------------------------------------------------- information
    def _show_quarantine_info(self, entry_id: int) -> None:
        try:
            service = self._quarantine_service()
            entry = service.get(entry_id)
        except QuarantineError:
            return
        folder = None
        if entry.active:
            folder = QuarantineDisk(self.connection).current_folder(entry, self.settings.working_folder)
        if self._quarantine_info is None or not self._quarantine_info.alive():
            self._quarantine_info = InfoWindow(self.root, self._quarantine_verify)
        self._quarantine_info.show(
            entry.id, f"{t('quar.title')} · @{entry.username}", entry_report(service, entry, folder)
        )

    def _quarantine_open_chrome(self, entry_id: int) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is not None:
            _open_chrome_tab(_instagram_profile_url(entry.username))

    def _quarantine_open_folder(self, entry_id: int) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is None:
            return
        folder = QuarantineDisk(self.connection).current_folder(entry, self.settings.working_folder)
        if folder is None:
            messagebox.showinfo(t("quar.title"), t("quar.no_folder"), parent=self.root)
            return
        _open_path_in_explorer(Path(folder))

    def _quarantine_open_base(self) -> None:
        disk = QuarantineDisk(self.connection)
        folder = Path(to_abs(quarantine_folder_rel(self.connection), disk.fs.root))
        if not disk.is_online() or not folder.is_dir():
            messagebox.showinfo(t("quar.title"), t("quar.no_folder"), parent=self.root)
            return
        _open_path_in_explorer(folder)

    # ------------------------------------------------------------- verification
    def _quarantine_verify(self, entry_id: int) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is None or self._quarantine_busy:
            return
        verifier = self._verifier()

        def work(connection, _progress):
            verification = verifier(entry.username)
            QuarantineService(connection).record_check(entry.id, verification)
            return verification

        def done(verification) -> None:
            self._after_quarantine_change()
            messagebox.showinfo(
                t("quar.title"), f"@{entry.username}\n\n{self._verdict_text(verification)}", parent=self.root
            )

        self._quarantine_task(t("quar.verifying", user=entry.username), work, done)

    def _quarantine_verify_all(self) -> None:
        entries = self._quarantine_entries()
        if not entries or self._quarantine_busy:
            return
        settings = load_run_settings(self.connection, self.settings)
        interval = settings.accountcheck_interval_seconds
        if not messagebox.askyesno(
            t("quar.title"), t("quar.verify_all.confirm", count=len(entries), seconds=interval), parent=self.root
        ):
            return
        verifier = self._verifier()
        stop = self._quarantine_stop = threading.Event()

        def work(connection, progress):
            service = QuarantineService(connection)
            counts = {verdict: 0 for verdict in Verdict}
            for index, entry in enumerate(entries):
                if index and stop.wait(interval):
                    break
                verification = verifier(entry.username)
                service.record_check(entry.id, verification)
                counts[verification.verdict] += 1
                progress(f"[{index + 1}/{len(entries)}] @{entry.username}: {verification.verdict.value}")
                if verification.rate_limited:
                    progress(t("quar.verify_all.rate_limited"))
                    break
            stop.set()
            return counts

        def done(counts) -> None:
            self._after_quarantine_change()
            messagebox.showinfo(
                t("quar.title"),
                t("quar.verify_all.done", exists=counts[Verdict.EXISTS], missing=counts[Verdict.MISSING],
                  doubtful=counts[Verdict.DOUBTFUL]),
                parent=self.root,
            )

        self._quarantine_task(t("quar.verify_all.running"), work, done)

    # ------------------------------------------------------------- continue
    def _quarantine_continue(
        self, entry_id: int, *, extra_urls: tuple[str, ...] = (), stories: bool | None = None
    ) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is None or self._quarantine_busy:
            return
        verifier = self._verifier()

        def work(connection, _progress):
            verification = verifier(entry.username)
            QuarantineService(connection).record_check(entry.id, verification)
            return verification

        def done(verification) -> None:
            self._after_quarantine_change()
            if verification.verdict is not Verdict.EXISTS:
                messagebox.showwarning(
                    t("quar.title"),
                    t("quar.continue.not_found", user=entry.username, result=self._verdict_text(verification)),
                    parent=self.root,
                )
                return
            if public_id_mismatch(entry, verification) and not messagebox.askyesno(
                t("quar.title"),
                t("quar.id_mismatch", user=entry.username, stored=entry.instagram_user_id,
                  found=verification.profile_id),
                icon="warning", parent=self.root,
            ):
                return
            service = self._quarantine_service()
            known = {u.url for u in service.urls(entry.id)}
            pending = len(service.pending_urls(entry.id)) + len(set(extra_urls) - known)
            choice = ask_continuation(
                self.root, username=entry.username, pending=pending,
                download_stories=entry.download_stories if stories is None else stories,
                targets=continuation_targets(self.connection),
            )
            if choice is None:
                return
            try:
                service.add_pending_urls(entry.id, extra_urls)
                batch_id, name, added = continue_download(
                    self.connection, entry.id, verification=verification, settings=self.settings, **choice
                )
            except _ERRORS as exc:
                self.connection.rollback()
                messagebox.showerror(t("quar.title"), str(exc), parent=self.root)
                return
            self._after_quarantine_change()
            self._update_pending_button_label()
            self._write_console(t("quar.continue.console", user=entry.username, count=added, batch=name) + "\n")
            messagebox.showinfo(
                t("quar.title"), t("quar.continue.done", count=added, batch=name, id=batch_id), parent=self.root
            )

        self._quarantine_task(t("quar.verifying", user=entry.username), work, done)

    # ------------------------------------------------------------- username / unify
    def _quarantine_change_username(self, entry_id: int) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is None or not self._quarantine_idle():
            return
        answer = simpledialog.askstring(t("quar.title"), t("quar.username.ask", old=entry.username), parent=self.root)
        new_name = (answer or "").strip().lstrip("@")
        if not new_name or new_name == entry.username:
            return
        taken = self.connection.execute(
            "SELECT 1 FROM catalog_accounts WHERE username = ? COLLATE NOCASE AND id <> ?",
            (new_name, entry.catalog_account_id),
        ).fetchone()
        if taken is not None:
            messagebox.showwarning(t("quar.title"), t("quar.username.taken", new=new_name), parent=self.root)
            return
        verifier = self._verifier()

        def done(verification) -> None:
            lines = [self._verdict_text(verification)]
            if verification.verdict is Verdict.EXISTS:
                if public_id_mismatch(entry, verification):
                    lines.append(t("quar.id_mismatch", user=new_name, stored=entry.instagram_user_id,
                                   found=verification.profile_id))
                elif verification.profile_id and entry.instagram_user_id == verification.profile_id:
                    lines.append(t("quar.username.same_id", id=verification.profile_id))
                else:
                    lines.append(t("quar.username.unknown_id", found=verification.profile_id or "-"))
            lines.append(t("quar.username.confirm", old=entry.username, new=new_name))
            if not messagebox.askyesno(t("quar.title"), "\n\n".join(lines), parent=self.root):
                return
            if not self._rename_account_flow(entry.catalog_account_id, new_name):
                return
            if verification.verdict is Verdict.EXISTS:
                self._quarantine_service().record_check(entry.id, verification)
            self._after_quarantine_change()

        self._quarantine_task(t("quar.verifying", user=new_name), lambda _c, _p: verifier(new_name), done)

    def _quarantine_unify(self, entry_id: int) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is None or not self._quarantine_idle() or not self._fsops_guard():
            return
        names = [
            str(r[0])
            for r in self.connection.execute(
                "SELECT username FROM catalog_accounts WHERE id <> ? ORDER BY username COLLATE NOCASE",
                (entry.catalog_account_id,),
            )
        ]
        target = ask_account(
            self.root, title=t("quar.unify.title"), prompt=t("quar.unify.ask", user=entry.username), usernames=names
        )
        if target is None:
            return
        real = next((name for name in names if name.casefold() == target.casefold()), None)
        if real is None:
            messagebox.showwarning(t("quar.unify.title"), t("quar.unify.unknown", user=target), parent=self.root)
            return
        service = AccountRenameService(self.connection)
        try:
            plan = service.plan_rename(
                entry.catalog_account_id, real, survivor="new", confirm_unverified=True, allow_owner_mismatch=True
            )
        except _ERRORS as exc:
            messagebox.showerror(t("quar.unify.title"), str(exc), parent=self.root)
            return
        if plan.owner_mismatch and not messagebox.askyesno(
            t("quar.unify.title"), t("quar.unify.mismatch", old=entry.username, new=real),
            icon="warning", parent=self.root,
        ):
            return
        rows = [(t("quar.unify.row"), f"@{entry.username}", f"@{real}")]
        if not confirm_plan(self.root, plan.plan, extra_rows=rows, can_execute=plan.can_execute):
            return
        try:
            service.execute(plan, lite_path=lite_path_from_settings(self.connection))
        except _ERRORS as exc:
            messagebox.showerror(t("quar.unify.title"), str(exc), parent=self.root)
            return
        self._write_console(f"{plan.plan.title}: OK\n")
        self._after_account_rename(plan.old_username, plan.new_username)
        self._after_quarantine_change()

    # ------------------------------------------------------------- disk actions
    def _quarantine_move_now(self, entry_id: int) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is None or not self._quarantine_idle():
            return
        if not messagebox.askyesno(t("quar.title"), t("quar.move.confirm", user=entry.username), parent=self.root):
            return
        working = self.settings.working_folder
        self._quarantine_task(
            t("quar.moving", user=entry.username),
            lambda connection, _p: QuarantineDisk(connection).move_in(QuarantineService(connection).get(entry.id), working),
            lambda _result: self._after_quarantine_change(),
        )

    def _quarantine_release(self, entry_id: int) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is None or not self._quarantine_idle():
            return
        warning = "" if entry.last_check_status == Verdict.EXISTS.value else t("quar.release.not_verified") + "\n\n"
        if not messagebox.askyesno(
            t("quar.title"), warning + t("quar.release.confirm", user=entry.username), parent=self.root
        ):
            return
        working = self.settings.working_folder

        def work(connection, _progress):
            current = QuarantineService(connection).get(entry.id)
            return QuarantineDisk(connection).release(current, working, "sacada de cuarentena por el usuario")

        def done(batch_id) -> None:
            self._write_console(t("quar.release.done", user=entry.username, batch=batch_id or "-") + "\n")
            self._after_quarantine_change()

        self._quarantine_task(t("quar.moving", user=entry.username), work, done)

    def _quarantine_delete(self, entry_id: int) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is None or not self._quarantine_idle():
            return
        key = "quar.delete.confirm_new" if entry.is_new_account else "quar.delete.confirm_existing"
        if not messagebox.askyesno(t("quar.title"), t(key, user=entry.username), icon="warning", parent=self.root):
            return
        working = self.settings.working_folder

        def work(connection, _progress):
            return QuarantineDisk(connection).discard(QuarantineService(connection).get(entry.id), working)

        def done(item_id) -> None:
            self._write_console(t("quar.delete.done", user=entry.username) + "\n")
            self._after_quarantine_change()
            if not entry.is_new_account and messagebox.askyesno(
                t("quar.title"), t("quar.delete.mark", user=entry.username), parent=self.root
            ):
                self._mark_deleted_for([entry.username])

        self._quarantine_task(t("quar.moving", user=entry.username), work, done)

    # ------------------------------------------------------------- selective rename
    def _quarantine_selective_rename(self, entry_id: int) -> None:
        entry = self._quarantine_entry(entry_id)
        if entry is None or not self._quarantine_idle():
            return
        start = simpledialog.askstring(
            t("quar.title"), t("quar.selective.date", user=entry.username),
            initialvalue=entry.start_now_date or date.today().isoformat(), parent=self.root,
        )
        if start is None:
            return
        try:
            if date.fromisoformat(start.strip()).isoformat() != start.strip():
                raise ValueError
        except ValueError:
            messagebox.showerror(t("quar.title"), t("acct.rename.bad_date"), parent=self.root)
            return
        try:
            job = selective_rename_job(self.connection, entry, start_now_date=start.strip())
        except _ERRORS as exc:
            messagebox.showerror(t("quar.title"), str(exc), parent=self.root)
            return
        self._start_integrated_rename(
            job.start_now_date, job.new_accounts, only_usernames=job.only_usernames,
            scope=QuarantineRenameScope(entry.id), force_new=job.force_new, source_folder=job.source_folder,
        )

    def _finish_quarantine_rename(self, scope: QuarantineRenameScope, result) -> None:
        self.active_process_kind = None
        self._set_process_running(False)
        entry = self._quarantine_service().get(scope.entry_id)
        statuses = [a.status for a in result.accounts if a.username.casefold() == entry.username.casefold()]
        status = statuses[0] if statuses else "SKIPPED"
        try:
            outcome = after_selective_rename(self.connection, scope.entry_id, status, self.settings.working_folder)
        except _ERRORS as exc:
            messagebox.showerror(t("quar.title"), str(exc), parent=self.root)
            outcome = "NOT_MOVED"
        message = t(f"quar.selective.{outcome}", user=entry.username)
        self._write_console(message + "\n")
        self._set_status(message)
        self._after_quarantine_change()

    # ------------------------------------------------------------- batch rename
    def _prepare_quarantine_rename(
        self, batch_id: int, proceed: Callable[[BatchRenamePlan], None], *, only: set[str] | None = None
    ) -> None:
        """Before renaming a batch: quarantined folders go in unrenamed, continued ones come back.

        Nothing moves without the user's confirmation (v4.30.0 rule). ``only`` limits the
        continuations to those usernames (right-click rename of some accounts).
        """

        if not self._quarantine_available():
            proceed(BatchRenamePlan(batch_id))
            return
        plan = batch_rename_plan(self.connection, batch_id)
        if only is not None:
            plan.to_quarantine = []
            plan.returning = [e for e in plan.returning if e.username.casefold() in only]
            plan.continuations = [e for e in plan.continuations if e.username.casefold() in only]
        if not plan.needs_confirmation:
            proceed(plan)
            return
        if self._quarantine_busy:
            messagebox.showinfo(t("quar.title"), t("quar.busy"), parent=self.root)
            return
        parts = []
        if plan.to_quarantine:
            names = "\n".join(f"  @{e.username}" for e in plan.to_quarantine)
            parts.append(t("quar.rename.to_quarantine", names=names, folder=quarantine_folder_rel(self.connection)))
        if plan.returning:
            names = "\n".join(f"  @{e.username}" for e in plan.returning)
            parts.append(t("quar.rename.returning", names=names))
        parts.append(t("quar.rename.confirm"))
        if not messagebox.askokcancel(t("quar.title"), "\n\n".join(parts), parent=self.root):
            self._set_status(t("rename.blocked.cancelled"))
            return
        working = self.settings.working_folder

        def done(result) -> None:
            moved, problems = result
            for line in (*moved, *problems):
                self._write_console(f"[Cuarentena] {line}\n")
            self._after_quarantine_change()
            if problems:
                messagebox.showwarning(
                    t("quar.title"), t("quar.rename.problems", problems="\n".join(problems)), parent=self.root
                )
                waiting = {e.username for e in plan.returning}
                if any(line.split(":", 1)[0].lstrip("@") in waiting for line in problems):
                    return  # a continued account would be renamed without its earlier files
            proceed(plan)

        self._quarantine_task(
            t("quar.rename.moving"), lambda connection, _p: move_before_rename(connection, plan, working), done
        )

    def _release_after_rename(self, plan: BatchRenamePlan, result=None) -> None:
        """``result`` is ``None`` with the legacy engine: only folders already gone count."""

        if not plan.continuations:
            return
        statuses = {a.username: a.status for a in result.accounts} if result is not None else {}
        released = release_after_batch_rename(self.connection, plan, statuses, self.settings.working_folder)
        for username in released:
            self._write_console(t("quar.release.done", user=username, batch=plan.batch_id) + "\n")

    # ------------------------------------------------------------- batch table / editor
    def _quarantine_selected_account_manually(self) -> None:
        """«Poner en cuarentena…» on an account of the batch: verified first."""

        if self.selected_index is None or self.active_batch_id is None or not self._quarantine_idle():
            return
        runtime = self._selected_runtime_progress()
        if runtime is None:
            return
        username = self.accounts[self.selected_index].username
        batch_id, account_id = self.active_batch_id, runtime.account_id
        verifier = self._verifier()

        def done(verification) -> None:
            if verification.verdict is Verdict.MISSING:
                question = t("quar.manual.confirm", user=username, result=self._verdict_text(verification))
                icon = "question"
            else:
                question = t("quar.manual.force", user=username, result=self._verdict_text(verification))
                icon = "warning"
            default = "yes" if verification.verdict is Verdict.MISSING else "no"
            if not messagebox.askyesno(t("quar.title"), question, icon=icon, default=default, parent=self.root):
                return
            try:
                entry = self._quarantine_service().quarantine_batch_account(
                    account_id, trigger=TRIGGER_MANUAL, verification=verification,
                    working_folder=self.settings.working_folder,
                )
                resolve_batch_after_quarantine(self.connection, batch_id)
            except _ERRORS as exc:
                self.connection.rollback()
                messagebox.showerror(t("quar.title"), str(exc), parent=self.root)
                return
            self._write_console(t("quar.manual.done", user=entry.username) + "\n")
            self._after_quarantine_change()
            self._update_pending_button_label()

        self._quarantine_task(t("quar.verifying", user=username), lambda _c, _p: verifier(username), done)

    # ------------------------------------------------------------- catalog / account status
    def _catalog_quarantine_account(self) -> None:
        """«Poner en cuarentena…» on a catalog account."""

        account_id = self._selected_catalog_account_id()
        if account_id is None or not self._quarantine_available():
            return
        entry = self._quarantine_service().active_for_account(account_id)
        if entry is not None:
            self._show_quarantine_info(entry.id)
            return
        self._quarantine_catalog_flow([account_id], trigger=TRIGGER_MANUAL)

    def _quarantine_catalog_flow(
        self, account_ids: list[int], *, trigger: str, parent: tk.Misc | None = None,
        on_done: Callable[[], None] | None = None,
    ) -> None:
        """Verify each account, confirm and move the missing ones to quarantine.

        A single account that could not be confirmed as missing can be forced by the user;
        with several accounts only the confirmed ones go in.
        """

        if not self._quarantine_idle():
            return
        parent = parent or self.root
        service = self._quarantine_service()
        targets: list[tuple[int, str]] = []
        for account_id in account_ids:
            row = self.connection.execute(
                "SELECT username FROM catalog_accounts WHERE id = ?", (account_id,)
            ).fetchone()
            if row is not None and service.active_for_account(account_id) is None:
                targets.append((account_id, str(row[0])))
        if not targets:
            messagebox.showinfo(t("quar.title"), t("quar.catalog.nothing"), parent=parent)
            return
        verifier = self._verifier()
        interval = load_run_settings(self.connection, self.settings).accountcheck_interval_seconds
        pause = threading.Event()

        def check(_connection, progress):
            found = []
            for index, (account_id, username) in enumerate(targets):
                if index:
                    pause.wait(interval)
                verification = verifier(username)
                found.append((account_id, username, verification))
                progress(f"[{index + 1}/{len(targets)}] @{username}: {verification.verdict.value}")
                if verification.rate_limited:
                    break
            return found

        def checked(found) -> None:
            missing = [item for item in found if item[2].verdict is Verdict.MISSING]
            if len(targets) == 1 and found:
                _id, username, verification = found[0]
                forced = verification.verdict is not Verdict.MISSING
                question = t(
                    "quar.catalog.force" if forced else "quar.catalog.confirm_one",
                    user=username, result=self._verdict_text(verification),
                )
                if not messagebox.askyesno(
                    t("quar.title"), question, icon="warning" if forced else "question",
                    default="no" if forced else "yes", parent=parent,
                ):
                    return
                chosen = found
            else:
                if not missing:
                    messagebox.showinfo(t("quar.title"), t("quar.catalog.none_missing"), parent=parent)
                    return
                names = ", ".join(f"@{name}" for _i, name, _v in missing[:25])
                if not messagebox.askyesno(
                    t("quar.title"),
                    t("quar.catalog.confirm_many", count=len(missing), skipped=len(targets) - len(missing),
                      names=names),
                    parent=parent,
                ):
                    return
                chosen = missing
            self._quarantine_catalog_apply(chosen, trigger, on_done)

        self._quarantine_task(t("quar.verifying", user=targets[0][1]), check, checked)

    def _quarantine_catalog_apply(self, chosen, trigger: str, on_done: Callable[[], None] | None) -> None:
        working = self.settings.working_folder

        def work(connection, progress):
            service = QuarantineService(connection)
            disk = QuarantineDisk(connection)
            names = []
            for account_id, username, verification in chosen:
                entry = service.quarantine_catalog_account(account_id, trigger=trigger, verification=verification)
                try:
                    disk.move_in(entry, working)
                except (OSError, QuarantineError) as exc:  # stays «pending move»
                    progress(f"@{username}: {exc}")
                connection.commit()
                names.append(username)
            return names

        def done(names) -> None:
            for username in names:
                self._write_console(t("quar.manual.done", user=username) + "\n")
            self._after_quarantine_change()
            if on_done is not None:
                on_done()

        self._quarantine_task(t("quar.moving", user=chosen[0][1]), work, done)

    def _selected_batch_quarantine_entry(self) -> QuarantineEntry | None:
        if self.selected_index is None or not (0 <= self.selected_index < len(self.accounts)):
            return None
        if not self._quarantine_available():
            return None
        return self._quarantine_service().active_for_username(self.accounts[self.selected_index].username)

    def _open_batch_quarantine_info(self) -> None:
        entry = self._selected_batch_quarantine_entry()
        if entry is not None:
            self._show_quarantine_info(entry.id)

    def _editor_quarantine_block(self, account) -> bool:
        """True when the editor must not add *account* because it is quarantined."""

        if not self._quarantine_available():
            return False
        entry = self._quarantine_service().active_for_username(account.username)
        if entry is None or (
            self.saved_batch_id is not None and entry.continuation_batch_id == self.saved_batch_id
        ):
            return False
        if messagebox.askyesno(t("quar.title"), t("quar.editor.blocked", user=entry.username), parent=self.root):
            self._quarantine_continue(
                entry.id, extra_urls=tuple(u.strip() for u in account.urls if u.strip()),
                stories=account.download_stories,
            )
        return True


__all__ = ["ENTRY_PREFIX", "FOLDER_IID", "QuarantineMixin", "QuarantineRenameScope"]
