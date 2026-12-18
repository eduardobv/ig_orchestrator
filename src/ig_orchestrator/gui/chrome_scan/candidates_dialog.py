"""«Posibles cuentas a seguir»: review of the accounts the «Para ti» feed scan found (feat-gui-63, phase 5).

Lists ``feed_candidate_accounts`` (username, times seen, example post…). Double click opens the profile in Chrome
(as in the scan window, feat-gui-55); **Guardar** marks the accounts ``APPROVED`` (for the future new-accounts
scanner, not part of the feed scan) and **Descartar** marks them ``DISMISSED`` so they never come back as new.

Check boxes (feat-gui-66) pick the accounts for the new-accounts scan, independent of the row selection and of
Guardar / Descartar; «Escanear cuentas nuevas…» builds the plan (``chrome_scan.newaccounts``).

The logic lives in ``ig_orchestrator.chrome_scan.feed`` and ``newaccounts`` (no Tk); this file only draws and reacts.
"""

from __future__ import annotations

import sqlite3
import tkinter as tk
from tkinter import ttk
from typing import Any

from ig_orchestrator.chrome_scan.feed import (
    CANDIDATE_APPROVED,
    CANDIDATE_DISMISSED,
    CANDIDATE_NEW,
    CANDIDATE_RENAMED,
    HINT_REACTIVATED,
    ORIGIN_CATALOG,
    CandidateAccount,
    CandidateHint,
    candidate_counts,
    candidate_hints,
    list_candidates,
    set_candidate_status,
)
from ig_orchestrator.chrome_scan.job import jobs_dir
from ig_orchestrator.chrome_scan.newaccounts import (
    NewScanError,
    NewScanOptions,
    can_tick,
    load_default_path,
    plan_from_candidates,
    save_newscan_job_file,
    tick_by_default,
)
from ig_orchestrator.chrome_scan.speed import load_default_mode, load_profiles
from ig_orchestrator.gui.chrome_scan.table import TICK_NONE, TICK_OFF, TICK_ON
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import _instagram_profile_url, _open_chrome_tab
from ig_orchestrator.gui.shared.treeview_sort import bind_treeview_sort

COLUMNS = ("tick", "username", "status", "hint", "seen", "follow", "last", "example")
WIDTHS = {"tick": 34, "username": 160, "status": 90, "hint": 330, "seen": 80, "follow": 70, "last": 130, "example": 260}
CENTERED = ("tick", "seen", "follow")
FILTERS = (CANDIDATE_NEW, CANDIDATE_APPROVED, CANDIDATE_DISMISSED, CANDIDATE_RENAMED, "ALL")
INFO = "#333333"
GOOD = "#1b7f3b"
BAD = "#b3261e"
WARN = "#a15c00"


def hint_text(account: CandidateAccount, hint: CandidateHint | None) -> str:
    """Why the account may not be new: a catalog account in another state, a rename… (empty = a real new one)."""

    if hint is not None:
        return t(f"cand.hint.{hint.kind}", account=hint.account, detail=hint.detail)
    return t("cand.hint.catalog_gone") if account.origin == ORIGIN_CATALOG else ""


def tick_text(account: CandidateAccount, ticked: bool) -> str:
    if not can_tick(account):
        return TICK_NONE
    return TICK_ON if ticked else TICK_OFF


def row_values(account: CandidateAccount, hint: CandidateHint | None = None, ticked: bool = False) -> tuple[str, ...]:
    return (
        tick_text(account, ticked),
        account.username,
        t(f"cand.status.{account.status}"),
        hint_text(account, hint),
        str(account.times_seen),
        t("cand.yes") if account.follow_seen else "",
        account.last_seen_at[:16],
        account.example_url,
    )


class CandidatesDialog:
    """The window. ``app`` is the ``InstagramOrchestratorApp`` (connection, console…)."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self.connection = app.connection
        self.accounts: list[CandidateAccount] = []
        self.hints: dict[str, CandidateHint] = {}
        self.ticked: set[str] = set()  # usernames (casefold) ticked for the new-accounts scan; survive a reload
        self._build()
        self.reload()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        window = self.window = tk.Toplevel(self.app.root)
        window.title(t("cand.title"))
        window.transient(self.app.root)
        window.geometry("960x520")
        window.minsize(720, 360)
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)

        ttk.Label(frame, text=t("cand.intro"), justify=tk.LEFT, wraplength=900).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        self.filter_var = tk.StringVar(value=CANDIDATE_NEW)
        filters = ttk.Frame(frame)
        filters.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 6))
        self.filter_buttons: dict[str, ttk.Radiobutton] = {}
        for name in FILTERS:
            button = ttk.Radiobutton(filters, value=name, variable=self.filter_var, command=self.reload)
            button.pack(side=tk.LEFT, padx=(0, 12))
            self.filter_buttons[name] = button

        tree = self.tree = ttk.Treeview(frame, columns=COLUMNS, show="headings", selectmode="extended")
        for column in COLUMNS:
            tree.heading(column, text=t(f"cand.col.{column}"))
            tree.column(column, width=WIDTHS[column], anchor="center" if column in CENTERED else "w",
                        stretch=column == "example")
        tree.tag_configure("approved", foreground=GOOD)
        tree.tag_configure("dismissed", foreground="#9e9e9e")
        tree.tag_configure("renamed", foreground="#9e9e9e")
        tree.tag_configure("alert", foreground=WARN)
        tree.grid(row=2, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
        scroll.grid(row=2, column=1, sticky="ns")
        tree.configure(yscrollcommand=scroll.set)
        tree.bind("<Button-1>", self.on_click)
        tree.bind("<Double-Button-1>", self.on_double_click)
        tree.bind("<Button-3>", self.on_right_click)
        tree.bind("<<TreeviewSelect>>", lambda _e: self.update_buttons())
        self.resort = bind_treeview_sort(tree, COLUMNS, title_for=lambda c: t(f"cand.col.{c}"))
        self.menu = tk.Menu(window, tearoff=False)
        self.menu.add_command(label=t("cand.open"), command=self.open_selected)
        self.menu.add_command(label=t("cand.open_post"), command=self.open_selected_post)
        self.menu.add_separator()
        self.menu.add_command(label=t("cand.approve"), command=lambda: self.change(CANDIDATE_APPROVED))
        self.menu.add_command(label=t("cand.dismiss"), command=lambda: self.change(CANDIDATE_DISMISSED))
        self.menu.add_command(label=t("cand.renamed"), command=lambda: self.change(CANDIDATE_RENAMED))
        self.menu.add_command(label=t("cand.restore"), command=lambda: self.change(CANDIDATE_NEW))

        self.status = tk.StringVar()
        self.status_label = tk.Label(frame, textvariable=self.status, justify=tk.LEFT, anchor="w", wraplength=900)
        self.status_label.grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))

        bottom = ttk.Frame(frame)
        bottom.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self.close_button = ttk.Button(bottom, text=t("chrome.close"), command=self.on_close)
        self.close_button.pack(side=tk.RIGHT)
        self.open_button = ttk.Button(bottom, text=t("cand.open"), command=self.open_selected)
        self.open_button.pack(side=tk.LEFT)
        self.approve_button = ttk.Button(bottom, text=t("cand.approve"), command=lambda: self.change(CANDIDATE_APPROVED))
        self.approve_button.pack(side=tk.LEFT, padx=(14, 0))
        self.dismiss_button = ttk.Button(bottom, text=t("cand.dismiss"), command=lambda: self.change(CANDIDATE_DISMISSED))
        self.dismiss_button.pack(side=tk.LEFT, padx=(6, 0))
        self.renamed_button = ttk.Button(bottom, text=t("cand.renamed"), command=lambda: self.change(CANDIDATE_RENAMED))
        self.renamed_button.pack(side=tk.LEFT, padx=(6, 0))
        self.restore_button = ttk.Button(bottom, text=t("cand.restore"), command=lambda: self.change(CANDIDATE_NEW))
        self.restore_button.pack(side=tk.LEFT, padx=(6, 0))
        self.scan_button = ttk.Button(bottom, text=t("cand.scan"), command=self.start_scan)
        self.scan_button.pack(side=tk.RIGHT, padx=(0, 6))
        self.untick_button = ttk.Button(bottom, text=t("cand.untick"), command=self.untick_all)
        self.untick_button.pack(side=tk.RIGHT, padx=(0, 6))
        self.tick_button = ttk.Button(bottom, text=t("cand.tick_visible"), command=self.tick_visible)
        self.tick_button.pack(side=tk.RIGHT, padx=(0, 6))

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

    def focus(self) -> None:
        self.reload()
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()

    def reload(self) -> None:
        """Redraw the list for the chosen filter (and the counts on the filter buttons)."""

        counts = candidate_counts(self.connection)
        for name, button in self.filter_buttons.items():
            number = sum(counts.values()) if name == "ALL" else counts[name]
            button.configure(text=t(f"cand.filter.{name}", count=number))
        choice = self.filter_var.get()
        self.accounts = list_candidates(self.connection, None if choice == "ALL" else choice)
        self.tree.delete(*self.tree.get_children())
        self.hints = candidate_hints(self.connection, self.accounts)  # local data only, no Instagram request
        for index, account in enumerate(self.accounts):
            hint = self.hints.get(account.username.casefold())
            tag = {"APPROVED": "approved", "DISMISSED": "dismissed", "RENAMED": "renamed"}.get(account.status, "")
            if not tag and (account.origin == ORIGIN_CATALOG or (hint is not None and hint.kind == HINT_REACTIVATED)):
                tag = "alert"  # may be active again: needs attention
            self.tree.insert("", tk.END, iid=str(index), values=row_values(account, hint, account.username.casefold() in self.ticked), tags=(tag,) if tag else ())
        self.resort()
        if not self.accounts:
            self.say(t("cand.empty"), INFO)
        self.update_buttons()

    def selected(self) -> list[CandidateAccount]:
        return [self.accounts[int(iid)] for iid in self.tree.selection()]

    def update_buttons(self) -> None:
        self.scan_button.state(["!disabled"] if self.ticked else ["disabled"])
        self.untick_button.state(["!disabled"] if self.ticked else ["disabled"])
        self.tick_button.state(["!disabled"] if any(tick_by_default(a) for a in self.accounts) else ["disabled"])
        chosen = self.selected()
        self.open_button.state(["!disabled"] if chosen else ["disabled"])
        for button, status in ((self.approve_button, CANDIDATE_APPROVED), (self.dismiss_button, CANDIDATE_DISMISSED),
                               (self.renamed_button, CANDIDATE_RENAMED), (self.restore_button, CANDIDATE_NEW)):
            usable = any(a.status != status for a in chosen)
            button.state(["!disabled"] if usable else ["disabled"])

    # ------------------------------------------------------------------ check boxes (feat-gui-66)
    def redraw_ticks(self) -> None:
        for index, account in enumerate(self.accounts):
            self.tree.set(str(index), "tick", tick_text(account, account.username.casefold() in self.ticked))
        self.update_buttons()

    def toggle_tick(self, index: int) -> None:
        account = self.accounts[index]
        key = account.username.casefold()
        if not can_tick(account):
            self.say(t("cand.cannot_tick", account=account.username), WARN)
            return
        self.ticked.symmetric_difference_update({key})
        if key in self.ticked and account.origin == ORIGIN_CATALOG:
            self.say(t("cand.tick_catalog", account=account.username), WARN)
        self.redraw_ticks()

    def on_click(self, event: tk.Event) -> str | None:
        """A click on the check-box column ticks the row without changing the row selection."""

        iid = self.tree.identify_row(event.y)
        if iid and self.tree.identify_region(event.x, event.y) == "cell" and self.tree.identify_column(event.x) == "#1":
            self.toggle_tick(int(iid))
            return "break"
        return None

    def tick_visible(self) -> None:
        """Tick the visible accounts that may be new (not dismissed, renamed or already in the catalog)."""

        self.ticked.update(a.username.casefold() for a in self.accounts if tick_by_default(a))
        self.redraw_ticks()

    def untick_all(self) -> None:
        self.ticked.clear()
        self.redraw_ticks()

    def ticked_accounts(self) -> list[CandidateAccount]:
        """Ticked candidates of every list (not only the visible one), taken from the database."""

        every = list_candidates(self.connection)
        return [a for a in every if a.username.casefold() in self.ticked and can_tick(a)]

    def start_scan(self) -> None:
        """Build the plan and save its job file. The script runner arrives with the next phase."""

        accounts = self.ticked_accounts()
        try:
            profiles = load_profiles(self.connection)
            profile = profiles[load_default_mode(self.connection)]
            plan = plan_from_candidates(
                accounts,
                default_path=load_default_path(self.connection),
                options=NewScanOptions.from_profile(profile),
            )
            path, _text = save_newscan_job_file(plan, jobs_dir(self.app.settings.sqlite_gui_db_path))
        except (NewScanError, OSError, sqlite3.Error) as exc:
            self.say(t("chrome.start_failed", error=str(exc)), BAD)
            return
        self.app._write_console(t("cand.scan_log", count=len(plan.accounts), job=plan.job_id, path=str(path)) + "\n")
        self.say(t("cand.scan_saved", count=len(plan.accounts), path=str(path)), GOOD)

    # ----------------------------------------------------------------- actions
    def on_double_click(self, event: tk.Event) -> None:
        iid = self.tree.identify_row(event.y)
        if iid and self.tree.identify_region(event.x, event.y) == "cell":
            self.open_profile(self.accounts[int(iid)].username)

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
        for account in self.selected()[:10]:  # a few tabs at most
            self.open_profile(account.username)

    def open_selected_post(self) -> None:
        for account in self.selected()[:10]:
            if account.example_url and not _open_chrome_tab(account.example_url):
                self.say(t("chrome.open_profile_failed", username=account.username), BAD)

    def change(self, status: str) -> None:
        names = [a.username for a in self.selected() if a.status != status]
        if not names:
            return
        try:
            changed = set_candidate_status(self.connection, names, status)
        except (sqlite3.Error, ValueError) as exc:
            self.say(t("chrome.start_failed", error=str(exc)), BAD)
            return
        self.app._write_console(t("cand.changed_log", count=changed, status=t(f"cand.status.{status}")) + "\n")
        self.reload()
        self.say(t("cand.changed", count=changed, status=t(f"cand.status.{status}")), GOOD)

    def on_close(self) -> None:
        if getattr(self.app, "_chrome_candidates_window", None) is self:
            self.app._chrome_candidates_window = None
        try:
            self.window.destroy()
        except tk.TclError:
            pass
