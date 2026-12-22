"""«Preparar escaneo en Chrome» with its account table (feat-gui-50).

One window does everything: choose the accounts (ticks in the table), the options, start the bridge
(or copy the job), follow the progress, receive the result (also a partial one when Chrome stops),
create the batch and reopen a saved scan to continue with the pending accounts. Every message goes to
the status area of the window: no message boxes while the scan runs.

The logic lives in ``ig_orchestrator.chrome_scan`` (no Tk); this file only draws and reacts.
"""

from __future__ import annotations

import json
import queue
import sqlite3
import threading
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import ttk
from typing import Any

from ig_orchestrator.chrome_scan import launch
from ig_orchestrator.exchange import downloaded
from ig_orchestrator.chrome_scan.bridge import (
    EVENT_CONNECTED,
    EVENT_EXPIRED,
    EVENT_PROGRESS,
    EVENT_RESULT,
    EVENT_STOPPED,
    ScanBridge,
)
from ig_orchestrator.chrome_scan.job import STALE_INDEX_DAYS, JobOptions, JobPlan, save_job_file
from ig_orchestrator.chrome_scan.result import (
    ResultError,
    build_draft,
    parse_account,
    parse_result,
    plan_import,
    save_owner_ids,
    suggest_batch_name,
)
from ig_orchestrator.chrome_scan.private_downloads import record_chrome_downloads
from ig_orchestrator.chrome_scan.speed import MODES, load_default_mode, load_profiles
from ig_orchestrator.chrome_scan.stale_sync import (
    FAILED,
    SyncOutcome,
    outcome_from_error,
    outcome_from_report,
    refresh_plan,
    stale_account_ids,
    sync_stale_accounts,
)
from ig_orchestrator.chrome_scan.store import (
    PENDING,
    add_candidates,
    create_scan_job,
    default_selection,
    deleted_usernames,
    finish_run,
    last_scans,
    load_rows,
    load_scan_job,
    load_scanned_settings,
    mark_batch,
    record_account,
    record_result,
    recently_scanned,
    remove_pending_accounts,
    save_selection,
    start_run,
    stored_scan,
)
from ig_orchestrator.db import connect
from ig_orchestrator.gui.batches.manage import (
    BatchManageError,
    create_empty_draft_batch,
    list_appendable_batches,
)
from ig_orchestrator.gui.batches.resume import load_batch_draft
from ig_orchestrator.gui.chrome_scan.table import (
    CENTERED,
    COLUMNS,
    WIDTHS,
    TableRow,
    auto_flow_failures,
    build_rows,
    deletion_targets,
    removable_usernames,
    retry_targets,
    row_tags,
    row_values,
    summary_counts,
)
from ig_orchestrator.gui.draft.merge import append_accounts
from ig_orchestrator.gui.draft.service import BatchDraftValidationError, save_batch_draft
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import _gui_setting, _instagram_profile_url, _open_chrome_tab
from ig_orchestrator.gui.shared.treeview_sort import bind_treeview_sort

CONFIRM_SETTING = "chrome.confirm_before_save"
CONNECT_WAIT_MS = launch.CONNECT_WAIT_SECONDS * 1000
RECENT_CHOICES = ("0", "24", "48")
POLL_MS = 500

INFO = "#333333"
GOOD = "#1b7f3b"
WARN = "#a15c00"
BAD = "#b3261e"


class ChromeScanDialog:
    """The window. ``app`` is the ``InstagramOrchestratorApp`` (connection, settings, console…)."""

    def __init__(
        self,
        app: Any,
        plan: JobPlan,
        *,
        folder_ids: list[int],
        account_ids: list[int],
        favorites: bool,
        scan_job_id: int | None = None,
    ) -> None:
        self.app = app
        self.connection = app.connection
        self.plan = plan
        self.folder_ids = folder_ids
        self.account_ids = account_ids
        self.favorites = favorites
        self.scan_job_id = scan_job_id
        self.bridge: ScanBridge | None = None
        self.run_job_id = ""  # run going on (bridge or clipboard)
        self.batch_id: int | None = None
        self.rows: list[TableRow] = []
        self.sync_state: dict[str, object] = {"running": False, "cancel": None}
        self.scanned = load_scanned_settings(self.connection)
        stored = load_rows(self.connection, scan_job_id) if scan_job_id else []
        recent = self._recent()
        if stored:
            self.ticked = {
                r.account_id for r in stored if r.selected and r.status == PENDING and r.account_id is not None
            } & {c.account_id for c in plan.candidates}
            if not self.ticked:
                done = {r.username.casefold() for r in stored if r.status != PENDING}
                self.ticked = set(default_selection(plan.candidates, plan.account_limit, recent=recent, processed=done))
        else:
            self.ticked = set(default_selection(plan.candidates, plan.account_limit, recent=recent))
        self._build()
        self.reload_rows()
        self.show_stale()
        self.refresh_options()
        if scan_job_id:
            self._show_batch_section_if_needed()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        root = self.app.root
        window = self.window = tk.Toplevel(root)
        window.title(t("chrome.title"))
        window.transient(root)
        window.geometry("1180x760")
        window.minsize(940, 560)
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)

        self.summary = tk.StringVar()
        ttk.Label(frame, textvariable=self.summary, justify=tk.LEFT, font=("Segoe UI", 9, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )

        # ------- options (left) and selection (right)
        top = ttk.Frame(frame)
        top.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        top.columnconfigure(1, weight=1)
        options = ttk.LabelFrame(top, text=t("chrome.options"), padding=6)
        options.grid(row=0, column=0, sticky="nw")
        self.like_var = tk.BooleanVar(value=False)
        self.stories_var = tk.BooleanVar(value=True)
        self.recent_var = tk.StringVar(value=str(self.plan.options.recent_check))
        self.profiles = load_profiles(self.connection)
        self.speed_labels = {t(f"chrome.speed.{mode}"): mode for mode in MODES}
        self.speed_var = tk.StringVar(value=t(f"chrome.speed.{load_default_mode(self.connection)}"))
        self.speed_info = tk.StringVar()
        self.like_check = ttk.Checkbutton(options, text=t("chrome.like"), variable=self.like_var,
                                          command=self.refresh_options)
        self.like_check.grid(row=0, column=0, columnspan=2, sticky="w")
        self.stories_check = ttk.Checkbutton(options, text=t("chrome.stories"), variable=self.stories_var,
                                             command=self.refresh_options)
        self.stories_check.grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Label(options, text=t("chrome.recent")).grid(row=2, column=0, sticky="w", pady=(4, 0))
        self.recent_combo = ttk.Combobox(options, values=RECENT_CHOICES, textvariable=self.recent_var, width=5,
                                         state="readonly")
        self.recent_combo.grid(row=2, column=1, sticky="w", pady=(4, 0), padx=(6, 0))
        self.recent_combo.bind("<<ComboboxSelected>>", self.refresh_options)
        ttk.Label(options, text=t("chrome.speed")).grid(row=3, column=0, sticky="w", pady=(4, 0))
        self.speed_combo = ttk.Combobox(options, values=list(self.speed_labels), textvariable=self.speed_var,
                                        width=12, state="readonly")
        self.speed_combo.grid(row=3, column=1, sticky="w", pady=(4, 0), padx=(6, 0))
        self.speed_combo.bind("<<ComboboxSelected>>", self.refresh_options)
        ttk.Label(options, textvariable=self.speed_info, justify=tk.LEFT, foreground="#555").grid(
            row=4, column=0, columnspan=2, sticky="w"
        )

        selection = ttk.LabelFrame(top, text=t("chrome.selection"), padding=6)
        selection.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        self.first_var = tk.IntVar(value=self.plan.account_limit)
        first_row = ttk.Frame(selection)
        first_row.pack(anchor="w")
        self.first_button = ttk.Button(first_row, text=t("chrome.select_first"), command=self.select_first)
        self.first_button.pack(side=tk.LEFT)
        self.first_spin = ttk.Spinbox(first_row, from_=1, to=self.plan.account_limit, width=5,
                                      textvariable=self.first_var)
        self.first_spin.pack(side=tk.LEFT, padx=(4, 0))
        self.skip_recent_var = tk.BooleanVar(value=True)
        self.skip_recent_check = ttk.Checkbutton(
            first_row, text=t("chrome.skip_recent", hours=self.scanned.hours), variable=self.skip_recent_var
        )
        self.skip_recent_check.pack(side=tk.LEFT, padx=(8, 0))
        buttons_row = ttk.Frame(selection)
        buttons_row.pack(anchor="w", pady=(4, 0))
        self.tick_button = ttk.Button(buttons_row, text=t("chrome.tick_marked"), command=lambda: self.tick_marked(True))
        self.tick_button.pack(side=tk.LEFT)
        self.untick_button = ttk.Button(buttons_row, text=t("chrome.untick_marked"),
                                        command=lambda: self.tick_marked(False))
        self.untick_button.pack(side=tk.LEFT, padx=(4, 0))
        self.none_button = ttk.Button(buttons_row, text=t("chrome.select_none"), command=self.select_none)
        self.none_button.pack(side=tk.LEFT, padx=(4, 0))
        self.retry_button = ttk.Button(buttons_row, text=t("chrome.retry"), command=self.retry_failed)
        self.retry_button.pack(side=tk.LEFT, padx=(12, 0))
        self.ticked_text = tk.StringVar()
        ttk.Label(selection, textvariable=self.ticked_text, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(4, 0))
        legend = tk.Label(selection, text=t("chrome.legend", hours=self.scanned.hours), justify=tk.LEFT,
                          foreground=self.scanned.color, anchor="w", wraplength=520)
        legend.pack(anchor="w")

        # ------- stale index warning + «Sincronizar con disco» (feat-gui-49)
        stale_box = ttk.Frame(frame)
        stale_box.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.stale_text = tk.StringVar()
        self.stale_label = ttk.Label(stale_box, textvariable=self.stale_text, foreground=WARN, justify=tk.LEFT,
                                     wraplength=1100)
        self.stale_label.pack(anchor="w")
        self.sync_row = ttk.Frame(stale_box)
        self.sync_row.pack(anchor="w", pady=(2, 0))
        self.sync_button = ttk.Button(self.sync_row, text=t("chrome.sync"), command=self.start_sync)
        self.sync_button.pack(side=tk.LEFT)
        self.sync_bar = ttk.Progressbar(self.sync_row, mode="determinate", length=220)
        self.sync_stop = ttk.Button(self.sync_row, text=t("chrome.sync_stop"), command=self.stop_sync)
        self.sync_status = tk.StringVar()
        self.sync_label = tk.Label(stale_box, textvariable=self.sync_status, justify=tk.LEFT, wraplength=1100,
                                   anchor="w")

        # ------- table
        tree = self.tree = ttk.Treeview(frame, columns=COLUMNS, show="headings", selectmode="extended")
        for column in COLUMNS:
            tree.heading(column, text=t(f"chrome.col.{column}"))
            tree.column(column, width=WIDTHS[column], anchor="center" if column in CENTERED else "w",
                        stretch=column in ("notes", "folder"))
        tree.tag_configure("recent", foreground=self.scanned.color)
        tree.tag_configure("failed", foreground=BAD)
        tree.tag_configure("queued", foreground="#555555")
        tree.tag_configure("unavailable", foreground="#9e9e9e")
        in_batch = getattr(self.app, "catalog_colors", {}).get("in_batch") or "#f5c08c"
        tree.tag_configure("in_batch", background=in_batch)
        tree.grid(row=3, column=0, sticky="nsew", pady=(8, 0))
        scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
        scroll.grid(row=3, column=1, sticky="ns", pady=(8, 0))
        tree.configure(yscrollcommand=scroll.set)
        tree.bind("<ButtonRelease-1>", self.on_click)
        tree.bind("<space>", lambda _e: self.toggle_marked())
        tree.bind("<Double-Button-1>", self.on_double_click)  # feat-gui-55
        tree.bind("<Button-3>", self.on_right_click)
        self.menu = tk.Menu(window, tearoff=False)
        self.menu.add_command(label=t("chrome.menu_open"), command=self.open_marked_in_chrome)
        self.menu.add_command(label=t("chrome.menu_remove"), command=self.remove_from_scan)
        self.menu.add_command(label=t("chrome.menu_retry"), command=self.retry_failed)
        tree.bind("<<TreeviewSelect>>", lambda _e: self.update_delete_button())
        self.resort = bind_treeview_sort(tree, COLUMNS, title_for=lambda c: t(f"chrome.col.{c}"))

        # ------- run status, link code
        run_box = ttk.Frame(frame)
        run_box.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        run_box.columnconfigure(1, weight=1)
        self.run_bar = ttk.Progressbar(run_box, mode="determinate", length=240)
        self.run_bar.grid(row=0, column=0, sticky="w")
        self.run_bar.grid_remove()
        self.code_row = ttk.Frame(run_box)
        self.code_row.grid(row=0, column=1, sticky="w", padx=(10, 0))
        ttk.Label(self.code_row, text=t("chrome.bridge_code")).pack(side=tk.LEFT)
        self.code_entry = ttk.Entry(self.code_row, width=44)
        self.code_entry.pack(side=tk.LEFT, padx=6)
        ttk.Button(self.code_row, text=t("chrome.bridge_copy"), command=self.copy_code).pack(side=tk.LEFT)
        self.code_row.grid_remove()
        self.status = tk.StringVar()
        self.status_label = tk.Label(run_box, textvariable=self.status, justify=tk.LEFT, wraplength=1120, anchor="w")
        self.status_label.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.detail = tk.StringVar()
        ttk.Label(run_box, textvariable=self.detail, justify=tk.LEFT, wraplength=1120, foreground="#555").grid(
            row=2, column=0, columnspan=2, sticky="w"
        )

        # ------- batch creation (after a result)
        self.batch_box = ttk.LabelFrame(frame, text=t("chrome.batch_box"), padding=6)
        self.batch_box.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self.target_var = tk.StringVar(value="new")  # "new" or "existing" (feat-gui-57)
        self.target_ids: dict[str, int] = {}
        self.target_choice = tk.StringVar()
        target_row = ttk.Frame(self.batch_box)
        target_row.pack(fill=tk.X)
        ttk.Radiobutton(target_row, text=t("chrome.target_new"), value="new", variable=self.target_var,
                        command=self._refresh_target).pack(side=tk.LEFT)
        self.target_radio = ttk.Radiobutton(target_row, text=t("chrome.target_existing"), value="existing",
                                            variable=self.target_var, command=self._refresh_target)
        self.target_radio.pack(side=tk.LEFT, padx=(14, 0))
        self.target_combo = ttk.Combobox(target_row, textvariable=self.target_choice, width=38, state="disabled")
        self.target_combo.pack(side=tk.LEFT, padx=6)
        name_row = ttk.Frame(self.batch_box)
        name_row.pack(fill=tk.X, pady=(4, 0))
        self.name_label = ttk.Label(name_row, text=t("chrome.batch_name"))
        self.name_label.pack(side=tk.LEFT)
        self.name_var = tk.StringVar()
        self.name_entry = ttk.Entry(name_row, textvariable=self.name_var, width=40)
        self.name_entry.pack(side=tk.LEFT, padx=6)
        self.owners_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(name_row, text=t("chrome.save_owners"), variable=self.owners_var).pack(side=tk.LEFT)
        self.create_button = ttk.Button(name_row, text=t("chrome.create"), command=self.create_batch)
        self.create_button.pack(side=tk.LEFT, padx=(10, 0))
        self.open_button = ttk.Button(name_row, text=t("chrome.open_batch"), command=self.open_batch,
                                      state="disabled")
        self.open_button.pack(side=tk.LEFT, padx=(6, 0))
        # feat-uc4-15: shown only when another instance already has some of these; not saved
        self.elsewhere_var = tk.BooleanVar(window, False)
        self.elsewhere_check = ttk.Checkbutton(self.batch_box, variable=self.elsewhere_var)
        self.batch_box.grid_remove()

        # ------- bottom buttons
        flags = ttk.Frame(frame)  # their own row: with the buttons they do not fit (feat-gui-76)
        flags.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        bottom = ttk.Frame(frame)
        bottom.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.confirm_var = tk.BooleanVar(
            value=_gui_setting(self.connection, CONFIRM_SETTING, "1") in {"1", "true"}
        )
        ttk.Checkbutton(flags, text=t("chrome.bridge_confirm"), variable=self.confirm_var).pack(side=tk.LEFT)
        # feat-gui-58: scan -> new batch -> run, stopping at the first problem (off by default, not saved)
        self.auto_var = tk.BooleanVar(value=False)
        self.auto_check = ttk.Checkbutton(flags, text=t("chrome.auto"), variable=self.auto_var)
        self.auto_check.pack(side=tk.LEFT, padx=(12, 0))
        # feat-gui-76: both remembered
        self.skip_failed_var = self._flag_check(flags, "chrome.auto_skip_failed", launch.SKIP_FAILED_SETTING)
        self.connect_var = self._flag_check(flags, "chrome.auto_connect", launch.AUTO_CONNECT_SETTING)
        self.connected = False
        self.auto_run = False  # the flow of the run going on (fixed when it starts)
        self.run_sent: set[str] = set()
        # read by the scheduled scan (feat-gui-77)
        self.last_event_at: datetime | None = None
        self.outcome: str | None = None  # how the automatic flow ended; None: it never got there
        self.scan_aborted: str | None = None
        self.stopped_here = False  # «Desconectar» pressed: not a Chrome failure
        self.delete_button = ttk.Button(bottom, command=self.mark_deleted)  # packed when there is something to mark
        self.close_button = ttk.Button(bottom, text=t("chrome.close"), command=self.on_close)
        self.close_button.pack(side=tk.RIGHT)
        self.disconnect_button = ttk.Button(bottom, text=t("chrome.bridge_stop"), command=self.disconnect)
        self.disconnect_button.pack(side=tk.RIGHT, padx=(0, 6))
        self.disconnect_button.pack_forget()
        self.generate_button = ttk.Button(bottom, text=t("chrome.generate"), command=self.generate)
        self.generate_button.pack(side=tk.RIGHT, padx=(0, 6))
        start_text = t("chrome.continue_start") if self.scan_job_id else t("chrome.bridge_start")
        self.start_button = ttk.Button(bottom, text=start_text, command=self.start_bridge)
        self.start_button.pack(side=tk.RIGHT, padx=(0, 6))

        window.protocol("WM_DELETE_WINDOW", self.on_close)
        window.bind("<Escape>", lambda _e: self.on_close())

    # ---------------------------------------------------------------- helpers
    def say(self, text: str, colour: str = INFO) -> None:
        self.status.set(text)
        self.status_label.configure(foreground=colour)

    def alive(self) -> bool:
        try:
            return bool(self.window.winfo_exists())
        except tk.TclError:
            return False

    @property
    def running(self) -> bool:
        return self.bridge is not None and self.bridge.running

    def _recent(self) -> set[str]:
        return recently_scanned(self.connection, self.scanned.hours) if self.scanned.hours else set()

    # ------------------------------------------------------------------ table
    def reload_rows(self) -> None:
        """Re-read the saved job and redraw the whole table (only at start, end, stop or a batch)."""

        stored = load_rows(self.connection, self.scan_job_id) if self.scan_job_id else None
        self.rows = build_rows(
            self.plan.candidates,
            stored,
            last_scans=last_scans(self.connection),
            recent=self._recent(),
            running_run=self.run_job_id,
            deleted=deleted_usernames(self.connection),
        )
        self.redraw()

    def redraw(self) -> None:
        tree = self.tree
        marked = set(tree.selection())
        tree.delete(*tree.get_children())
        for index, row in enumerate(self.rows):
            iid = str(index)
            tree.insert("", tk.END, iid=iid, values=row_values(row, row.account_id in self.ticked),
                        tags=row_tags(row))
            if iid in marked:
                tree.selection_add(iid)
        self.resort()
        self.update_counts()

    def _update_row(self, index: int) -> None:
        row = self.rows[index]
        self.tree.item(str(index), values=row_values(row, row.account_id in self.ticked))

    def update_counts(self) -> None:
        counts = summary_counts(self.rows, self.ticked)
        self.ticked_text.set(t("chrome.ticked", ticked=counts["ticked"], cap=self.plan.account_limit,
                               total=counts["total"]))
        lines = []
        if self.favorites or self.plan.source_kind == "favorites":
            lines.append(t("chrome.favorites_source", count=len(self.plan.candidates)))
        job = load_scan_job(self.connection, self.scan_job_id) if self.scan_job_id else None
        head = t("chrome.table_head", total=counts["total"], processed=counts["processed"],
                 pending=counts["pending"], failed=counts["failed"], urls=counts["urls"])
        if job is not None:
            head = t("chrome.saved_job", job=job.job_id, state=t(f"chrome.state.{job.state}")) + " · " + head
        lines.append(head)
        remote = sum(c.remote for c in self.plan.candidates)
        if remote:
            lines.append(t("chrome.remote_state", count=remote))
        if self.plan.not_in_main:
            names = ", ".join(self.plan.not_in_main[:15]) + (" …" if len(self.plan.not_in_main) > 15 else "")
            lines.append(t("chrome.not_in_main", count=len(self.plan.not_in_main), names=names))
        if self.plan.skipped_no_files:
            names = ", ".join(self.plan.skipped_no_files[:15]) + (" …" if len(self.plan.skipped_no_files) > 15 else "")
            lines.append(t("chrome.skipped_short", count=len(self.plan.skipped_no_files), names=names))
        self.summary.set("\n".join(lines))
        busy = self.running or bool(self.sync_state["running"])
        can_start = counts["ticked"] > 0 and not busy
        self.start_button.state(["!disabled"] if can_start else ["disabled"])
        self.generate_button.state(["!disabled"] if can_start else ["disabled"])
        self.update_delete_button()

    # ------------------------------------------------------------ deleted accounts
    def deletion_targets(self) -> list[str]:
        return deletion_targets(self.rows, [int(i) for i in self.tree.selection()])

    def update_delete_button(self) -> None:
        names = self.deletion_targets()
        if not names:
            self.delete_button.pack_forget()
            return
        busy = self.running or bool(self.sync_state["running"])
        self.delete_button.configure(text=t("chrome.mark_deleted", count=len(names)))
        self.delete_button.state(["disabled"] if busy else ["!disabled"])
        self.delete_button.pack(side=tk.LEFT, padx=(12, 0))

    def mark_deleted(self) -> None:
        """The catalog «mark as deleted» flow (destination, preview, move) for the scanned accounts."""

        names = self.deletion_targets()
        if self.running or self.sync_state["running"] or not names:
            return
        if not self.app._mark_deleted_for(names, parent=self.window):
            return
        gone = deleted_usernames(self.connection)
        self.refresh_plan()  # deleted accounts are no longer candidates
        self.first_spin.configure(to=self.plan.account_limit)
        self.ticked &= {c.account_id for c in self.plan.candidates}
        self.reload_rows()
        self.refresh_options()
        self.show_stale()
        self.say(t("chrome.marked_deleted", count=sum(1 for n in names if n.casefold() in gone)), GOOD)

    def set_tick(self, row: TableRow, value: bool) -> bool:
        if not row.selectable or row.account_id is None:
            return False
        if value and row.account_id not in self.ticked and len(self.ticked) >= self.plan.account_limit:
            self.say(t("chrome.cap_reached", cap=self.plan.account_limit), WARN)
            return False
        if value:
            self.ticked.add(row.account_id)
        else:
            self.ticked.discard(row.account_id)
        return True

    def on_click(self, event: tk.Event) -> None:
        if self.running or self.tree.identify_region(event.x, event.y) != "cell":
            return
        if self.tree.identify_column(event.x) != "#1":
            return
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        row = self.rows[int(iid)]
        if self.set_tick(row, row.account_id not in self.ticked):
            self._update_row(int(iid))
            self.update_counts()

    # ------------------------------------------------- open in Chrome / remove (feat-gui-55)
    def on_double_click(self, event: tk.Event) -> None:
        if self.tree.identify_region(event.x, event.y) != "cell" or self.tree.identify_column(event.x) == "#1":
            return
        iid = self.tree.identify_row(event.y)
        if iid:
            self.open_in_chrome(self.rows[int(iid)].username)

    def open_in_chrome(self, username: str) -> None:
        if _open_chrome_tab(_instagram_profile_url(username)):
            self.say(t("chrome.opened_profile", username=username), INFO)
        else:
            self.say(t("chrome.open_profile_failed", username=username), BAD)

    def open_marked_in_chrome(self) -> None:
        for iid in self.tree.selection()[:10]:  # a few tabs at most
            self.open_in_chrome(self.rows[int(iid)].username)

    def on_right_click(self, event: tk.Event) -> None:
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        if iid not in self.tree.selection():
            self.tree.selection_set(iid)
        removable = bool(self.removable_targets()) and not self.running and not self.sync_state["running"]
        self.menu.entryconfigure(1, state="normal" if removable else "disabled")
        idle = not self.running and not self.sync_state["running"]
        self.menu.entryconfigure(2, state="normal" if idle and self._retry_indices() else "disabled")
        self.menu.tk_popup(event.x_root, event.y_root)

    def removable_targets(self) -> list[str]:
        return removable_usernames(self.rows, [int(i) for i in self.tree.selection()])

    def remove_from_scan(self) -> None:
        """Take the marked accounts (not scanned yet) out of this scan and out of «Scan mode»."""

        names = self.removable_targets()
        if not names or self.running or self.sync_state["running"]:
            return
        gone = {n.casefold() for n in names}
        removed_ids = {c.account_id for c in self.plan.candidates if c.username.casefold() in gone}
        self.plan.candidates = [c for c in self.plan.candidates if c.username.casefold() not in gone]
        self.ticked -= removed_ids
        self.account_ids = [i for i in self.account_ids if i not in removed_ids]
        if self.scan_job_id is not None:
            remove_pending_accounts(self.connection, self.scan_job_id, names)
        prepared = getattr(self.app, "scan_prepared", None)
        if prepared is not None:
            for name in names:
                prepared.discard(name)
            self.app._scan_mode_update_label()
        self.first_spin.configure(to=self.plan.account_limit)
        self.reload_rows()
        self.refresh_options()
        self._refresh_catalog()
        self.say(t("chrome.removed_from_scan", count=len(names)), GOOD)

    def _retry_indices(self) -> list[int]:
        return retry_targets(self.rows, [int(i) for i in self.tree.selection()])

    def retry_failed(self) -> None:
        """Scan again the marked failed accounts (all failed ones when none is marked) as a new run."""

        if self.running or self.sync_state["running"]:
            return
        indices = self._retry_indices()
        if not indices:
            self.say(t("chrome.retry_none"), WARN)
            return
        self.ticked = {self.rows[i].account_id for i in indices}
        self.redraw()
        self.refresh_options()
        self.start_bridge()

    def toggle_marked(self) -> None:
        marked = [int(i) for i in self.tree.selection()]
        if not marked or self.running:
            return
        value = not all(self.rows[i].account_id in self.ticked for i in marked)
        self.tick_indices(marked, value)

    def tick_marked(self, value: bool) -> None:
        if not self.running:
            self.tick_indices([int(i) for i in self.tree.selection()], value)

    def tick_indices(self, indices: list[int], value: bool) -> None:
        for index in indices:
            self.set_tick(self.rows[index], value)
            self._update_row(index)
        self.update_counts()

    def select_first(self) -> None:
        if self.running:
            return
        try:
            count = max(1, min(int(self.first_var.get()), self.plan.account_limit))
        except (tk.TclError, ValueError):
            count = self.plan.account_limit
        recent = self._recent() if self.skip_recent_var.get() else set()
        pending = [r for r in self.rows if r.selectable and not r.processed and r.account_id is not None]
        self.ticked = set()
        for row in pending:
            if row.username.casefold() in recent:
                continue
            self.ticked.add(row.account_id)
            if len(self.ticked) >= count:
                break
        self.redraw()

    def select_none(self) -> None:
        if not self.running:
            self.ticked = set()
            self.redraw()

    # ---------------------------------------------------------------- options
    def refresh_options(self, *_args: object) -> None:
        mode = self.speed_labels[self.speed_var.get()]
        chosen = [c.account_id for c in self.plan.candidates if c.account_id in self.ticked]
        self.plan.chosen = chosen
        self.plan.options = JobOptions(
            stories=self.stories_var.get(),
            mark_like=self.like_var.get(),
            recent_check=int(self.recent_var.get() or 0),
            max_accounts=max(1, len(chosen)),
            delay_between_accounts_s=self.profiles[mode].accounts_s,
            delay_between_steps_ms=self.profiles[mode].steps_ms,
            speed_mode=mode,
        ).clamped(self.plan.account_limit)
        info = self.profiles[mode].summary()
        if mode == "intense" and self.plan.options.mark_like:
            info += "\n" + t("chrome.speed_like_warn")
        self.speed_info.set(info)

    def set_controls(self, enabled: bool) -> None:
        state = ["!disabled"] if enabled else ["disabled"]
        for widget in (self.like_check, self.stories_check, self.first_button, self.first_spin,
                       self.skip_recent_check, self.tick_button, self.untick_button, self.none_button,
                       self.sync_button, self.retry_button, self.auto_check):
            widget.state(state)
        for combo in (self.recent_combo, self.speed_combo):
            combo.configure(state="readonly" if enabled else "disabled")
        self.update_counts()

    # ------------------------------------------------------------- scan job
    def ensure_scan_job(self) -> None:
        """Save the job the first time it goes out; later only the ticks and any new candidate."""

        self.refresh_options()
        if self.scan_job_id is None:
            self.scan_job_id = create_scan_job(self.connection, self.plan)
            self.window.title(t("chrome.title_saved", job=self.plan.job_id))
        else:
            add_candidates(self.connection, self.scan_job_id, self.plan.candidates)
            save_selection(self.connection, self.scan_job_id, list(self.plan.chosen or []))

    def _flag_check(self, parent: tk.Widget, label: str, setting: str) -> tk.BooleanVar:
        variable = tk.BooleanVar(value=launch.load_flag(self.connection, setting))
        ttk.Checkbutton(
            parent, text=t(label), variable=variable,
            command=lambda: launch.save_flag(self.connection, setting, variable.get()),
        ).pack(side=tk.LEFT, padx=(12, 0))
        return variable

    def open_and_connect(self, bridge: ScanBridge) -> None:
        """Open Chrome with the link code and warn if the script does not show up."""

        if not launch.open_scan_tab(bridge.link_code):
            self.say(t("chrome.auto_open_failed"), WARN)
            return
        self.say(t("chrome.auto_opening"), INFO)

        def check() -> None:
            if self.alive() and self.bridge is bridge and not self.connected:
                self.say(t("chrome.auto_not_connected", seconds=launch.CONNECT_WAIT_SECONDS), WARN)
                self.app._write_console(t("chrome.auto_not_connected", seconds=launch.CONNECT_WAIT_SECONDS) + "\n")

        self.window.after(CONNECT_WAIT_MS, check)

    def start_bridge(self) -> None:
        if self.running:
            return
        other = getattr(self.app, "_chrome_bridge", None)
        if other is not None and other.running:
            self.say(t("chrome.bridge_busy"), BAD)
            return
        if not self.ticked:
            self.say(t("chrome.nothing_ticked"), WARN)
            return
        try:
            self.ensure_scan_job()
            run_job_id = start_run(self.connection, self.scan_job_id, self.plan, mode="bridge")
            path, _text = save_job_file(self.plan, self.connection, self.app._chrome_scan_jobs_dir())
            bridge = ScanBridge(self.plan.to_dict(self.connection)).start()
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.say(t("chrome.start_failed", error=str(exc)), BAD)
            return
        self.bridge = bridge
        self.app._chrome_bridge = bridge
        self.run_job_id = run_job_id
        self.auto_run = bool(self.auto_var.get())
        self.run_sent = {c.username.casefold() for c in self.plan.selected}
        total = len(self.plan.selected)
        self.app._write_console(t("chrome.bridge_log", job=run_job_id, port=bridge.port, path=str(path)) + "\n")
        self.code_entry.configure(state="normal")
        self.code_entry.delete(0, tk.END)
        self.code_entry.insert(0, bridge.link_code)
        self.code_entry.configure(state="readonly")
        self.code_row.grid()
        self.run_bar.configure(maximum=max(1, total), value=0)
        self.run_bar.grid()
        self.disconnect_button.pack(side=tk.RIGHT, padx=(0, 6), before=self.generate_button)
        self.close_button.state(["disabled"])
        self.set_controls(False)
        self.reload_rows()
        self.say(t("chrome.bridge_waiting", total=total) + "\n" + t("chrome.bridge_hint"), INFO)
        self.detail.set("")
        self.connected = False
        if self.connect_var.get():
            self.open_and_connect(bridge)
        self.window.after(POLL_MS, self.poll)

    def generate(self) -> None:
        """Copy the job to the clipboard (manual paste in Chrome); the result comes back by «Importar»."""

        if self.running or not self.ticked:
            return
        try:
            self.ensure_scan_job()
            run_job_id = start_run(self.connection, self.scan_job_id, self.plan, mode="clipboard")
            path, text = save_job_file(self.plan, self.connection, self.app._chrome_scan_jobs_dir())
        except (OSError, sqlite3.Error) as exc:
            self.say(t("chrome.start_failed", error=str(exc)), BAD)
            return
        self.app.root.clipboard_clear()
        self.app.root.clipboard_append(text)
        self.app._write_console(t("chrome.generated_log", job=run_job_id, path=str(path)) + "\n")
        options = self.plan.options
        self.run_job_id = run_job_id
        self.reload_rows()
        self.say(
            t(
                "chrome.generated",
                count=len(self.plan.selected),
                cap=self.plan.account_limit,
                like=t("chrome.yes") if options.mark_like else t("chrome.no"),
                stories=t("chrome.yes") if options.stories else t("chrome.no"),
                path=str(path),
            ),
            GOOD,
        )

    def copy_code(self) -> None:
        if self.bridge is not None:
            self.app.root.clipboard_clear()
            self.app.root.clipboard_append(self.bridge.link_code)
            self.detail.set(t("chrome.code_copied"))

    # ------------------------------------------------------------------ bridge
    def poll(self) -> None:
        bridge = self.bridge
        if bridge is None or not self.alive():
            return
        try:
            while True:
                event = bridge.events.get_nowait()
                self.last_event_at = datetime.now()
                if event.kind == EVENT_CONNECTED:
                    self.connected = True
                    self.say(t("chrome.bridge_connected"), INFO)
                elif event.kind == EVENT_PROGRESS:
                    self.on_progress(event.data)
                elif event.kind == EVENT_RESULT:
                    self.end_bridge()
                    self.on_result(event.raw)
                    return
                elif event.kind in (EVENT_STOPPED, EVENT_EXPIRED):
                    self.end_bridge(aborted=event.kind)
                    self.say(t(f"chrome.bridge_ended.{event.kind}"), WARN)
                    return
        except queue.Empty:
            pass
        self.window.after(POLL_MS, self.poll)

    def on_progress(self, data: dict) -> None:
        index, total = data.get("index", "?"), data.get("total", len(self.plan.selected))
        if isinstance(index, int):
            self.run_bar.configure(value=index)
        status = data.get("status") or ""
        self.say(t("chrome.bridge_progress", index=index, total=total, username=data.get("username", ""))
                 + (f" · {status}" if status else ""), INFO)
        self.detail.set(t("chrome.bridge_detail", urls=data.get("urls_total", 0),
                          stories=data.get("stories_total", 0), last=data.get("last_url", "") or "—"))
        raw = data.get("account")
        if isinstance(raw, dict) and self.run_job_id:
            try:  # stored now, drawn at the end: the table does not move on every account
                record_account(self.connection, self.run_job_id, parse_account(raw))
            except (ResultError, ValueError, TypeError, sqlite3.Error):
                pass

    def end_bridge(self, aborted: str | None = None) -> None:
        """The bridge is over (result, Chrome gone, closed from here): unlock the window."""

        bridge = self.bridge
        if bridge is not None:
            bridge.stop(notify=False)
        if getattr(self.app, "_chrome_bridge", None) is bridge:
            self.app._chrome_bridge = None
        self.bridge = None
        if aborted:
            self.auto_run = False
        if aborted and self.run_job_id:
            finish_run(self.connection, self.run_job_id, aborted)
            self.app._write_console(t("chrome.bridge_closed_log", reason=aborted) + "\n")
            self.run_job_id = ""
            self.reload_rows()
        self.code_row.grid_remove()
        self.disconnect_button.pack_forget()
        self.close_button.state(["!disabled"])
        self.set_controls(True)

    def disconnect(self) -> None:
        if self.running:
            self.stopped_here = True
            self.end_bridge(aborted="gui_stop")
            self.say(t("chrome.disconnected"), WARN)

    def on_result(self, raw: str) -> None:
        """Final (or partial, 🛑 in Chrome) result: store it, redraw, show the summary, maybe save."""

        try:
            scan = parse_result(raw, jobs_directory=self.app._chrome_scan_jobs_dir())
        except ResultError as exc:
            self.auto_run = False
            self.say(t("chrome.invalid", error=str(exc)), BAD)
            return
        try:
            record_result(self.connection, scan)
        except sqlite3.Error as exc:
            self.auto_run = False
            self.say(t("chrome.start_failed", error=str(exc)), BAD)
            return
        self.run_job_id = ""
        downloaded.auto_downloaded(self.connection)  # what another instance did since the app was opened
        self.app._write_console(t("chrome.result_log", job=scan.job_id, accounts=len(scan.accounts),
                                  aborted=scan.aborted or "-") + "\n")
        self.app._chrome_sweep_discarded([a.username for a in scan.accounts])
        # feat-uc4-14: a worker sends the stories of this scan, also when no batch will carry them
        getattr(self.app, "_auto_publish_after_run", lambda _ids: None)([])
        self.reload_rows()
        self.run_bar.grid_remove()
        self._refresh_catalog()
        counts = summary_counts(self.rows, self.ticked)
        lines = [t("chrome.stopped_summary", reason=scan.aborted) if scan.aborted else t("chrome.finished_summary")]
        lines.append(t("chrome.result_counts", processed=counts["processed"], failed=counts["failed"],
                       urls=counts["urls"], pending=counts["pending"]))
        if scan.aborted:
            lines.append(t("chrome.resume_hint"))
        missing = deletion_targets(self.rows, [])
        if missing:
            lines.append(t("chrome.not_found_hint", count=len(missing)))
        self.say("\n".join(lines), WARN if scan.aborted else GOOD)
        self.detail.set("")
        self._show_batch_section_if_needed()
        if self.auto_run:
            self.auto_run = False
            self.auto_continue(scan.aborted, counts["urls"])
            return
        if counts["urls"] and not self.confirm_var.get():
            self.create_batch()

    # ------------------------------------------------------------- result from outside (feat-gui-62)
    def apply_scan_result(self, result: dict, *, auto: bool = False, mode: str = "feed") -> None:
        """Register a run for the accounts of an ``ig-scan-result/1`` made elsewhere (the «Para ti» feed)
        and process it exactly like a result that came by the bridge: table, batch section, automatic flow."""

        usernames = {str(a.get("username", "")).casefold() for a in result.get("accounts", [])}
        self.ticked = {c.account_id for c in self.plan.candidates if c.username.casefold() in usernames}
        self.ensure_scan_job()
        run_job_id = start_run(self.connection, self.scan_job_id, self.plan, mode=mode)
        save_job_file(self.plan, self.connection, self.app._chrome_scan_jobs_dir())  # parse_result needs the file
        self.run_job_id = run_job_id
        self.run_sent = {c.username.casefold() for c in self.plan.selected}
        self.auto_run = bool(auto)
        self.auto_var.set(bool(auto))
        self.reload_rows()
        self.on_result(json.dumps({**result, "job_id": run_job_id}))

    # ------------------------------------------------------------- automatic flow (feat-gui-58)
    def auto_stop(self, key: str, **params: object) -> None:
        self.outcome = t("chrome.auto_stop", reason=t(key, **params))
        self.say(self.outcome, BAD)

    def auto_continue(self, aborted: str | None, new_urls: int) -> None:
        """After the scan: every account OK -> new batch -> run it. Any problem stops the flow,
        except accounts that failed when the user asked to go on without them (feat-gui-76)."""

        if aborted:
            self.scan_aborted = aborted
            return self.auto_stop("chrome.auto_stop_aborted", reason=aborted)
        failed = auto_flow_failures(self.rows, self.run_sent)
        if failed:
            names = ", ".join(r.username for r in failed[:8]) + (" …" if len(failed) > 8 else "")
            if not self.skip_failed_var.get():
                return self.auto_stop("chrome.auto_stop_failed", count=len(failed), names=names)
            detail = ", ".join(f"@{r.username} ({r.status})" for r in failed)
            self.app._write_console(t("chrome.auto_skipped_failed", count=len(failed), names=detail) + "\n")
        if not new_urls:
            return self.auto_stop("chrome.auto_stop_nothing")
        self.target_var.set("new")
        self._refresh_target()
        if not self.name_var.get().strip():
            return self.auto_stop("chrome.auto_stop_name")
        if not self.create_batch():
            return self.auto_stop("chrome.auto_stop_batch", error=self.status.get())
        runner = getattr(self.app, "process_runner", None)
        if runner is not None and runner.is_running():
            return self.auto_stop("chrome.open_busy")
        batch_id, name = self.batch_id, self._batch_name()
        try:
            self.app._load_persisted_draft(batch_id, load_batch_draft(self.connection, batch_id))
        except (ValueError, sqlite3.Error) as exc:
            return self.auto_stop("chrome.auto_stop_batch", error=str(exc))
        self.outcome = t("chrome.auto_running_log", name=name)
        self.app._write_console(self.outcome + "\n")
        self.on_close()
        self.app._start_batch(batch_id)

    # ------------------------------------------------------------------- batch
    def _show_batch_section_if_needed(self) -> None:
        if not self.scan_job_id or not any(r.status == "OK" for r in self.rows):
            return
        if not self.name_var.get().strip():
            job = load_scan_job(self.connection, self.scan_job_id)
            existing = {str(r[0]) for r in self.connection.execute("SELECT name FROM batches")}
            info = {"created_at": job.created_at if job else "",
                    "source": {"kind": job.source_kind if job else "", "path": job.source_path if job else ""}}
            self.name_var.set(suggest_batch_name(info, job.job_id if job else "", existing))
        self.reload_targets()
        self.batch_box.grid()
        self._show_elsewhere()

    def _show_elsewhere(self) -> None:
        count = sum(a.elsewhere for a in plan_import(self.connection, stored_scan(self.connection, self.scan_job_id)).accounts)
        if count:
            self.elsewhere_check.configure(text=t("chrome.elsewhere_include", count=count))
            self.elsewhere_check.pack(anchor="w", pady=(4, 0))

    # feat-gui-57: add to a saved batch that never ran instead of creating one
    def reload_targets(self) -> None:
        targets = list_appendable_batches(self.connection)
        self.target_ids = {f"{name}  (#{batch_id})": batch_id for batch_id, name in targets}
        labels = list(self.target_ids)
        self.target_combo.configure(values=labels)
        if self.target_choice.get() not in self.target_ids:
            self.target_choice.set(labels[0] if labels else t("chrome.target_none"))
        if not labels:
            self.target_var.set("new")
        self.target_radio.state(["!disabled"] if labels else ["disabled"])
        self._refresh_target()

    def _refresh_target(self) -> None:
        existing = self.target_var.get() == "existing"
        self.target_combo.configure(state="readonly" if existing else "disabled")
        self.name_entry.configure(state="disabled" if existing else "normal")
        self.create_button.configure(text=t("chrome.add") if existing else t("chrome.create"))

    def _target_batch_id(self) -> int | None:
        if self.target_var.get() != "existing":
            return None
        return self.target_ids.get(self.target_choice.get())

    def create_batch(self) -> bool:
        """A batch with the scanned accounts not yet in a batch (also after a stop: what was scanned)."""

        if self.scan_job_id is None:
            return False
        target_id = self._target_batch_id()
        if self.target_var.get() == "existing" and target_id is None:
            self.say(t("chrome.target_pick"), WARN)
            return False
        name = self.name_var.get().strip()
        if target_id is None and not name:
            self.say(t("chrome.name_required"), WARN)
            return False
        scan = stored_scan(self.connection, self.scan_job_id)
        plan = plan_import(self.connection, scan, include_elsewhere=self.elsewhere_var.get())
        draft = build_draft(plan, name, date.today().isoformat())
        if not draft.accounts:
            self.say(t("chrome.nothing_new"), WARN)
            return False
        try:
            if target_id is None:
                batch_id = create_empty_draft_batch(self.connection, name)
            else:
                if target_id not in {i for i, _n in list_appendable_batches(self.connection)}:
                    self.reload_targets()
                    self.say(t("chrome.target_gone"), BAD)
                    return False
                batch_id = target_id
                existing = load_batch_draft(self.connection, batch_id)
                name = existing.batch_name
                draft = append_accounts(existing, draft.accounts)
            save_batch_draft(draft, self.connection, settings=self.app.settings, batch_id=batch_id)
        except (BatchManageError, BatchDraftValidationError, sqlite3.Error, ValueError) as exc:
            self.say(t("chrome.batch_failed", error=str(exc)), BAD)
            return False
        chrome = record_chrome_downloads(
            self.connection, batch_id, plan, getattr(self.app.settings, "working_folder", None)
        )
        owners = 0
        if self.owners_var.get():
            owners = save_owner_ids(self.connection, plan)
        added = [item.result.username for item in plan.importable if item.urls]
        mark_batch(self.connection, self.scan_job_id, added, batch_id, name)
        self.batch_id = batch_id
        self.app._scan_mode_register_batch(batch_id)  # feat-gui-52
        adding = target_id is not None
        self.app._write_console(t("chrome.added_log" if adding else "chrome.created_log", name=name,
                                  accounts=len(added), urls=plan.total_urls) + "\n")
        self.reload_rows()
        self._refresh_catalog()
        lines = [t("chrome.added_inline" if adding else "chrome.created_inline", name=name,
                   accounts=len(added) if adding else len(draft.accounts), urls=plan.total_urls)]
        if chrome.completed:
            lines.append(t("chrome.private_done", count=chrome.completed))
        if chrome.missing:
            lines.append(t("chrome.private_missing", count=len(chrome.missing)))
        if owners:
            lines.append(t("chrome.owners_saved", count=owners))
        if any(i.result.status == "OWNER_MISMATCH" for i in plan.rejected) or any(
            r.status == "OWNER_MISMATCH" for r in self.rows
        ):
            lines.append(t("chrome.owner_mismatch_hint"))
        self.say("\n".join(lines), GOOD)
        self.name_var.set("")
        self.reload_targets()
        self.open_button.state(["!disabled"])
        return True

    def open_batch(self) -> None:
        if self.batch_id is None:
            return
        runner = getattr(self.app, "process_runner", None)
        if runner is not None and runner.is_running():
            self.say(t("chrome.open_busy"), WARN)
            return
        self.app._load_persisted_draft(self.batch_id, load_batch_draft(self.connection, self.batch_id))
        self.app._write_console(t("chrome.opened", name=self._batch_name()) + "\n")
        self.on_close()  # feat-gui-57: «Abrir lote» loads the batch and closes the window

    def _batch_name(self) -> str:
        row = self.connection.execute("SELECT name FROM batches WHERE id = ?", (self.batch_id,)).fetchone()
        return str(row[0]) if row else ""

    def _refresh_catalog(self) -> None:
        try:
            self.app._refresh_catalog()
        except Exception:  # noqa: BLE001 - the catalog colours are cosmetic here
            pass

    # -------------------------------------------------------------- stale sync
    def show_stale(self) -> None:
        lines = []
        if self.plan.stale:
            lines.append(t("chrome.stale", count=len(self.plan.stale), days=STALE_INDEX_DAYS))
        if self.plan.stale_remote:
            lines.append(t("chrome.stale_remote", count=len(self.plan.stale_remote), days=STALE_INDEX_DAYS))
        if lines:
            self.stale_text.set("\n".join(lines))
            self.stale_label.pack(anchor="w")
        else:
            self.stale_label.pack_forget()
        if self.plan.stale:
            self.sync_row.pack(anchor="w", pady=(2, 0))
        else:
            self.sync_row.pack_forget()

    def show_sync_outcome(self, outcome: SyncOutcome) -> None:
        text, colour = self.app._chrome_sync_outcome_text(outcome)
        self.sync_status.set(text)
        self.sync_label.configure(foreground=colour)
        self.sync_label.pack(anchor="w", pady=(4, 0))

    def start_sync(self) -> None:
        ids = stale_account_ids(self.plan)
        if not ids or self.sync_state["running"] or self.running:
            return
        blocked = self.app._chrome_sync_blocker()
        if blocked:
            self.show_sync_outcome(SyncOutcome(status=FAILED, requested=len(ids), reason=blocked))
            return
        cancel = threading.Event()
        self.sync_state.update(running=True, cancel=cancel)
        self.app._scan_running = True  # other syncs wait while this one runs
        events: queue.Queue = queue.Queue()
        gui_db = Path(self.app.settings.sqlite_gui_db_path)
        self.sync_bar.configure(maximum=len(ids), value=0)
        self.sync_bar.pack(side=tk.LEFT, padx=(8, 0))
        self.sync_stop.pack(side=tk.LEFT, padx=(6, 0))
        self.sync_stop.state(["!disabled"])
        self.sync_status.set(t("chrome.sync_running", count=len(ids), done=0))
        self.sync_label.configure(foreground=INFO)
        self.sync_label.pack(anchor="w", pady=(4, 0))
        self.set_controls(False)
        self.app._write_console(t("chrome.sync_log_start", count=len(ids)) + "\n")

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
                        self.sync_bar.configure(value=payload)
                        self.sync_status.set(t("chrome.sync_running", count=len(ids), done=payload))
                        continue
                    if kind == "error":
                        outcome = outcome_from_error(payload, len(ids))
                    else:
                        self.refresh_plan()
                        outcome = outcome_from_report(payload, len(ids), self.plan)
                        try:
                            self.app._reload_catalog()
                        except Exception:  # noqa: BLE001 - the catalog refresh is cosmetic here
                            pass
                    self.app._write_console(t("chrome.sync_log_end", status=outcome.status, checked=outcome.checked,
                                              count=len(ids), error=outcome.message or "-") + "\n")
                    self.app._scan_running = False
                    if self.alive():
                        self.finish_sync(outcome)
                    return
            except queue.Empty:
                pass
            except tk.TclError:
                self.app._scan_running = False
                return
            self.window.after(200, poll)

        threading.Thread(target=work, name="chrome-stale-sync", daemon=True).start()
        self.window.after(200, poll)

    def refresh_plan(self) -> None:
        kind, path, job_id = self.plan.source_kind, self.plan.source_path, self.plan.job_id
        refresh_plan(self.connection, self.plan, folder_ids=self.folder_ids, account_ids=self.account_ids,
                     favorites=self.favorites)
        self.plan.source_kind, self.plan.source_path, self.plan.job_id = kind, path, job_id

    def finish_sync(self, outcome: SyncOutcome) -> None:
        self.sync_state["running"] = False
        self.sync_bar.pack_forget()
        self.sync_stop.pack_forget()
        self.first_spin.configure(to=self.plan.account_limit)
        valid = {c.account_id for c in self.plan.candidates}
        self.ticked &= valid
        self.set_controls(True)
        self.reload_rows()
        self.refresh_options()
        self.show_stale()
        self.show_sync_outcome(outcome)

    def stop_sync(self) -> None:
        cancel = self.sync_state.get("cancel")
        if isinstance(cancel, threading.Event):
            cancel.set()
            self.sync_stop.state(["disabled"])

    # ------------------------------------------------------------------- close
    def on_close(self) -> None:
        if self.running or self.sync_state["running"]:
            self.window.bell()
            self.say(t("chrome.close_busy"), WARN)
            return
        if self.scan_job_id is not None:
            try:
                save_selection(self.connection, self.scan_job_id, [c.account_id for c in self.plan.candidates
                                                                    if c.account_id in self.ticked])
            except sqlite3.Error:
                pass
        if getattr(self.app, "_chrome_scan_window", None) is self:
            self.app._chrome_scan_window = None
        self.window.destroy()

    def focus(self) -> None:
        self.window.deiconify()
        self.window.lift()
        self.window.focus_set()
