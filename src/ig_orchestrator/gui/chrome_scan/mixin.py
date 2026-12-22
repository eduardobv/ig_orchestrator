"""Mixin: «Preparar escaneo en Chrome», «Escaneos de Chrome guardados» and «Importar resultado de Chrome».

The scan window itself (account table, bridge, batch) is ``scan_dialog.ChromeScanDialog`` (feat-gui-50).
The logic lives in ``ig_orchestrator.chrome_scan`` (no Tk); this file only draws dialogs.
"""

from __future__ import annotations

import sqlite3
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

from ig_orchestrator.chrome_scan.job import FAVORITES_KIND, JobOptions, JobPlan, jobs_dir, plan_job
from ig_orchestrator.chrome_scan.result import (
    ImportPlan,
    ResultError,
    build_draft,
    load_job,
    parse_result,
    plan_import,
    save_owner_ids,
    suggest_batch_name,
)
from ig_orchestrator.chrome_scan.stale_sync import (
    CANCELLED,
    FAILED,
    OK,
    REASON_BUSY,
    REASON_OFFLINE,
    REASON_PROCESS,
    SyncOutcome,
)
from ig_orchestrator.chrome_scan.private_downloads import record_chrome_downloads
from ig_orchestrator.chrome_scan.store import (
    delete_scan_job,
    deleted_usernames,
    list_scan_jobs,
    load_rows,
    load_scan_job,
    mark_batch,
    record_result,
)
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.exchange import downloaded
from ig_orchestrator.media_viewer.arrivals import sweep_accounts
from ig_orchestrator.gui.batches.manage import BatchManageError, create_empty_draft_batch
from ig_orchestrator.gui.batches.resume import load_batch_draft
from ig_orchestrator.gui.chrome_scan.candidates_dialog import CandidatesDialog
from ig_orchestrator.gui.chrome_scan.feed_report_dialog import FeedReportDialog
from ig_orchestrator.gui.chrome_scan.feed_dialog import FeedScanDialog
from ig_orchestrator.gui.chrome_scan.newscan_dialog import NewScanDialog
from ig_orchestrator.gui.chrome_scan.scan_dialog import ChromeScanDialog
from ig_orchestrator.gui.draft.service import BatchDraftValidationError, save_batch_draft
from ig_orchestrator.gui.i18n import t

class ChromeScanMixin:
    _chrome_bridge = None  # the running ScanBridge, if any (one at a time)
    _chrome_scan_window: ChromeScanDialog | None = None
    _chrome_feed_window: FeedScanDialog | None = None
    _chrome_candidates_window: CandidatesDialog | None = None
    _chrome_feed_report_window: FeedReportDialog | None = None
    _chrome_newscan_window: NewScanDialog | None = None

    # ------------------------------------------------------------ selection
    def _chrome_scan_jobs_dir(self):
        return jobs_dir(self.settings.sqlite_gui_db_path)

    def _chrome_scan_prepare(self, *, favorites: bool = False, recent_check: int = 0) -> None:
        before = getattr(self, "_discards_before_scan", lambda then: then())
        before(lambda: self._chrome_scan_prepare_now(favorites=favorites, recent_check=recent_check))

    def _chrome_scan_prepare_now(self, *, favorites: bool = False, recent_check: int = 0) -> None:
        """Menu action: open the scan window for the selected folders / accounts (or the favorites).

        Folders and accounts can be selected in the list or in the tree (several with Ctrl/Shift);
        the window lists every candidate and ticks up to the cap (feat-gui-50).
        """

        if not is_gui_schema(self.connection):
            messagebox.showinfo(t("chrome.title"), t("chrome.only_gui"), parent=self.root)
            return
        current = getattr(self, "_chrome_scan_window", None)
        if current is not None and current.alive() and (current.running or current.sync_state["running"]):
            current.focus()
            current.say(t("chrome.window_busy"), "#a15c00")
            return
        prepared = self.scan_prepared.usernames() if self._scan_mode_on() and not favorites else []
        if prepared:  # feat-gui-52: «Scan mode» accounts replace the current selection
            folder_ids = []
            account_ids = self._account_ids_for_usernames(prepared)
        else:
            folder_ids = [] if favorites else self._selected_catalog_folder_ids()
            account_ids = [] if favorites or folder_ids else self._selected_catalog_account_ids()
        if not favorites and not folder_ids and not account_ids:
            messagebox.showinfo(t("chrome.title"), t("chrome.select_something"), parent=self.root)
            return
        plan = plan_job(
            self.connection,
            folder_ids=folder_ids,
            account_ids=account_ids,
            favorites=favorites,
            options=JobOptions(recent_check=recent_check),
        )
        if not plan.candidates:
            text = t("chrome.none_favorites") if favorites else t("chrome.none")
            if plan.skipped_no_files:
                text += "\n\n" + self._chrome_skipped_text(plan.skipped_no_files)
            if plan.not_in_main:
                names = ", ".join(plan.not_in_main[:40]) + (" …" if len(plan.not_in_main) > 40 else "")
                text += "\n\n" + t("chrome.not_in_main", count=len(plan.not_in_main), names=names)
            messagebox.showinfo(t("chrome.title"), text, parent=self.root)
            return
        self._chrome_scan_open_window(plan, folder_ids, account_ids, favorites)

    def _chrome_feed_open(self) -> None:
        getattr(self, "_discards_before_scan", lambda then: then())(self._chrome_feed_open_now)

    def _chrome_feed_open_now(self) -> None:
        """Menu action «Escanear Para ti…» (feat-gui-62): limits window of the Instagram feed scan."""

        if not is_gui_schema(self.connection):
            messagebox.showinfo(t("chrome.title"), t("chrome.only_gui"), parent=self.root)
            return
        current = getattr(self, "_chrome_feed_window", None)
        if current is not None and current.alive():
            current.focus()
            return
        self._chrome_feed_window = FeedScanDialog(self)

    def _chrome_feed_report_open(self, report_id: int | None = None, *, auto: bool = False, job_options=None) -> None:
        """Menu action «Informes del feed…» and end of a feed scan (feat-gui-64): what the feed showed and why."""

        if not is_gui_schema(self.connection):
            messagebox.showinfo(t("chrome.title"), t("chrome.only_gui"), parent=self.root)
            return
        current = getattr(self, "_chrome_feed_report_window", None)
        if current is not None and current.alive():
            if job_options is not None:
                current.job_options = job_options
            current.focus(report_id)
            if auto:
                current.prepare_batch(auto=True)
            return
        self._chrome_feed_report_window = FeedReportDialog(self, report_id, auto=auto, job_options=job_options)

    def _chrome_candidates_open(self) -> None:
        """Menu action «Posibles cuentas a seguir…» (feat-gui-63): review the accounts the feed scan found."""

        if not is_gui_schema(self.connection):
            messagebox.showinfo(t("chrome.title"), t("chrome.only_gui"), parent=self.root)
            return
        current = getattr(self, "_chrome_candidates_window", None)
        if current is not None and current.alive():
            current.focus()
            return
        self._chrome_candidates_window = CandidatesDialog(self)

    def _chrome_newscan_open(self, plan) -> None:
        """«Escanear cuentas nuevas…» of «Posibles cuentas a seguir» (feat-gui-68): scan and verification window."""

        if not is_gui_schema(self.connection):
            messagebox.showinfo(t("chrome.title"), t("chrome.only_gui"), parent=self.root)
            return
        current = getattr(self, "_chrome_newscan_window", None)
        if current is not None and current.alive():
            current.focus()
            current.say(t("ns.window_open"), "#a15c00")
            return
        self._chrome_newscan_window = NewScanDialog(self, plan)

    def _account_ids_for_usernames(self, usernames: list[str]) -> list[int]:
        ids: list[int] = []
        for username in usernames:
            row = self.connection.execute(
                "SELECT id FROM catalog_accounts WHERE username = ? COLLATE NOCASE", (username,)
            ).fetchone()
            if row is not None:
                ids.append(int(row[0]))
        return ids

    def _chrome_scan_open_window(
        self,
        plan: JobPlan,
        folder_ids: list[int],
        account_ids: list[int],
        favorites: bool,
        scan_job_id: int | None = None,
    ) -> None:
        current = getattr(self, "_chrome_scan_window", None)
        if current is not None and current.alive():
            current.on_close()
        self._chrome_scan_window = ChromeScanDialog(
            self, plan, folder_ids=folder_ids, account_ids=account_ids, favorites=favorites, scan_job_id=scan_job_id
        )

    @staticmethod
    def _chrome_skipped_text(names: list[str]) -> str:
        shown = ", ".join(names[:40]) + (" …" if len(names) > 40 else "")
        return t("chrome.skipped", count=len(names), names=shown)

    # ------------------------------------------------------------ saved jobs
    def _chrome_scan_saved(self) -> None:
        """Menu action: list the saved scan jobs; open one to see it and continue the pending accounts."""

        if not is_gui_schema(self.connection):
            messagebox.showinfo(t("chrome.title"), t("chrome.only_gui"), parent=self.root)
            return
        window = tk.Toplevel(self.root)
        window.title(t("chrome.saved_title"))
        window.transient(self.root)
        window.geometry("900x420")
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        columns = ("job", "created", "source", "state", "total", "scanned", "pending", "in_batch")
        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        for column, width in zip(columns, (200, 120, 200, 110, 60, 80, 80, 70), strict=True):
            tree.heading(column, text=t(f"chrome.saved_col.{column}"))
            tree.column(column, width=width, anchor="w" if column in ("job", "created", "source", "state") else "center")
        tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=scroll.set)
        info = tk.StringVar()
        ttk.Label(frame, textvariable=info, foreground="#555").grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))

        def fill() -> None:
            tree.delete(*tree.get_children())
            jobs = list_scan_jobs(self.connection)
            for job in jobs:
                tree.insert("", tk.END, iid=str(job.id), values=(
                    job.job_id, job.created_at[:16].replace("T", " "), job.label, t(f"chrome.state.{job.state}"),
                    job.total, job.scanned, job.pending_selected, job.in_batch,
                ))
            info.set(t("chrome.saved_empty") if not jobs else t("chrome.saved_hint"))

        def chosen() -> int | None:
            selection = tree.selection()
            return int(selection[0]) if selection else None

        def open_job(_event: object = None) -> None:
            scan_job_id = chosen()
            if scan_job_id is None:
                return
            window.destroy()
            self._chrome_scan_open_saved(scan_job_id)

        def delete_job() -> None:
            scan_job_id = chosen()
            if scan_job_id is None:
                return
            current = getattr(self, "_chrome_scan_window", None)
            if current is not None and current.alive() and current.scan_job_id == scan_job_id:
                info.set(t("chrome.saved_in_use"))
                return
            if messagebox.askyesno(t("chrome.saved_title"), t("chrome.saved_delete_q"), parent=window):
                delete_scan_job(self.connection, scan_job_id)
                fill()

        buttons = ttk.Frame(frame)
        buttons.grid(row=2, column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text=t("chrome.saved_open"), command=open_job).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(buttons, text=t("chrome.saved_delete"), command=delete_job).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(buttons, text=t("chrome.close"), command=window.destroy).pack(side=tk.LEFT)
        tree.bind("<Double-Button-1>", open_job)
        window.bind("<Escape>", lambda _e: window.destroy())
        fill()

    def _chrome_scan_open_saved(self, scan_job_id: int) -> None:
        """Rebuild the window of a saved scan job: fresh cut-offs, its rows and what is still pending."""

        current = getattr(self, "_chrome_scan_window", None)
        if current is not None and current.alive() and current.scan_job_id == scan_job_id:
            current.focus()
            return
        if current is not None and current.alive() and (current.running or current.sync_state["running"]):
            current.focus()
            current.say(t("chrome.window_busy"), "#a15c00")
            return
        job = load_scan_job(self.connection, scan_job_id)
        if job is None:
            return
        account_ids = [r.account_id for r in load_rows(self.connection, scan_job_id) if r.account_id is not None]
        plan = plan_job(self.connection, account_ids=account_ids or [-1], options=JobOptions())
        plan.source_kind, plan.source_path, plan.job_id = job.source_kind, job.source_path, job.job_id
        if job.source_kind == FAVORITES_KIND:
            plan.options = JobOptions(max_accounts=plan.account_limit).clamped(plan.account_limit)
        self._chrome_scan_open_window(plan, [], account_ids, False, scan_job_id=scan_job_id)

    def _chrome_sync_blocker(self) -> str:
        """Why the stale sync cannot start now ('' when it can)."""

        if getattr(self, "_scan_running", False):
            return REASON_BUSY
        runner = getattr(self, "process_runner", None)
        if runner is not None and runner.is_running():
            return REASON_PROCESS
        if not self._fsops_online():
            return REASON_OFFLINE
        return ""

    @staticmethod
    def _chrome_sync_outcome_text(outcome: SyncOutcome) -> tuple[str, str]:
        """Status text (with what to do when it went wrong) and its colour."""

        if outcome.status == OK:
            return t("chrome.sync_ok", checked=outcome.checked, seconds=f"{outcome.seconds:.1f}"), "#1b7f3b"
        if outcome.status == CANCELLED:
            return t("chrome.sync_cancelled", checked=outcome.checked, count=outcome.requested), "#a15c00"
        if outcome.status == FAILED:
            hint = {
                REASON_OFFLINE: "chrome.sync_hint_offline",
                REASON_BUSY: "chrome.sync_hint_busy",
                REASON_PROCESS: "chrome.sync_hint_process",
            }.get(outcome.reason, "chrome.sync_hint_other")
            error = outcome.message or t(f"chrome.sync_reason.{outcome.reason}")
            return t("chrome.sync_failed", error=error) + "\n" + t(hint), "#b3261e"
        lines = [t("chrome.sync_partial", checked=outcome.checked, count=outcome.requested)]
        if outcome.still_stale:
            shown = ", ".join(outcome.still_stale[:15]) + (" …" if len(outcome.still_stale) > 15 else "")
            lines.append(t("chrome.sync_still_stale", count=len(outcome.still_stale), names=shown))
        if outcome.errors:
            lines.append(t("chrome.sync_errors", count=outcome.errors))
        if outcome.missing:
            lines.append(t("chrome.sync_missing", count=outcome.missing))
        if outcome.findings:
            lines.append(t("chrome.sync_findings", count=outcome.findings))
        lines.append(t("chrome.sync_hint_partial"))
        return "\n".join(lines), "#a15c00"

    # --------------------------------------------------------------- import
    def _chrome_scan_import(self) -> None:
        """Menu action: paste an ``ig-scan-result/1`` and create a saved batch from it."""

        if not is_gui_schema(self.connection):
            messagebox.showinfo(t("chrome.import_title"), t("chrome.only_gui"), parent=self.root)
            return
        window = tk.Toplevel(self.root)
        window.title(t("chrome.import_title"))
        window.transient(self.root)
        window.geometry("820x640")
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        frame.rowconfigure(4, weight=2)
        ttk.Label(frame, text=t("chrome.import_hint")).grid(row=0, column=0, sticky="w")
        text_box = tk.Text(frame, height=8, wrap="none")
        text_box.grid(row=1, column=0, sticky="nsew")
        preview = tk.Text(frame, height=14, wrap="word", state="disabled")
        preview.grid(row=4, column=0, sticky="nsew", pady=(8, 0))
        name_var = tk.StringVar()
        name_row = ttk.Frame(frame)
        name_row.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        ttk.Label(name_row, text=t("chrome.batch_name")).pack(side=tk.LEFT)
        ttk.Entry(name_row, textvariable=name_var, width=48).pack(side=tk.LEFT, padx=6)
        state: dict[str, ImportPlan | None] = {"plan": None}

        def show(text: str) -> None:
            preview.configure(state="normal")
            preview.delete("1.0", tk.END)
            preview.insert("1.0", text)
            preview.configure(state="disabled")

        def paste() -> None:
            try:
                clip = self.root.clipboard_get()
            except tk.TclError:
                return
            text_box.delete("1.0", tk.END)
            text_box.insert("1.0", clip)
            check()

        def not_found(plan: ImportPlan) -> list[str]:
            gone = deleted_usernames(self.connection)
            return [
                item.result.username
                for item in plan.accounts
                if item.result.status == "NOT_FOUND" and item.result.username.casefold() not in gone
            ]

        def update_delete_button() -> None:
            names = not_found(state["plan"]) if state["plan"] is not None else []
            if not names:
                delete_button.pack_forget()
                return
            delete_button.configure(text=t("chrome.mark_deleted", count=len(names)))
            delete_button.pack(side=tk.LEFT, padx=(0, 18), before=create_button)

        def mark_deleted() -> None:
            plan = state["plan"]
            if plan is None:
                return
            try:  # the saved scan keeps these results even if no batch is created
                record_result(self.connection, plan.scan)
            except sqlite3.Error:
                pass
            if self._mark_deleted_for(not_found(plan), parent=window):
                update_delete_button()

        def check() -> None:
            state["plan"] = None
            create_button.configure(state="disabled")
            update_delete_button()
            try:
                plan, suggested = self._chrome_scan_plan_from_text(text_box.get("1.0", tk.END))
            except ResultError as exc:
                show(t("chrome.invalid", error=str(exc)))
                return
            state["plan"] = plan
            name_var.set(suggested)
            show(self._chrome_preview_text(plan))
            update_delete_button()
            if plan.total_urls:
                create_button.configure(state="normal")

        def create() -> None:
            plan = state["plan"]
            if plan is None:
                return
            try:  # a result of a saved scan job also fills its table (feat-gui-50)
                scan_job_id = record_result(self.connection, plan.scan)
            except sqlite3.Error:
                scan_job_id = None
            batch_id = self._chrome_scan_apply(window, plan, name_var.get().strip())
            if batch_id:
                if scan_job_id is not None:
                    added = [item.result.username for item in plan.importable if item.urls]
                    mark_batch(self.connection, scan_job_id, added, batch_id, name_var.get().strip())
                self._refresh_catalog()
                window.destroy()

        buttons = ttk.Frame(frame)
        buttons.grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Button(buttons, text=t("chrome.paste"), command=paste).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(buttons, text=t("chrome.check"), command=check).pack(side=tk.LEFT)
        bottom = ttk.Frame(frame)
        bottom.grid(row=5, column=0, sticky="e", pady=(10, 0))
        create_button = ttk.Button(bottom, text=t("chrome.create"), command=create, state="disabled")
        create_button.pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(bottom, text=t("chrome.cancel"), command=window.destroy).pack(side=tk.LEFT)
        delete_button = ttk.Button(bottom, command=mark_deleted)  # packed when a result has «No existe»
        text_box.focus_set()

    def _chrome_sweep_discarded(self, usernames: list[str]) -> None:
        """Chrome downloaded again something the user discarded: to the viewer's trash (feat-uc2-36)."""

        moved = sweep_accounts(self.connection, usernames, getattr(self.settings, "working_folder", None))
        if moved:
            self._write_console(t("chrome.discarded_trashed", count=len(moved)) + "\n")

    def _chrome_scan_plan_from_text(self, text: str) -> tuple[ImportPlan, str]:
        """Validate a result text against the saved job; the plan and a free batch name."""

        scan = parse_result(text, jobs_directory=self._chrome_scan_jobs_dir())
        job = load_job(self._chrome_scan_jobs_dir(), scan.job_id)
        usernames = [str(a.get("username")) for a in job.get("accounts", []) if isinstance(a, dict)]
        self._chrome_sweep_discarded([a.username for a in scan.accounts])
        downloaded.auto_downloaded(self.connection)
        plan = plan_import(self.connection, scan, job_usernames=usernames)
        existing = {str(r[0]) for r in self.connection.execute("SELECT name FROM batches")}
        return plan, suggest_batch_name(job, scan.job_id, existing)

    @staticmethod
    def _chrome_preview_text(plan: ImportPlan) -> str:
        lines = [t("chrome.preview_head", job=plan.scan.job_id, accounts=len(plan.importable), urls=plan.total_urls)]
        if plan.scan.aborted:
            lines.append(t("chrome.aborted", reason=plan.scan.aborted, pending=len(plan.pending)))
        if plan.stories_downloaded:
            lines.append(t("chrome.stories_done", count=plan.stories_downloaded))
        lines.append("")
        for item in plan.accounts:
            account = item.result
            if not item.importable:
                lines.append(f"✗ @{account.username}: {account.status}")
                continue
            extra = []
            if item.already_on_disk:
                extra.append(t("chrome.on_disk", count=item.already_on_disk))
            if item.elsewhere:
                extra.append(t("chrome.elsewhere_n", count=item.elsewhere))
            if item.recovered:
                extra.append(t("chrome.recovered", count=len(item.recovered)))
            if account.stories_downloaded:
                extra.append(t("chrome.stories_n", count=account.stories_downloaded))
            if item.chrome_files:
                extra.append(t("chrome.private_n", count=len(item.chrome_files)))
            if item.owner_to_save:
                extra.append(t("chrome.owner_new", owner=item.owner_to_save))
            extra.extend(item.warnings)
            suffix = f"  ({'; '.join(extra)})" if extra else ""
            lines.append(f"✓ @{account.username}: {len(item.urls)} URLs{suffix}")
        if plan.pending:
            lines.append("")
            lines.append(t("chrome.pending", names=", ".join(plan.pending)))
        return "\n".join(lines)

    def _chrome_scan_apply(self, window: tk.Toplevel, plan: ImportPlan, name: str) -> int:
        """Create the empty batch, fill it and save it; offer to open it. The batch id (0 when not created)."""

        if not name:
            messagebox.showwarning(t("chrome.import_title"), t("chrome.name_required"), parent=window)
            return 0
        draft = build_draft(plan, name, date.today().isoformat())
        if not draft.accounts:
            messagebox.showinfo(t("chrome.import_title"), t("chrome.nothing_new"), parent=window)
            return 0
        owners = [item for item in plan.importable if item.owner_to_save]
        save_owners = bool(owners) and messagebox.askyesno(
            t("chrome.import_title"),
            t("chrome.owner_confirm", names=", ".join(f"@{i.result.username}" for i in owners)),
            parent=window,
        )
        try:
            batch_id = create_empty_draft_batch(self.connection, name)
            save_batch_draft(draft, self.connection, settings=self.settings, batch_id=batch_id)
        except (BatchManageError, BatchDraftValidationError, sqlite3.Error, ValueError) as exc:
            messagebox.showerror(t("chrome.import_title"), str(exc), parent=window)
            return 0
        self._scan_mode_register_batch(batch_id)  # feat-gui-52
        if save_owners:
            save_owner_ids(self.connection, plan)
        self._write_console(
            t("chrome.created_log", name=name, accounts=len(draft.accounts), urls=plan.total_urls) + "\n"
        )
        chrome = record_chrome_downloads(
            self.connection, batch_id, plan, getattr(self.settings, "working_folder", None)
        )
        if chrome.completed:
            self._write_console(t("chrome.private_done", count=chrome.completed) + "\n")
        if chrome.missing:
            messagebox.showwarning(
                t("chrome.import_title"), t("chrome.private_missing", count=len(chrome.missing)), parent=window
            )
        if plan.rejected:
            lines = [f"@{i.result.username}: {i.result.status}" for i in plan.rejected]
            if any(i.result.status == "OWNER_MISMATCH" for i in plan.rejected):
                lines.append("")
                lines.append(t("chrome.owner_mismatch_hint"))
            messagebox.showwarning(t("chrome.rejected_title"), "\n".join(lines), parent=window)
        if plan.pending:
            messagebox.showwarning(
                t("chrome.import_title"), t("chrome.pending", names=", ".join(plan.pending)), parent=window
            )
        if not self.process_runner.is_running() and messagebox.askyesno(
            t("chrome.import_title"),
            t("chrome.created_open", name=name, accounts=len(draft.accounts), urls=plan.total_urls),
            parent=window,
        ):
            self._load_persisted_draft(batch_id, load_batch_draft(self.connection, batch_id))
        else:
            messagebox.showinfo(
                t("chrome.import_title"),
                t("chrome.created", name=name, accounts=len(draft.accounts), urls=plan.total_urls),
                parent=window,
            )
        return batch_id
