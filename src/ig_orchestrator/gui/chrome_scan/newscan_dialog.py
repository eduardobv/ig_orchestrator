"""«Escaneo de cuentas nuevas»: scan and verification window (feat-gui-68, phase 3 of the new-accounts spike).

Opened from «Posibles cuentas a seguir» with the ticked accounts. Starts the local bridge with an
``ig-newscan-job/1``, follows the progress (each account is saved as it arrives) and shows one row per account
with what the script read — owner id, first post date, path, posts / reels / highlights — and what is missing
(``verify_account``). An account with something missing or a status other than OK is not selectable; owner id,
date and path can be typed by hand. With the ticked complete accounts it makes the batch (feat-gui-69).

The logic lives in ``ig_orchestrator.chrome_scan.newaccounts`` (no Tk); this file only draws and reacts.
"""

from __future__ import annotations

import queue
import sqlite3
import tkinter as tk
from datetime import date
from tkinter import ttk
from tkinter.simpledialog import askstring
from typing import Any

from ig_orchestrator.chrome_scan.bridge import (
    EVENT_CONNECTED,
    EVENT_EXPIRED,
    EVENT_PROGRESS,
    EVENT_RESULT,
    EVENT_STOPPED,
    ScanBridge,
)
from ig_orchestrator.chrome_scan.job import jobs_dir
from ig_orchestrator.chrome_scan.newaccounts import (
    MAX_PAGES_LIMIT,
    NewScanError,
    NewScanOptions,
    NewScanPlan,
    NewScanResultError,
    ScanRow,
    apply_account,
    build_newscan_draft,
    create_newscan_run,
    edit_first_post_date,
    edit_owner_id,
    edit_path,
    parse_newscan_account,
    parse_newscan_result,
    pending_usernames,
    plan_for_rows,
    record_newscan_account,
    record_newscan_result,
    rows_from_plan,
    save_newscan_job_file,
    suggest_newscan_batch_name,
    summary_counts,
)
from ig_orchestrator.chrome_scan.feed import mark_candidates_batched
from ig_orchestrator.gui.batches.manage import BatchManageError, create_empty_draft_batch
from ig_orchestrator.gui.batches.resume import load_batch_draft
from ig_orchestrator.gui.draft.service import BatchDraftValidationError, save_batch_draft
from ig_orchestrator.chrome_scan.speed import MODES, load_default_mode, load_profiles
from ig_orchestrator.gui.chrome_scan.table import TICK_NONE, TICK_OFF, TICK_ON
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import _instagram_profile_url, _open_chrome_tab
from ig_orchestrator.gui.shared.treeview_sort import bind_treeview_sort

POLL_MS = 500
COLUMNS = ("tick", "username", "owner_id", "first_post", "path", "posts", "reels", "highlights", "status", "reason")
WIDTHS = {"tick": 34, "username": 140, "owner_id": 100, "first_post": 90, "path": 210, "posts": 60, "reels": 60,
          "highlights": 80, "status": 130, "reason": 320}
CENTERED = ("tick", "posts", "reels", "highlights")
INFO = "#333333"
GOOD = "#1b7f3b"
WARN = "#a15c00"
BAD = "#b3261e"


def problem_text(code: str) -> str:
    """Words for a ``verify_account`` code (``status:NOT_FOUND``, ``owner_id:<message>``, ``no_urls``…)."""

    base, _, detail = code.partition(":")
    if base == "status":
        return t("ns.problem.status", status=t(f"ns.status.{detail}"))
    if base == "owner_id" and detail:
        return t("ns.problem.owner_id_bad", detail=detail)
    return t(f"ns.problem.{base}")


def row_values(row: ScanRow, ticked: bool = False) -> tuple[str, ...]:  # noqa: C901
    account = row.account()
    if account is None:
        return (TICK_NONE, row.username, "", "", row.path, "", "", "", t("ns.status.PENDING"), t("ns.problem.pending"))
    problems = row.problems
    if row.batch_name:
        reason = t("ns.in_batch", name=row.batch_name)
    else:
        reason = "; ".join(problem_text(p) for p in problems)
    return (
        (TICK_ON if ticked else TICK_OFF) if row.selectable else TICK_NONE,
        row.username,
        account.owner_id,
        account.first_post_date,
        row.path,
        str(len(account.posts)),
        str(len(account.reels)),
        str(len(account.highlights)),
        t(f"ns.status.{account.status}"),
        reason,
    )


def row_tag(row: ScanRow) -> str:
    if row.result is None:
        return "pending"
    if row.batch_name:
        return "batched"
    return "bad" if row.problems else "good"


class NewScanDialog:
    """The window. ``app`` is the ``InstagramOrchestratorApp``; ``plan`` the plan of the ticked accounts."""

    def __init__(self, app: Any, plan: NewScanPlan) -> None:
        self.app = app
        self.connection = app.connection
        self.bridge: ScanBridge | None = None
        self.profiles = load_profiles(self.connection)
        self.default_path = plan.default_path
        self.rows: list[ScanRow] = rows_from_plan(plan)
        self.ticked: set[str] = set()  # usernames (casefold) of complete rows chosen for the batch
        self.run_job_id = ""
        self.batch_id: int | None = None  # last batch made from this window
        self._build(plan)
        self.refresh()

    # ------------------------------------------------------------------ build
    def _build(self, plan: NewScanPlan) -> None:
        window = self.window = tk.Toplevel(self.app.root)
        window.title(t("ns.title"))
        window.transient(self.app.root)
        window.geometry("1080x560")
        window.minsize(820, 400)
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(4, weight=1)

        ttk.Label(frame, text=t("ns.intro"), justify=tk.LEFT, wraplength=1020).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        box = ttk.LabelFrame(frame, text=t("ns.options"), padding=8)
        box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.inputs: list[ttk.Widget] = []
        ttk.Label(box, text=t("ns.path_all")).grid(row=0, column=0, sticky="w")
        self.path_var = tk.StringVar(value=plan.default_path)
        path_entry = ttk.Entry(box, textvariable=self.path_var, width=48)
        path_entry.grid(row=0, column=1, sticky="w", padx=6)
        apply_button = ttk.Button(box, text=t("ns.path_apply"), command=self.apply_path_to_all)
        apply_button.grid(row=0, column=2, sticky="w")
        self.inputs += [path_entry, apply_button]
        self.speed_labels = {t(f"chrome.speed.{mode}"): mode for mode in MODES}
        self.speed_var = tk.StringVar(value=t(f"chrome.speed.{plan.options.speed_mode if plan.options.speed_mode in MODES else load_default_mode(self.connection)}"))
        ttk.Label(box, text=t("chrome.speed")).grid(row=1, column=0, sticky="w", pady=(6, 0))
        speed = ttk.Combobox(box, values=list(self.speed_labels), textvariable=self.speed_var, width=12, state="readonly")
        speed.grid(row=1, column=1, sticky="w", padx=6, pady=(6, 0))
        self.inputs.append(speed)
        ttk.Label(box, text=t("ns.max_pages")).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.pages_var = tk.StringVar(value=str(plan.options.max_pages))
        pages = ttk.Spinbox(box, from_=1, to=MAX_PAGES_LIMIT, width=7, textvariable=self.pages_var)
        pages.grid(row=2, column=1, sticky="w", padx=6, pady=(6, 0))
        self.inputs.append(pages)
        ttk.Label(box, text=t("ns.max_pages_hint"), foreground="#555").grid(row=2, column=2, sticky="w", pady=(6, 0))

        self.code_row = ttk.Frame(frame)
        self.code_row.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Label(self.code_row, text=t("chrome.bridge_code")).pack(side=tk.LEFT)
        self.code_entry = ttk.Entry(self.code_row, width=40)
        self.code_entry.pack(side=tk.LEFT, padx=6)
        ttk.Button(self.code_row, text=t("chrome.bridge_copy"), command=self.copy_code).pack(side=tk.LEFT)
        self.code_row.grid_remove()

        self.status = tk.StringVar()
        self.status_label = tk.Label(frame, textvariable=self.status, justify=tk.LEFT, anchor="w", wraplength=1020)
        self.status_label.grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 4))

        tree = self.tree = ttk.Treeview(frame, columns=COLUMNS, show="headings", selectmode="extended")
        for column in COLUMNS:
            tree.heading(column, text=t(f"ns.col.{column}"))
            tree.column(column, width=WIDTHS[column], anchor="center" if column in CENTERED else "w",
                        stretch=column == "reason")
        tree.tag_configure("good", foreground=GOOD)
        tree.tag_configure("bad", foreground=BAD)
        tree.tag_configure("pending", foreground="#7a7a7a")
        tree.tag_configure("batched", foreground="#1565c0")
        tree.grid(row=4, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
        scroll.grid(row=4, column=1, sticky="ns")
        tree.configure(yscrollcommand=scroll.set)
        tree.bind("<Button-1>", self.on_click)
        tree.bind("<Double-Button-1>", self.on_double_click)
        tree.bind("<Button-3>", self.on_right_click)
        tree.bind("<<TreeviewSelect>>", lambda _e: self.update_buttons())
        self.resort = bind_treeview_sort(tree, COLUMNS, title_for=lambda c: t(f"ns.col.{c}"))
        self.menu = tk.Menu(window, tearoff=False)
        self.menu.add_command(label=t("cand.open"), command=self.open_selected)
        self.menu.add_separator()
        self.menu.add_command(label=t("ns.edit_path"), command=self.prompt_path)
        self.menu.add_command(label=t("ns.edit_owner"), command=self.prompt_owner_id)
        self.menu.add_command(label=t("ns.edit_date"), command=self.prompt_date)
        self.menu.add_separator()
        self.menu.add_command(label=t("ns.rescan"), command=self.rescan_selected)
        self.menu.add_command(label=t("ns.remove"), command=self.remove_selected)

        self.summary = tk.StringVar()
        ttk.Label(frame, textvariable=self.summary, font=("Segoe UI", 9, "bold")).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(6, 0)
        )
        bottom = ttk.Frame(frame)
        bottom.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self.close_button = ttk.Button(bottom, text=t("chrome.close"), command=self.on_close)
        self.close_button.pack(side=tk.RIGHT)
        self.stop_button = ttk.Button(bottom, text=t("chrome.bridge_stop"), command=self.disconnect)
        self.start_button = ttk.Button(bottom, text=t("ns.start"), command=self.start_bridge)
        self.start_button.pack(side=tk.RIGHT, padx=(0, 6))
        self.open_button = ttk.Button(bottom, text=t("cand.open"), command=self.open_selected)
        self.open_button.pack(side=tk.LEFT)
        batch_row = ttk.Frame(frame)
        batch_row.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Label(batch_row, text=t("ns.batch_name")).pack(side=tk.LEFT)
        self.name_var = tk.StringVar(value=self.suggested_name())
        self.name_entry = ttk.Entry(batch_row, textvariable=self.name_var, width=34)
        self.name_entry.pack(side=tk.LEFT, padx=6)
        self.batch_button = ttk.Button(batch_row, text=t("ns.create_batch"), command=self.create_batch)
        self.batch_button.pack(side=tk.LEFT)
        self.open_batch_button = ttk.Button(batch_row, text=t("chrome.open_batch"), command=self.open_batch)
        self.open_batch_button.pack(side=tk.LEFT, padx=(6, 0))
        self.open_batch_button.state(["disabled"])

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

    def focus(self) -> None:
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()

    def set_inputs(self, enabled: bool) -> None:
        for widget in self.inputs:
            if isinstance(widget, ttk.Combobox):
                widget.configure(state="readonly" if enabled else "disabled")
            else:
                widget.state(["!disabled"] if enabled else ["disabled"])

    def row_at(self, iid: str) -> ScanRow:
        return self.rows[int(iid)]

    def selected_rows(self) -> list[ScanRow]:
        return [self.row_at(iid) for iid in self.tree.selection()]

    def refresh(self) -> None:
        """Redraw the table (the selection is kept by position) and the summary line."""

        chosen = set(self.tree.selection())
        self.tree.delete(*self.tree.get_children())
        for index, row in enumerate(self.rows):
            if not row.selectable:
                self.ticked.discard(row.username.casefold())
            self.tree.insert("", tk.END, iid=str(index), values=row_values(row, row.username.casefold() in self.ticked),
                             tags=(row_tag(row),))
        for iid in chosen & set(self.tree.get_children()):
            self.tree.selection_add(iid)
        self.resort()
        complete, problems, pending = summary_counts(self.rows)
        self.summary.set(t("ns.summary", complete=complete, problems=problems, pending=pending))
        self.update_buttons()

    def update_buttons(self) -> None:
        self.batch_button.state(["!disabled"] if self.ticked and not self.running else ["disabled"])
        self.open_button.state(["!disabled"] if self.tree.selection() else ["disabled"])
        if not self.running:
            self.start_button.state(["!disabled"] if pending_usernames(self.rows) else ["disabled"])

    # ------------------------------------------------------------ check boxes
    def toggle_tick(self, index: int) -> None:
        row = self.rows[index]
        if row.batch_name:
            self.say(t("ns.already_in_batch", account=row.username, name=row.batch_name), WARN)
            return
        if not row.complete:
            self.say(t("ns.cannot_tick", account=row.username), WARN)
            return
        self.ticked.symmetric_difference_update({row.username.casefold()})
        self.refresh()

    def on_click(self, event: tk.Event) -> str | None:
        iid = self.tree.identify_row(event.y)
        if iid and self.tree.identify_region(event.x, event.y) == "cell" and self.tree.identify_column(event.x) == "#1":
            self.toggle_tick(int(iid))
            return "break"
        return None

    # ----------------------------------------------------------- editing rows
    def apply_path_to_all(self) -> None:
        path = self.path_var.get().strip()
        if not path:
            self.say(t("ns.path_empty"), WARN)
            return
        self.default_path = path
        for row in self.rows:
            edit_path(row, path, path)
        self.refresh()
        self.say(t("ns.path_applied", path=path), GOOD)

    def _ask(self, title_key: str, initial: str) -> str | None:
        return askstring(t(title_key), t(f"{title_key}_prompt"), initialvalue=initial, parent=self.window)

    def set_path(self, rows: list[ScanRow], text: str) -> None:
        for row in rows:
            edit_path(row, text, self.default_path)
        self.refresh()

    def set_owner_id(self, row: ScanRow, text: str) -> bool:
        try:
            edit_owner_id(row, text)
        except NewScanError as exc:
            self.say(str(exc), BAD)
            return False
        self._after_edit(row)
        return True

    def set_first_post_date(self, row: ScanRow, text: str) -> bool:
        try:
            edit_first_post_date(row, text)
        except NewScanError as exc:
            self.say(str(exc), BAD)
            return False
        self._after_edit(row)
        return True

    def _after_edit(self, row: ScanRow) -> None:
        if row.selectable:  # a row completed by hand is ticked like one that arrived complete
            self.ticked.add(row.username.casefold())
        self.refresh()

    def prompt_path(self) -> None:
        rows = self.selected_rows()
        if rows:
            text = self._ask("ns.edit_path", rows[0].path)
            if text is not None:
                self.set_path(rows, text)

    def prompt_owner_id(self) -> None:
        rows = [r for r in self.selected_rows() if r.result is not None][:1]
        if rows:
            text = self._ask("ns.edit_owner", rows[0].result.owner_id)
            if text is not None:
                self.set_owner_id(rows[0], text)

    def prompt_date(self) -> None:
        rows = [r for r in self.selected_rows() if r.result is not None][:1]
        if rows:
            text = self._ask("ns.edit_date", rows[0].result.first_post_date)
            if text is not None:
                self.set_first_post_date(rows[0], text)

    def remove_selected(self) -> None:
        if self.running:
            self.say(t("ns.busy_edit"), WARN)
            return
        gone = {id(r) for r in self.selected_rows()}
        self.rows = [r for r in self.rows if id(r) not in gone]
        self.refresh()

    def rescan_selected(self) -> None:
        """Forget what was read for the selected rows and scan them again (a new job)."""

        if self.running:
            self.say(t("ns.busy_edit"), WARN)
            return
        rows = [r for r in self.selected_rows() if not r.batch_name]
        if not rows:
            return
        for row in rows:
            row.result = None
            self.ticked.discard(row.username.casefold())
        self.refresh()
        self.start_bridge()

    # ----------------------------------------------------------- opening
    def on_double_click(self, event: tk.Event) -> None:
        iid = self.tree.identify_row(event.y)
        if iid and self.tree.identify_region(event.x, event.y) == "cell" and self.tree.identify_column(event.x) != "#1":
            self.open_profile(self.row_at(iid).username)

    def on_right_click(self, event: tk.Event) -> None:
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        if iid not in self.tree.selection():
            self.tree.selection_set(iid)
        self.menu.tk_popup(event.x_root, event.y_root)

    def open_profile(self, username: str) -> None:
        if _open_chrome_tab(_instagram_profile_url(username)):
            self.say(t("chrome.opened_profile", username=username), INFO)
        else:
            self.say(t("chrome.open_profile_failed", username=username), BAD)

    def open_selected(self) -> None:
        for row in self.selected_rows()[:10]:
            self.open_profile(row.username)

    # ----------------------------------------------------------------- bridge
    def read_options(self) -> NewScanOptions | None:
        try:
            pages = int(self.pages_var.get().strip())
        except ValueError:
            pages = 0
        if not 1 <= pages <= MAX_PAGES_LIMIT:
            self.say(t("ns.bad_pages", maximum=MAX_PAGES_LIMIT), WARN)
            return None
        profile = self.profiles[self.speed_labels.get(self.speed_var.get(), load_default_mode(self.connection))]
        return NewScanOptions.from_profile(profile, max_pages=pages)

    def start_bridge(self) -> None:
        if self.running:
            return
        other = getattr(self.app, "_chrome_bridge", None)
        scan = getattr(self.app, "_chrome_scan_window", None)
        if (other is not None and other.running) or (scan is not None and scan.alive() and scan.running):
            self.say(t("chrome.bridge_busy"), BAD)
            return
        pending = pending_usernames(self.rows)
        if not pending:
            self.say(t("ns.nothing_pending"), WARN)
            return
        options = self.read_options()
        if options is None:
            return
        try:
            plan = plan_for_rows(self.rows, pending, default_path=self.default_path, options=options)
            path, _text = save_newscan_job_file(plan, jobs_dir(self.app.settings.sqlite_gui_db_path))
            create_newscan_run(self.connection, plan)
            bridge = ScanBridge(plan.to_dict()).start()
        except (NewScanError, OSError, ValueError, sqlite3.Error) as exc:
            self.say(t("chrome.start_failed", error=str(exc)), BAD)
            return
        self.bridge = bridge
        self.run_job_id = plan.job_id
        self.app._chrome_bridge = bridge
        self.app._write_console(t("ns.bridge_log", job=plan.job_id, port=bridge.port, path=str(path)) + "\n")
        self.code_entry.configure(state="normal")
        self.code_entry.delete(0, tk.END)
        self.code_entry.insert(0, bridge.link_code)
        self.code_entry.configure(state="readonly")
        self.code_row.grid()
        self.stop_button.pack(side=tk.RIGHT, padx=(0, 6), before=self.start_button)
        self.start_button.state(["disabled"])
        self.close_button.state(["disabled"])
        self.set_inputs(False)
        self.say(t("ns.waiting", count=len(plan.accounts)) + "\n" + t("ns.hint"), INFO)
        self.window.after(POLL_MS, self.poll)

    def copy_code(self) -> None:
        if self.bridge is not None:
            self.app.root.clipboard_clear()
            self.app.root.clipboard_append(self.bridge.link_code)

    def poll(self) -> None:
        bridge = self.bridge
        if bridge is None or not self.alive():
            return
        try:
            while True:
                event = bridge.events.get_nowait()
                if event.kind == EVENT_CONNECTED:
                    self.say(t("ns.connected"), INFO)
                elif event.kind == EVENT_PROGRESS:
                    self.on_progress(event.data)
                elif event.kind == EVENT_RESULT:
                    self.end_bridge()
                    self.on_result(event.raw)
                    return
                elif event.kind in (EVENT_STOPPED, EVENT_EXPIRED):
                    self.end_bridge()
                    self.say(t(f"feed.ended.{event.kind}"), WARN)
                    return
        except queue.Empty:
            pass
        self.window.after(POLL_MS, self.poll)

    def on_progress(self, data: dict) -> None:
        """One account finished: it is saved right away and its row updated (the rest of the table stays)."""

        try:
            account = parse_newscan_account(data.get("account"))
            record_newscan_account(self.connection, self.run_job_id, account)
        except (NewScanResultError, sqlite3.Error) as exc:
            self.say(t("chrome.invalid", error=str(exc)), BAD)
            return
        row = apply_account(self.rows, account)
        if row is not None and row.selectable:
            self.ticked.add(row.username.casefold())
        self.refresh()
        self.say(t("ns.progress", index=data.get("index", "?"), total=data.get("total", "?"), username=account.username,
                   status=t(f"ns.status.{account.status}")), INFO)

    def end_bridge(self) -> None:
        bridge = self.bridge
        if bridge is not None:
            bridge.stop(notify=False)
        if getattr(self.app, "_chrome_bridge", None) is bridge:
            self.app._chrome_bridge = None
        self.bridge = None
        self.code_row.grid_remove()
        self.stop_button.pack_forget()
        self.close_button.state(["!disabled"])
        self.set_inputs(True)
        self.update_buttons()

    def disconnect(self) -> None:
        if self.running:
            self.end_bridge()
            self.say(t("feed.disconnected"), WARN)

    # ----------------------------------------------------------------- result
    def on_result(self, raw: str) -> None:
        """Final (or partial) result: every account saved and shown; the interrupted one stays pending."""

        try:
            result = parse_newscan_result(raw, jobs_directory=jobs_dir(self.app.settings.sqlite_gui_db_path))
            record_newscan_result(self.connection, result)
        except (NewScanResultError, sqlite3.Error) as exc:
            self.say(t("chrome.invalid", error=str(exc)), BAD)
            return
        for account in result.accounts:
            row = apply_account(self.rows, account)
            if row is not None and row.selectable:
                self.ticked.add(row.username.casefold())
        self.refresh()
        complete, problems, pending = summary_counts(self.rows)
        text = t("ns.finished", reason=result.aborted or "-", complete=complete, problems=problems, pending=pending)
        self.app._write_console(text.replace("\n", " · ") + "\n")
        self.say(text, WARN if result.aborted or pending else GOOD)

    # ------------------------------------------------------------------ batch (feat-gui-69)
    def suggested_name(self) -> str:
        try:
            return suggest_newscan_batch_name(self.connection)
        except sqlite3.Error:
            return ""

    def create_batch(self) -> bool:
        """A batch with the ticked complete accounts as **new accounts** (saving it registers them in the catalog)."""

        chosen = [r for r in self.rows if r.selectable and r.username.casefold() in self.ticked]
        if not chosen:
            self.say(t("ns.nothing_ticked"), WARN)
            return False
        name = self.name_var.get().strip()
        if not name:
            self.say(t("chrome.name_required"), WARN)
            return False
        try:
            draft = build_newscan_draft(self.connection, chosen, name, date.today().isoformat())
            if not draft.accounts:
                self.say(t("ns.nothing_new"), WARN)
                return False
            batch_id = create_empty_draft_batch(self.connection, name)
            save_batch_draft(draft, self.connection, settings=self.app.settings, batch_id=batch_id)
        except (BatchManageError, BatchDraftValidationError, NewScanError, sqlite3.Error, ValueError) as exc:
            self.say(t("chrome.batch_failed", error=str(exc)), BAD)
            return False
        added = {a.username.casefold(): a for a in draft.accounts}
        for row in chosen:
            if row.username.casefold() in added:
                row.batch_name = name
                self.ticked.discard(row.username.casefold())
        mark_candidates_batched(self.connection, [a.username for a in draft.accounts], batch_id, name)
        self.batch_id = batch_id
        urls = sum(len(a.urls) for a in draft.accounts)
        self.app._write_console(t("ns.batch_log", name=name, accounts=len(draft.accounts), urls=urls) + "\n")
        left_out = len(chosen) - len(draft.accounts)
        text = t("ns.batch_created", name=name, accounts=len(draft.accounts), urls=urls)
        if left_out:
            text += "\n" + t("ns.batch_left_out", count=left_out)
        self.say(text, GOOD)
        self.name_var.set(self.suggested_name())
        self.open_batch_button.state(["!disabled"])
        self.refresh()
        candidates = getattr(self.app, "_chrome_candidates_window", None)
        if candidates is not None and candidates.alive():
            candidates.reload()
        return True

    def open_batch(self) -> None:
        if self.batch_id is None:
            return
        runner = getattr(self.app, "process_runner", None)
        if runner is not None and runner.is_running():
            self.say(t("chrome.open_busy"), WARN)
            return
        self.app._load_persisted_draft(self.batch_id, load_batch_draft(self.connection, self.batch_id))

    # ------------------------------------------------------------------ close
    def on_close(self) -> None:
        if self.running:
            self.say(t("feed.close_busy"), WARN)
            return
        if getattr(self.app, "_chrome_newscan_window", None) is self:
            self.app._chrome_newscan_window = None
        try:
            self.window.destroy()
        except tk.TclError:
            pass
