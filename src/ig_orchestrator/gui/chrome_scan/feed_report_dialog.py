"""«Informe del feed»: everything the «Para ti» scan saw, what happened to it and why (feat-gui-64).

Opens by itself when a feed scan ends (and from the menu «Informes del feed…» for the stored ones). One row per
tray story or post seen up to the cut, in feed order, with a verdict and an explanation; accounts that are not in
the database can be saved/dismissed as candidates. **Preparar lote** hands the importable accounts to the usual
scan window (``ChromeScanDialog.apply_scan_result``), which makes the batch (and, with «Automático», runs it).

The logic lives in ``ig_orchestrator.chrome_scan.feed_report`` (no Tk); this file only draws and reacts.
"""

from __future__ import annotations

import sqlite3
import tkinter as tk
from tkinter import ttk
from typing import Any

from ig_orchestrator.chrome_scan.feed import (
    CANDIDATE_APPROVED,
    CANDIDATE_DISMISSED,
    CANDIDATE_RENAMED,
    FeedError,
    candidate_hint,
    feed_scan_plan,
    to_scan_result,
)
from ig_orchestrator.chrome_scan.feed_report import (
    OUTCOME_ALREADY,
    OUTCOME_DONE,
    OUTCOME_NOT,
    KIND_STORY,
    ReportHeader,
    ReportRow,
    list_reports,
    load_report,
    load_report_result,
    mark_unknown_accounts,
    report_counts,
)
from ig_orchestrator.chrome_scan.job import JobOptions
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import _instagram_profile_url, _open_chrome_tab
from ig_orchestrator.gui.shared.treeview_sort import bind_treeview_sort

COLUMNS = ("pos", "kind", "account", "post", "result", "candidate", "reason")
WIDTHS = {"pos": 44, "kind": 90, "account": 170, "post": 120, "result": 190, "candidate": 90, "reason": 560}
CENTERED = ("pos",)
FILTERS = ("ALL", OUTCOME_DONE, OUTCOME_ALREADY, OUTCOME_NOT, "UNKNOWN", "CATALOG")
INFO = "#333333"
GOOD = "#1b7f3b"
WARN = "#a15c00"
BAD = "#b3261e"
TAGS = {OUTCOME_DONE: "done", OUTCOME_ALREADY: "already", OUTCOME_NOT: "not"}


def verdict_text(row: ReportRow) -> str:
    return t(f"fr.verdict.{row.verdict}", count=row.count, username=row.username)


def help_text(row: ReportRow) -> str:
    return t(f"fr.help.{row.verdict}", count=row.count, username=row.username)


def row_values(row: ReportRow) -> tuple[str, ...]:
    return (
        str(row.position),
        t("fr.kind.story") if row.kind == KIND_STORY else t("fr.kind.post"),
        row.username,
        row.shortcode,
        verdict_text(row),
        t(f"cand.status.{row.candidate}") if row.candidate else "",
        help_text(row),
    )


def matches(row: ReportRow, choice: str) -> bool:
    if choice == "ALL":
        return True
    if choice == "UNKNOWN":
        return row.is_unknown
    if choice == "CATALOG":
        return row.is_catalog
    return row.outcome == choice


class FeedReportDialog:
    """The window. ``app`` is the ``InstagramOrchestratorApp``; ``report_id`` None = the newest stored report."""

    def __init__(
        self,
        app: Any,
        report_id: int | None = None,
        *,
        auto: bool = False,
        job_options: JobOptions | None = None,
    ) -> None:
        self.app = app
        self.connection = app.connection
        self.job_options = job_options or JobOptions()
        self.header: ReportHeader | None = None
        self.rows: list[ReportRow] = []
        self.shown: list[ReportRow] = []
        self.headers: list[ReportHeader] = []
        self._build()
        self.reload(report_id)
        if auto:  # «Automático»: the batch is prepared (and run) right away; the report stays open
            self.prepare_batch(auto=True)

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        window = self.window = tk.Toplevel(self.app.root)
        window.title(t("fr.title"))
        window.transient(self.app.root)
        window.geometry("1180x560")
        window.minsize(860, 380)
        frame = ttk.Frame(window, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)

        top = ttk.Frame(frame)
        top.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Label(top, text=t("fr.report_label")).pack(side=tk.LEFT)
        self.report_var = tk.StringVar()
        self.report_combo = ttk.Combobox(top, textvariable=self.report_var, state="readonly", width=60)
        self.report_combo.pack(side=tk.LEFT, padx=(6, 0))
        self.report_combo.bind("<<ComboboxSelected>>", lambda _e: self.on_pick())

        self.summary = tk.StringVar()
        ttk.Label(frame, textvariable=self.summary, justify=tk.LEFT, wraplength=1100).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(6, 0)
        )
        self.filter_var = tk.StringVar(value="ALL")
        filters = ttk.Frame(frame)
        filters.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 6))
        self.filter_buttons: dict[str, ttk.Radiobutton] = {}
        for name in FILTERS:
            button = ttk.Radiobutton(filters, value=name, variable=self.filter_var, command=self.redraw)
            button.pack(side=tk.LEFT, padx=(0, 12))
            self.filter_buttons[name] = button

        tree = self.tree = ttk.Treeview(frame, columns=COLUMNS, show="headings", selectmode="extended")
        for column in COLUMNS:
            tree.heading(column, text=t(f"fr.col.{column}"))
            tree.column(column, width=WIDTHS[column], anchor="center" if column in CENTERED else "w",
                        stretch=column == "reason")
        tree.tag_configure("done", foreground=GOOD)
        tree.tag_configure("already", foreground="#666666")
        tree.tag_configure("not", foreground=WARN)
        tree.grid(row=3, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
        scroll.grid(row=3, column=1, sticky="ns")
        tree.configure(yscrollcommand=scroll.set)
        tree.bind("<Double-Button-1>", self.on_double_click)
        tree.bind("<Button-3>", self.on_right_click)
        tree.bind("<<TreeviewSelect>>", lambda _e: self.on_select())
        self.resort = bind_treeview_sort(tree, COLUMNS, title_for=lambda c: t(f"fr.col.{c}"))
        self.menu = tk.Menu(window, tearoff=False)
        self.menu.add_command(label=t("fr.open_profile"), command=self.open_selected)
        self.menu.add_command(label=t("fr.open_post"), command=self.open_selected_post)
        self.menu.add_separator()
        self.menu.add_command(label=t("fr.save"), command=lambda: self.mark(CANDIDATE_APPROVED))
        self.menu.add_command(label=t("fr.dismiss"), command=lambda: self.mark(CANDIDATE_DISMISSED))
        self.menu.add_command(label=t("fr.renamed"), command=lambda: self.mark(CANDIDATE_RENAMED))

        self.detail = tk.StringVar()
        ttk.Label(frame, textvariable=self.detail, justify=tk.LEFT, wraplength=1100, foreground="#222").grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(6, 0)
        )
        self.status = tk.StringVar()
        self.status_label = tk.Label(frame, textvariable=self.status, justify=tk.LEFT, anchor="w", wraplength=1100)
        self.status_label.grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))

        bottom = ttk.Frame(frame)
        bottom.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Button(bottom, text=t("chrome.close"), command=self.on_close).pack(side=tk.RIGHT)
        self.prepare_button = ttk.Button(bottom, text=t("fr.prepare"), command=self.prepare_batch)
        self.prepare_button.pack(side=tk.RIGHT, padx=(0, 6))
        self.open_button = ttk.Button(bottom, text=t("fr.open_profile"), command=self.open_selected)
        self.open_button.pack(side=tk.LEFT)
        self.post_button = ttk.Button(bottom, text=t("fr.open_post"), command=self.open_selected_post)
        self.post_button.pack(side=tk.LEFT, padx=(6, 0))
        self.save_button = ttk.Button(bottom, text=t("fr.save"), command=lambda: self.mark(CANDIDATE_APPROVED))
        self.save_button.pack(side=tk.LEFT, padx=(14, 0))
        self.dismiss_button = ttk.Button(bottom, text=t("fr.dismiss"), command=lambda: self.mark(CANDIDATE_DISMISSED))
        self.dismiss_button.pack(side=tk.LEFT, padx=(6, 0))
        self.renamed_button = ttk.Button(bottom, text=t("fr.renamed"), command=lambda: self.mark(CANDIDATE_RENAMED))
        self.renamed_button.pack(side=tk.LEFT, padx=(6, 0))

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

    def focus(self, report_id: int | None = None) -> None:
        self.reload(report_id)
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()

    def _label(self, header: ReportHeader) -> str:
        return f"#{header.id} · {header.created_at[:16]} · {header.job_id}"

    def reload(self, report_id: int | None = None) -> None:
        """Refresh the list of reports and show *report_id* (default: the one shown, else the newest)."""

        self.headers = list_reports(self.connection)
        self.report_combo.configure(values=[self._label(h) for h in self.headers])
        wanted = report_id if report_id is not None else (self.header.id if self.header else None)
        header = next((h for h in self.headers if h.id == wanted), self.headers[0] if self.headers else None)
        self.header = header
        loaded = load_report(self.connection, header.id) if header else None
        self.rows = loaded[1] if loaded else []
        self.report_var.set(self._label(header) if header else "")
        self.redraw()

    def on_pick(self) -> None:
        label = self.report_var.get()
        header = next((h for h in self.headers if self._label(h) == label), None)
        if header is not None:
            self.reload(header.id)

    def redraw(self) -> None:
        counts = report_counts(self.rows)
        for name, button in self.filter_buttons.items():
            number = len(self.rows) if name == "ALL" else counts[{"UNKNOWN": "unknown", "CATALOG": "catalog"}.get(name, name)]
            button.configure(text=t(f"fr.filter.{name}", count=number))
        choice = self.filter_var.get()
        self.shown = [r for r in self.rows if matches(r, choice)]
        self.tree.delete(*self.tree.get_children())
        for index, row in enumerate(self.shown):
            self.tree.insert("", tk.END, iid=str(index), values=row_values(row), tags=(TAGS[row.outcome],))
        self.resort()
        header = self.header
        if header is None:
            self.summary.set(t("fr.none"))
        else:
            self.summary.set(
                t(
                    "fr.summary",
                    total=len(self.rows),
                    stories=counts["stories"],
                    posts=counts["posts"],
                    done=counts[OUTCOME_DONE],
                    already=counts[OUTCOME_ALREADY],
                    not_done=counts[OUTCOME_NOT],
                    unknown=counts["unknown"],
                    reason=header.aborted or header.stopped_by or "-",
                    steps=header.steps,
                )
            )
        self.detail.set("")
        self.update_buttons()

    def selected(self) -> list[ReportRow]:
        return [self.shown[int(iid)] for iid in self.tree.selection()]

    def on_select(self) -> None:
        chosen = self.selected()
        self.detail.set(self.detail_text(chosen[0]) if len(chosen) == 1 else "")
        self.update_buttons()

    def detail_text(self, row: ReportRow) -> str:
        """The explanation of the verdict plus, for a candidate account, why it may not be new (local data)."""

        text = help_text(row)
        if row.is_candidate:
            hint = candidate_hint(self.connection, row.username, row.shortcode)
            if hint is not None:
                text += " " + t(f"cand.hint.{hint.kind}", account=hint.account, detail=hint.detail)
        return text

    def update_buttons(self) -> None:
        chosen = self.selected()
        self.open_button.state(["!disabled"] if chosen else ["disabled"])
        self.post_button.state(["!disabled"] if any(r.shortcode for r in chosen) else ["disabled"])
        unknown = [r for r in chosen if r.is_candidate]
        for button, status in ((self.save_button, CANDIDATE_APPROVED), (self.dismiss_button, CANDIDATE_DISMISSED),
                               (self.renamed_button, CANDIDATE_RENAMED)):
            button.state(["!disabled"] if any(r.candidate != status for r in unknown) else ["disabled"])
        self.prepare_button.state(["!disabled"] if self.header is not None else ["disabled"])

    # ----------------------------------------------------------------- actions
    def on_double_click(self, event: tk.Event) -> None:
        iid = self.tree.identify_row(event.y)
        if iid and self.tree.identify_region(event.x, event.y) == "cell":
            self.open_profile(self.shown[int(iid)].username)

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
        seen: set[str] = set()
        for row in self.selected():
            if row.username.casefold() not in seen and len(seen) < 10:  # a few tabs at most
                seen.add(row.username.casefold())
                self.open_profile(row.username)

    def open_selected_post(self) -> None:
        for row in [r for r in self.selected() if r.shortcode][:10]:
            if not _open_chrome_tab(row.post_url):
                self.say(t("chrome.open_profile_failed", username=row.username), BAD)

    def mark(self, status: str) -> None:
        chosen = [r for r in self.selected() if r.is_candidate]
        if not chosen or self.header is None:
            return
        try:
            changed = mark_unknown_accounts(self.connection, chosen, status, self.header.job_id)
        except (sqlite3.Error, ValueError) as exc:
            self.say(t("chrome.start_failed", error=str(exc)), BAD)
            return
        self.app._write_console(t("cand.changed_log", count=changed, status=t(f"cand.status.{status}")) + "\n")
        keep = {r.position for r in chosen}
        self.reload()
        self.tree.selection_set([str(i) for i, r in enumerate(self.shown) if r.position in keep])
        self.say(t("cand.changed", count=changed, status=t(f"cand.status.{status}")), GOOD)

    def prepare_batch(self, *, auto: bool = False) -> None:
        """Hand the controlled accounts of this report to the scan window (table, batch, automatic flow)."""

        if self.header is None:
            return
        other = getattr(self.app, "_chrome_bridge", None)
        scan = getattr(self.app, "_chrome_scan_window", None)
        if (other is not None and other.running) or (scan is not None and scan.alive() and scan.running):
            self.say(t("chrome.bridge_busy"), BAD)
            return
        try:
            feed = load_report_result(self.connection, self.header.id)
            scan_result = to_scan_result(feed) if feed else None
            if not scan_result or not scan_result["accounts"]:
                self.say(t("fr.nothing_to_prepare"), WARN)
                return
            plan = feed_scan_plan(self.connection, feed, options=self.job_options)
            self.app._chrome_scan_open_window(plan, [], [c.account_id for c in plan.candidates], False)
            dialog = self.app._chrome_scan_window
            dialog.apply_scan_result(scan_result, auto=auto)
        except (sqlite3.Error, ValueError, KeyError, FeedError) as exc:
            self.say(t("chrome.start_failed", error=str(exc)), BAD)
            return
        self.say(t("fr.prepared"), GOOD)

    def on_close(self) -> None:
        if getattr(self.app, "_chrome_feed_report_window", None) is self:
            self.app._chrome_feed_report_window = None
        try:
            self.window.destroy()
        except tk.TclError:
            pass
