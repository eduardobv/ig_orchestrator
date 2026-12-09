"""Mixin: «Preparar escaneo en Chrome» and «Importar resultado de Chrome» (feat-gui-42).

Phase 1: the job leaves by clipboard and the result comes back pasted. The logic lives in
``ig_orchestrator.chrome_scan`` (no Tk); this file only draws dialogs.
"""

from __future__ import annotations

import sqlite3
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

from ig_orchestrator.chrome_scan.job import (
    MAX_ACCOUNTS_LIMIT,
    STALE_INDEX_DAYS,
    JobOptions,
    JobPlan,
    jobs_dir,
    plan_job,
    save_job_file,
)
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
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.gui.batches.manage import BatchManageError, create_empty_draft_batch
from ig_orchestrator.gui.batches.resume import load_batch_draft
from ig_orchestrator.gui.draft.service import BatchDraftValidationError, save_batch_draft
from ig_orchestrator.gui.i18n import t

_RECENT_CHOICES = ("0", "24", "48")


class ChromeScanMixin:
    # ------------------------------------------------------------ selection
    def _chrome_scan_jobs_dir(self):
        return jobs_dir(self.settings.sqlite_gui_db_path)

    def _chrome_scan_prepare(self, *, favorites: bool = False) -> None:
        """Menu action: build a job from the selected folders / accounts (or the favorites)."""

        if not is_gui_schema(self.connection):
            messagebox.showinfo(t("chrome.title"), t("chrome.only_gui"), parent=self.root)
            return
        folder_ids = [] if favorites else self._selected_catalog_folder_ids()
        account_ids = [] if favorites or folder_ids else self._selected_catalog_account_ids()
        if not favorites and not folder_ids and not account_ids:
            messagebox.showinfo(t("chrome.title"), t("chrome.select_something"), parent=self.root)
            return
        plan = plan_job(
            self.connection, folder_ids=folder_ids, account_ids=account_ids, favorites=favorites
        )
        if not plan.candidates:
            text = t("chrome.none")
            if plan.skipped_no_files:
                text += "\n\n" + self._chrome_skipped_text(plan.skipped_no_files)
            messagebox.showinfo(t("chrome.title"), text, parent=self.root)
            return
        self._chrome_scan_dialog(plan, folder_ids, account_ids, favorites)

    @staticmethod
    def _chrome_skipped_text(names: list[str]) -> str:
        shown = ", ".join(names[:40]) + (" …" if len(names) > 40 else "")
        return t("chrome.skipped", count=len(names), names=shown)

    # --------------------------------------------------------------- dialog
    def _chrome_scan_dialog(
        self, plan: JobPlan, folder_ids: list[int], account_ids: list[int], favorites: bool
    ) -> None:
        window = tk.Toplevel(self.root)
        window.title(t("chrome.title"))
        window.transient(self.root)
        window.resizable(False, False)
        frame = ttk.Frame(window, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        summary = tk.StringVar()
        cap_var = tk.IntVar(value=MAX_ACCOUNTS_LIMIT)
        like_var = tk.BooleanVar(value=False)
        stories_var = tk.BooleanVar(value=True)
        recent_var = tk.StringVar(value="0")

        def refresh(*_args: object) -> None:
            try:
                cap = int(cap_var.get())
            except (tk.TclError, ValueError):
                cap = MAX_ACCOUNTS_LIMIT
            plan.options = JobOptions(
                stories=stories_var.get(),
                mark_like=like_var.get(),
                recent_check=int(recent_var.get() or 0),
                max_accounts=cap,
            ).clamped()
            text = t("chrome.candidates", count=len(plan.candidates), cap=plan.options.max_accounts)
            if plan.left_out:
                text += "\n" + t("chrome.left_out", count=len(plan.left_out))
            summary.set(text)

        ttk.Label(frame, textvariable=summary, justify=tk.LEFT).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frame, text=t("chrome.cap")).grid(row=1, column=0, sticky="w", pady=(10, 0))
        ttk.Spinbox(frame, from_=1, to=MAX_ACCOUNTS_LIMIT, width=5, textvariable=cap_var, command=refresh).grid(
            row=1, column=1, sticky="w", pady=(10, 0)
        )
        cap_var.trace_add("write", refresh)
        ttk.Checkbutton(frame, text=t("chrome.like"), variable=like_var, command=refresh).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(8, 0)
        )
        ttk.Checkbutton(frame, text=t("chrome.stories"), variable=stories_var, command=refresh).grid(
            row=3, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(frame, text=t("chrome.recent")).grid(row=4, column=0, sticky="w", pady=(8, 0))
        combo = ttk.Combobox(frame, values=_RECENT_CHOICES, textvariable=recent_var, width=5, state="readonly")
        combo.grid(row=4, column=1, sticky="w", pady=(8, 0))
        combo.bind("<<ComboboxSelected>>", refresh)

        if plan.stale:
            ttk.Label(
                frame,
                text=t("chrome.stale", count=len(plan.stale), days=STALE_INDEX_DAYS),
                foreground="#a15c00",
                justify=tk.LEFT,
            ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))
            ttk.Button(
                frame,
                text=t("chrome.sync"),
                command=lambda: self._chrome_scan_sync(window, plan, folder_ids, account_ids, favorites),
            ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(4, 0))

        buttons = ttk.Frame(frame)
        buttons.grid(row=7, column=0, columnspan=2, sticky="e", pady=(14, 0))

        def generate() -> None:
            refresh()
            try:
                path, text = save_job_file(plan, self.connection, self._chrome_scan_jobs_dir())
            except OSError as exc:
                messagebox.showerror(t("chrome.title"), str(exc), parent=window)
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            options = plan.options
            self._write_console(t("chrome.generated_log", job=plan.job_id, path=str(path)) + "\n")
            window.destroy()
            messagebox.showinfo(
                t("chrome.title"),
                t(
                    "chrome.generated",
                    count=len(plan.selected),
                    cap=options.max_accounts,
                    like=t("chrome.yes") if options.mark_like else t("chrome.no"),
                    stories=t("chrome.yes") if options.stories else t("chrome.no"),
                    path=str(path),
                ),
                parent=self.root,
            )
            if plan.skipped_no_files:
                messagebox.showinfo(
                    t("chrome.title"), self._chrome_skipped_text(plan.skipped_no_files), parent=self.root
                )

        ttk.Button(buttons, text=t("chrome.generate"), command=generate).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(buttons, text=t("chrome.cancel"), command=window.destroy).pack(side=tk.LEFT)
        refresh()
        window.grab_set()

    def _chrome_scan_sync(
        self, window: tk.Toplevel, plan: JobPlan, folder_ids: list[int], account_ids: list[int], favorites: bool
    ) -> None:
        """Re-index the disk for the selection (existing scan), then the user reopens the dialog."""

        from ig_orchestrator.library.scanner import ACCOUNT, ALL, CATEGORY

        window.destroy()
        if folder_ids and len(folder_ids) == 1:
            folder = self._fsops_service().folder(folder_ids[0])
            self._run_scan(CATEGORY, rel_scope=folder.rel_path)
        elif len(account_ids) == 1:
            self._run_scan(ACCOUNT, account_id=account_ids[0])
        else:
            self._run_scan(ALL)
        messagebox.showinfo(t("chrome.title"), t("chrome.sync_started"), parent=self.root)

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

        def check() -> None:
            state["plan"] = None
            create_button.configure(state="disabled")
            try:
                scan = parse_result(text_box.get("1.0", tk.END), jobs_directory=self._chrome_scan_jobs_dir())
            except ResultError as exc:
                show(t("chrome.invalid", error=str(exc)))
                return
            job = load_job(self._chrome_scan_jobs_dir(), scan.job_id)
            usernames = [str(a.get("username")) for a in job.get("accounts", []) if isinstance(a, dict)]
            plan = plan_import(self.connection, scan, job_usernames=usernames)
            state["plan"] = plan
            existing = {str(r[0]) for r in self.connection.execute("SELECT name FROM batches")}
            name_var.set(suggest_batch_name(job, scan.job_id, existing))
            show(self._chrome_preview_text(plan))
            if plan.total_urls:
                create_button.configure(state="normal")

        def create() -> None:
            plan = state["plan"]
            if plan is None:
                return
            if self._chrome_scan_apply(window, plan, name_var.get().strip()):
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
        text_box.focus_set()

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
            if item.recovered:
                extra.append(t("chrome.recovered", count=len(item.recovered)))
            if account.stories_downloaded:
                extra.append(t("chrome.stories_n", count=account.stories_downloaded))
            if item.owner_to_save:
                extra.append(t("chrome.owner_new", owner=item.owner_to_save))
            extra.extend(item.warnings)
            suffix = f"  ({'; '.join(extra)})" if extra else ""
            lines.append(f"✓ @{account.username}: {len(item.urls)} URLs{suffix}")
        if plan.pending:
            lines.append("")
            lines.append(t("chrome.pending", names=", ".join(plan.pending)))
        return "\n".join(lines)

    def _chrome_scan_apply(self, window: tk.Toplevel, plan: ImportPlan, name: str) -> bool:
        """Create the empty batch, fill it and save it; offer to open it. True when created."""

        if not name:
            messagebox.showwarning(t("chrome.import_title"), t("chrome.name_required"), parent=window)
            return False
        draft = build_draft(plan, name, date.today().isoformat())
        if not draft.accounts:
            messagebox.showinfo(t("chrome.import_title"), t("chrome.nothing_new"), parent=window)
            return False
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
            return False
        if save_owners:
            save_owner_ids(self.connection, plan)
        self._write_console(
            t("chrome.created_log", name=name, accounts=len(draft.accounts), urls=plan.total_urls) + "\n"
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
        return True
