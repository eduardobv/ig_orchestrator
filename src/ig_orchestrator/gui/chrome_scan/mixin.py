"""Mixin: «Preparar escaneo en Chrome» and «Importar resultado de Chrome» (feat-gui-42).

Phase 1: the job leaves by clipboard and the result comes back pasted. The logic lives in
``ig_orchestrator.chrome_scan`` (no Tk); this file only draws dialogs.
"""

from __future__ import annotations

import queue
import sqlite3
import threading
import tkinter as tk
from pathlib import Path
from datetime import date
from tkinter import messagebox, ttk

from ig_orchestrator.chrome_scan.bridge import (
    EVENT_CONNECTED,
    EVENT_EXPIRED,
    EVENT_PROGRESS,
    EVENT_RESULT,
    EVENT_STOPPED,
    ScanBridge,
)
from ig_orchestrator.chrome_scan.job import (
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
from ig_orchestrator.chrome_scan.speed import MODES, load_default_mode, load_profiles
from ig_orchestrator.chrome_scan.stale_sync import (
    CANCELLED,
    FAILED,
    OK,
    REASON_BUSY,
    REASON_OFFLINE,
    REASON_PROCESS,
    SyncOutcome,
    outcome_from_error,
    outcome_from_report,
    refresh_plan,
    stale_account_ids,
    sync_stale_accounts,
)
from ig_orchestrator.db import connect
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.gui.batches.manage import BatchManageError, create_empty_draft_batch
from ig_orchestrator.gui.batches.resume import load_batch_draft
from ig_orchestrator.gui.draft.service import BatchDraftValidationError, save_batch_draft
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import _gui_setting

_RECENT_CHOICES = ("0", "24", "48")
CONFIRM_SETTING = "chrome.confirm_before_save"
_POLL_MS = 500


class ChromeScanMixin:
    _chrome_bridge: ScanBridge | None = None

    # ------------------------------------------------------------ selection
    def _chrome_scan_jobs_dir(self):
        return jobs_dir(self.settings.sqlite_gui_db_path)

    def _chrome_scan_prepare(self, *, favorites: bool = False, recent_check: int = 0) -> None:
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
        # 50, or the favorite count for a favorites job (feat-gui-48); it can change after a sync.
        cap_var = tk.IntVar(value=plan.account_limit)
        cap_label = tk.StringVar(value=t("chrome.cap", max=plan.account_limit))
        stale_text = tk.StringVar()
        sync_status = tk.StringVar()
        like_var = tk.BooleanVar(value=False)
        stories_var = tk.BooleanVar(value=True)
        recent_var = tk.StringVar(value=str(plan.options.recent_check))
        profiles = load_profiles(self.connection)
        speed_labels = {t(f"chrome.speed.{mode}"): mode for mode in MODES}
        speed_var = tk.StringVar(value=t(f"chrome.speed.{load_default_mode(self.connection)}"))
        speed_info = tk.StringVar()

        def refresh(*_args: object) -> None:
            try:
                cap = int(cap_var.get())
            except (tk.TclError, ValueError):
                cap = plan.account_limit
            plan.options = JobOptions(
                stories=stories_var.get(),
                mark_like=like_var.get(),
                recent_check=int(recent_var.get() or 0),
                max_accounts=cap,
                delay_between_accounts_s=profiles[speed_labels[speed_var.get()]].accounts_s,
                delay_between_steps_ms=profiles[speed_labels[speed_var.get()]].steps_ms,
                speed_mode=speed_labels[speed_var.get()],
            ).clamped(plan.account_limit)
            profile = profiles[plan.options.speed_mode]
            info = profile.summary()
            if plan.options.speed_mode == "intense" and plan.options.mark_like:
                info += "\n" + t("chrome.speed_like_warn")
            speed_info.set(info)
            text = t("chrome.candidates", count=len(plan.candidates), cap=plan.options.max_accounts)
            if favorites:
                text = t("chrome.favorites_source", count=len(plan.candidates)) + "\n" + text
            if plan.left_out:
                text += "\n" + t("chrome.left_out", count=len(plan.left_out))
            summary.set(text)

        ttk.Label(frame, textvariable=summary, justify=tk.LEFT).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frame, textvariable=cap_label).grid(row=1, column=0, sticky="w", pady=(10, 0))
        spin = ttk.Spinbox(frame, from_=1, to=plan.account_limit, width=5, textvariable=cap_var, command=refresh)
        spin.grid(row=1, column=1, sticky="w", pady=(10, 0))
        cap_var.trace_add("write", refresh)
        like_check = ttk.Checkbutton(frame, text=t("chrome.like"), variable=like_var, command=refresh)
        like_check.grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
        stories_check = ttk.Checkbutton(frame, text=t("chrome.stories"), variable=stories_var, command=refresh)
        stories_check.grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Label(frame, text=t("chrome.recent")).grid(row=4, column=0, sticky="w", pady=(8, 0))
        combo = ttk.Combobox(frame, values=_RECENT_CHOICES, textvariable=recent_var, width=5, state="readonly")
        combo.grid(row=4, column=1, sticky="w", pady=(8, 0))
        combo.bind("<<ComboboxSelected>>", refresh)
        ttk.Label(frame, text=t("chrome.speed")).grid(row=5, column=0, sticky="w", pady=(8, 0))
        speed_combo = ttk.Combobox(
            frame, values=list(speed_labels), textvariable=speed_var, width=12, state="readonly"
        )
        speed_combo.grid(row=5, column=1, sticky="w", pady=(8, 0))
        speed_combo.bind("<<ComboboxSelected>>", refresh)
        ttk.Label(frame, textvariable=speed_info, justify=tk.LEFT, foreground="#555").grid(
            row=6, column=0, columnspan=2, sticky="w"
        )

        # Stale index warning + «Sincronizar con disco» (only the stale accounts, in place; feat-gui-49)
        stale_label = ttk.Label(frame, textvariable=stale_text, foreground="#a15c00", justify=tk.LEFT, wraplength=460)
        stale_label.grid(row=7, column=0, columnspan=2, sticky="w", pady=(10, 0))
        sync_row = ttk.Frame(frame)
        sync_row.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        sync_button = ttk.Button(sync_row, text=t("chrome.sync"))
        sync_button.pack(side=tk.LEFT)
        progress_bar = ttk.Progressbar(sync_row, mode="determinate", length=220)
        stop_button = ttk.Button(sync_row, text=t("chrome.sync_stop"))
        status_label = tk.Label(frame, textvariable=sync_status, justify=tk.LEFT, wraplength=460, anchor="w")
        status_label.grid(row=9, column=0, columnspan=2, sticky="w", pady=(6, 0))
        status_label.grid_remove()

        def show_stale() -> None:
            if plan.stale:
                stale_text.set(t("chrome.stale", count=len(plan.stale), days=STALE_INDEX_DAYS))
                stale_label.grid()
                sync_row.grid()
            else:
                stale_label.grid_remove()
                sync_row.grid_remove()

        buttons = ttk.Frame(frame)
        buttons.grid(row=10, column=0, columnspan=2, sticky="e", pady=(14, 0))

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

        def start_bridge() -> None:
            refresh()
            if self._chrome_bridge is not None and self._chrome_bridge.running:
                messagebox.showwarning(t("chrome.title"), t("chrome.bridge_busy"), parent=window)
                return
            try:
                path, _text = save_job_file(plan, self.connection, self._chrome_scan_jobs_dir())
                bridge = ScanBridge(plan.to_dict(self.connection)).start()
            except (OSError, ValueError) as exc:
                messagebox.showerror(t("chrome.title"), str(exc), parent=window)
                return
            self._write_console(t("chrome.bridge_log", job=plan.job_id, port=bridge.port, path=str(path)) + "\n")
            skipped = list(plan.skipped_no_files)
            window.destroy()
            self._chrome_bridge_window(bridge, len(plan.selected))
            if skipped:
                messagebox.showinfo(t("chrome.title"), self._chrome_skipped_text(skipped), parent=self.root)

        bridge_button = ttk.Button(buttons, text=t("chrome.bridge_start"), command=start_bridge)
        bridge_button.pack(side=tk.LEFT, padx=(0, 6))
        generate_button = ttk.Button(buttons, text=t("chrome.generate"), command=generate)
        generate_button.pack(side=tk.LEFT, padx=(0, 6))
        cancel_button = ttk.Button(buttons, text=t("chrome.cancel"), command=window.destroy)
        cancel_button.pack(side=tk.LEFT)

        controls = [spin, like_check, stories_check, sync_button, bridge_button, generate_button, cancel_button]
        readonly_combos = [combo, speed_combo]
        sync_state: dict[str, object] = {"running": False, "cancel": None}

        def set_busy(busy: bool) -> None:
            for widget in controls:
                widget.state(["disabled"] if busy else ["!disabled"])
            for widget in readonly_combos:
                widget.configure(state="disabled" if busy else "readonly")
            if busy:
                progress_bar.pack(side=tk.LEFT, padx=(8, 0))
                stop_button.pack(side=tk.LEFT, padx=(6, 0))
                stop_button.state(["!disabled"])
            else:
                progress_bar.pack_forget()
                stop_button.pack_forget()

        def show_outcome(outcome: SyncOutcome) -> None:
            text, colour = self._chrome_sync_outcome_text(outcome)
            sync_status.set(text)
            status_label.configure(foreground=colour)
            status_label.grid()

        def finish(outcome: SyncOutcome) -> None:
            sync_state["running"] = False
            set_busy(False)
            spin.configure(to=plan.account_limit)
            cap_label.set(t("chrome.cap", max=plan.account_limit))
            if favorites:
                cap_var.set(plan.account_limit)
            refresh()
            show_stale()
            show_outcome(outcome)

        def start_sync() -> None:
            ids = stale_account_ids(plan)
            if not ids or sync_state["running"]:
                return
            blocked = self._chrome_sync_blocker()
            if blocked:
                show_outcome(SyncOutcome(status=FAILED, requested=len(ids), reason=blocked))
                return
            cancel = threading.Event()
            sync_state.update(running=True, cancel=cancel)
            self._scan_running = True  # other syncs wait while this one runs
            events: queue.Queue = queue.Queue()
            gui_db = Path(self.settings.sqlite_gui_db_path)
            progress_bar.configure(maximum=len(ids), value=0)
            sync_status.set(t("chrome.sync_running", count=len(ids), done=0))
            status_label.configure(foreground="#333")
            status_label.grid()
            set_busy(True)
            self._write_console(t("chrome.sync_log_start", count=len(ids)) + "\n")

            def work() -> None:
                try:
                    connection = connect(gui_db)
                    try:
                        report = sync_stale_accounts(
                            connection, ids, cancel_event=cancel, progress=lambda d, n: events.put(("progress", d))
                        )
                    finally:
                        connection.close()
                    events.put(("done", report))
                except Exception as exc:  # noqa: BLE001 - shown in the dialog with hints
                    events.put(("error", exc))

            def poll() -> None:
                try:
                    while True:
                        kind, payload = events.get_nowait()
                        if kind == "progress":
                            progress_bar.configure(value=payload)
                            sync_status.set(t("chrome.sync_running", count=len(ids), done=payload))
                            continue
                        if kind == "error":
                            outcome = outcome_from_error(payload, len(ids))
                        else:
                            refresh_plan(
                                self.connection, plan, folder_ids=folder_ids, account_ids=account_ids, favorites=favorites
                            )
                            outcome = outcome_from_report(payload, len(ids), plan)
                            try:
                                self._reload_catalog()
                            except Exception:  # noqa: BLE001 - the catalog refresh is cosmetic here
                                pass
                        self._write_console(t("chrome.sync_log_end", status=outcome.status, checked=outcome.checked,
                                              count=len(ids), error=outcome.message or "-") + "\n")
                        self._scan_running = False
                        if window.winfo_exists():
                            finish(outcome)
                        return
                except queue.Empty:
                    pass
                except tk.TclError:
                    self._scan_running = False
                    return
                window.after(200, poll)

            threading.Thread(target=work, name="chrome-stale-sync", daemon=True).start()
            window.after(200, poll)

        def stop_sync() -> None:
            cancel = sync_state.get("cancel")
            if isinstance(cancel, threading.Event):
                cancel.set()
                stop_button.state(["disabled"])

        def on_close() -> None:
            if sync_state["running"]:
                window.bell()  # wait for the sync (or stop it) before closing
                return
            window.destroy()

        sync_button.configure(command=start_sync)
        stop_button.configure(command=stop_sync)
        window.protocol("WM_DELETE_WINDOW", on_close)
        show_stale()
        refresh()
        window.grab_set()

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

        def check() -> None:
            state["plan"] = None
            create_button.configure(state="disabled")
            try:
                plan, suggested = self._chrome_scan_plan_from_text(text_box.get("1.0", tk.END))
            except ResultError as exc:
                show(t("chrome.invalid", error=str(exc)))
                return
            state["plan"] = plan
            name_var.set(suggested)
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

    def _chrome_scan_plan_from_text(self, text: str) -> tuple[ImportPlan, str]:
        """Validate a result text against the saved job; the plan and a free batch name."""

        scan = parse_result(text, jobs_directory=self._chrome_scan_jobs_dir())
        job = load_job(self._chrome_scan_jobs_dir(), scan.job_id)
        usernames = [str(a.get("username")) for a in job.get("accounts", []) if isinstance(a, dict)]
        plan = plan_import(self.connection, scan, job_usernames=usernames)
        existing = {str(r[0]) for r in self.connection.execute("SELECT name FROM batches")}
        return plan, suggest_batch_name(job, scan.job_id, existing)

    # --------------------------------------------------------------- bridge
    def _chrome_bridge_window(self, bridge: ScanBridge, total: int) -> None:
        """Status window of a running bridge: link code, live progress, Cancel / Stop."""

        self._chrome_bridge = bridge
        window = tk.Toplevel(self.root)
        window.title(t("chrome.bridge_title"))
        window.transient(self.root)
        window.resizable(False, False)
        frame = ttk.Frame(window, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)
        status = tk.StringVar(value=t("chrome.bridge_waiting", total=total))
        detail = tk.StringVar(value="")
        ttk.Label(frame, text=t("chrome.bridge_hint"), justify=tk.LEFT, wraplength=460).grid(
            row=0, column=0, columnspan=3, sticky="w"
        )
        code_row = ttk.Frame(frame)
        code_row.grid(row=1, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Label(code_row, text=t("chrome.bridge_code")).pack(side=tk.LEFT)
        code_entry = ttk.Entry(code_row, width=44)
        code_entry.insert(0, bridge.link_code)
        code_entry.configure(state="readonly")
        code_entry.pack(side=tk.LEFT, padx=6)

        def copy_code() -> None:
            self.root.clipboard_clear()
            self.root.clipboard_append(bridge.link_code)

        ttk.Button(code_row, text=t("chrome.bridge_copy"), command=copy_code).pack(side=tk.LEFT)
        ttk.Label(frame, textvariable=status, justify=tk.LEFT, wraplength=460).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(12, 0)
        )
        ttk.Label(frame, textvariable=detail, justify=tk.LEFT, wraplength=460, foreground="#555").grid(
            row=3, column=0, columnspan=3, sticky="w"
        )
        confirm_var = tk.BooleanVar(value=_gui_setting(self.connection, CONFIRM_SETTING, "1") in {"1", "true"})
        ttk.Checkbutton(frame, text=t("chrome.bridge_confirm"), variable=confirm_var).grid(
            row=4, column=0, columnspan=3, sticky="w", pady=(10, 0)
        )
        state = {"closed": False, "total": total}

        def close(message: str | None = None) -> None:
            state["closed"] = True
            bridge.stop(notify=False)
            if self._chrome_bridge is bridge:
                self._chrome_bridge = None
            if message:
                self._write_console(message + "\n")
            window.destroy()

        def poll() -> None:
            if state["closed"]:
                return
            try:
                while True:
                    event = bridge.events.get_nowait()
                    if event.kind == EVENT_CONNECTED:
                        status.set(t("chrome.bridge_connected"))
                    elif event.kind == EVENT_PROGRESS:
                        data = event.data
                        status.set(
                            t(
                                "chrome.bridge_progress",
                                index=data.get("index", "?"),
                                total=data.get("total", state["total"]),
                                username=data.get("username", ""),
                            )
                        )
                        detail.set(
                            t(
                                "chrome.bridge_detail",
                                urls=data.get("urls_total", 0),
                                stories=data.get("stories_total", 0),
                                last=data.get("last_url", "") or "—",
                            )
                        )
                    elif event.kind == EVENT_RESULT:
                        close()
                        self._chrome_bridge_import(event.raw, confirm_var.get())
                        return
                    elif event.kind in (EVENT_STOPPED, EVENT_EXPIRED):
                        close(t("chrome.bridge_closed_log", reason=event.kind))
                        return
            except queue.Empty:
                pass
            window.after(_POLL_MS, poll)

        def cancel() -> None:
            close(t("chrome.bridge_closed_log", reason="cancel"))

        buttons = ttk.Frame(frame)
        buttons.grid(row=5, column=0, columnspan=3, sticky="e", pady=(14, 0))
        ttk.Button(buttons, text=t("chrome.bridge_stop"), command=cancel).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(buttons, text=t("chrome.cancel"), command=cancel).pack(side=tk.LEFT)
        window.protocol("WM_DELETE_WINDOW", cancel)
        poll()

    def _chrome_bridge_import(self, raw: str, confirm: bool) -> None:
        """Final result from Chrome: build and save the batch (preview first when *confirm*)."""

        try:
            plan, name = self._chrome_scan_plan_from_text(raw)
        except ResultError as exc:
            messagebox.showerror(t("chrome.import_title"), t("chrome.invalid", error=str(exc)), parent=self.root)
            return
        if not plan.total_urls:
            messagebox.showinfo(t("chrome.import_title"), self._chrome_preview_text(plan) + "\n\n" + t("chrome.nothing_new"), parent=self.root)
            return
        if confirm and not messagebox.askyesno(
            t("chrome.import_title"),
            self._chrome_preview_text(plan) + "\n\n" + t("chrome.bridge_save_q", name=name),
            parent=self.root,
        ):
            return
        self._chrome_scan_apply(self.root, plan, name)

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
