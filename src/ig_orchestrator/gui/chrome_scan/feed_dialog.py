"""«Escanear Para ti…»: window of the Instagram feed scan (feat-gui-62, phase 4 of the feed spike).

Chooses the limits (stories, not-downloaded posts, new accounts), starts the local bridge with an
``ig-feed-job/1`` and follows the progress. When the script sends its ``ig-feed-result/1`` the new accounts
are saved as «posibles cuentas a seguir» and the controlled accounts go to the usual scan window
(``ChromeScanDialog.apply_scan_result``), which makes the batch (and, with «Automático», runs it).

The logic lives in ``ig_orchestrator.chrome_scan.feed`` (no Tk); this file only draws and reacts.
"""

from __future__ import annotations

import queue
import sqlite3
import tkinter as tk
from tkinter import ttk
from typing import Any

from ig_orchestrator.chrome_scan.bridge import (
    EVENT_CONNECTED,
    EVENT_EXPIRED,
    EVENT_PROGRESS,
    EVENT_RESULT,
    EVENT_STOPPED,
    ScanBridge,
)
from ig_orchestrator.chrome_scan.feed import (
    FeedError,
    FeedLimits,
    FeedResult,
    already_by_account,
    controlled_usernames,
    database_checker,
    feed_scan_plan,
    load_feed_settings,
    parse_feed_result,
    plan_feed_job,
    save_candidates,
    save_feed_job_file,
    save_feed_settings,
    to_scan_result,
)
from ig_orchestrator.chrome_scan.feed_report import save_report
from ig_orchestrator.chrome_scan.job import JobOptions, jobs_dir
from ig_orchestrator.chrome_scan.speed import MODES, load_default_mode, load_profiles
from ig_orchestrator.gui.i18n import t

POLL_MS = 500
INFO = "#333333"
GOOD = "#1b7f3b"
WARN = "#a15c00"
BAD = "#b3261e"


class FeedScanDialog:
    """The window. ``app`` is the ``InstagramOrchestratorApp`` (connection, settings, console…)."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self.connection = app.connection
        self.bridge: ScanBridge | None = None
        self.stored = load_feed_settings(self.connection)  # also carries K, MAX_STEPS and T (settings tab)
        self.profiles = load_profiles(self.connection)
        self.auto_run = False
        self._build()

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        window = self.window = tk.Toplevel(self.app.root)
        window.title(t("feed.title"))
        window.transient(self.app.root)
        window.resizable(False, False)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text=t("feed.intro"), justify=tk.LEFT, wraplength=560).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        self.controlled_text = tk.StringVar(value=t("feed.controlled", count=len(controlled_usernames(self.connection))))
        ttk.Label(frame, textvariable=self.controlled_text, foreground="#555").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(4, 8)
        )

        box = ttk.LabelFrame(frame, text=t("feed.limits_box"), padding=8)
        box.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.stories_var = tk.StringVar(value=str(self.stored.stories))
        self.posts_var = tk.StringVar(value=str(self.stored.posts))
        self.new_var = tk.StringVar(value=str(self.stored.new_accounts))
        self.inputs: list[ttk.Widget] = []
        for row, (label, variable, hint) in enumerate(
            (
                (t("feed.stories"), self.stories_var, t("feed.stories_hint")),
                (t("feed.posts"), self.posts_var, t("feed.posts_hint")),
                (t("feed.new_accounts"), self.new_var, t("feed.new_accounts_hint")),
            )
        ):
            ttk.Label(box, text=label).grid(row=row, column=0, sticky="w", pady=2)
            spin = ttk.Spinbox(box, from_=0, to=500, width=6, textvariable=variable)
            spin.grid(row=row, column=1, sticky="w", padx=6)
            ttk.Label(box, text=hint, foreground="#555").grid(row=row, column=2, sticky="w")
            self.inputs.append(spin)
        self.skip_var = tk.BooleanVar(value=self.stored.skip_seen_stories)
        skip = ttk.Checkbutton(box, text=t("feed.skip_seen"), variable=self.skip_var)
        skip.grid(row=3, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.inputs.append(skip)
        self.speed_labels = {t(f"chrome.speed.{mode}"): mode for mode in MODES}
        self.speed_var = tk.StringVar(value=t(f"chrome.speed.{load_default_mode(self.connection)}"))
        ttk.Label(box, text=t("chrome.speed")).grid(row=4, column=0, sticky="w", pady=(6, 0))
        speed = ttk.Combobox(box, values=list(self.speed_labels), textvariable=self.speed_var, width=12, state="readonly")
        speed.grid(row=4, column=1, columnspan=2, sticky="w", padx=6, pady=(6, 0))
        self.inputs.append(speed)
        self.advanced_text = tk.StringVar(
            value=t("feed.advanced", presses=self.stored.no_news_presses, steps=self.stored.max_steps)
        )
        ttk.Label(box, textvariable=self.advanced_text, foreground="#555").grid(
            row=5, column=0, columnspan=3, sticky="w", pady=(6, 0)
        )

        self.code_row = ttk.Frame(frame)
        self.code_row.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(self.code_row, text=t("chrome.bridge_code")).pack(side=tk.LEFT)
        self.code_entry = ttk.Entry(self.code_row, width=40)
        self.code_entry.pack(side=tk.LEFT, padx=6)
        ttk.Button(self.code_row, text=t("chrome.bridge_copy"), command=self.copy_code).pack(side=tk.LEFT)
        self.code_row.grid_remove()

        self.status = tk.StringVar()
        self.status_label = tk.Label(frame, textvariable=self.status, justify=tk.LEFT, wraplength=560, anchor="w")
        self.status_label.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))

        bottom = ttk.Frame(frame)
        bottom.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        # feat-gui-58 flow: scan -> new batch -> run, stopping at the first problem (off by default, not saved)
        self.auto_var = tk.BooleanVar(value=False)
        self.auto_check = ttk.Checkbutton(bottom, text=t("chrome.auto"), variable=self.auto_var)
        self.auto_check.pack(side=tk.LEFT)
        self.close_button = ttk.Button(bottom, text=t("chrome.close"), command=self.on_close)
        self.close_button.pack(side=tk.RIGHT)
        self.stop_button = ttk.Button(bottom, text=t("chrome.bridge_stop"), command=self.disconnect)
        self.start_button = ttk.Button(bottom, text=t("feed.start"), command=self.start_bridge)
        self.start_button.pack(side=tk.RIGHT, padx=(0, 6))
        ttk.Button(bottom, text=t("cand.menu"), command=self.app._chrome_candidates_open).pack(side=tk.RIGHT, padx=(0, 6))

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
        self.auto_check.state(["!disabled"] if enabled else ["disabled"])

    def read_limits(self) -> FeedLimits | None:
        try:
            stories, posts, new = (int(v.get().strip()) for v in (self.stories_var, self.posts_var, self.new_var))
        except ValueError:
            self.say(t("feed.bad_number"), WARN)
            return None
        if min(stories, posts, new) < 0 or max(stories, posts, new) > 500:
            self.say(t("feed.bad_number"), WARN)
            return None
        return FeedLimits(
            stories=stories,
            posts=posts,
            new_accounts=new,
            skip_seen_stories=self.skip_var.get(),
            no_news_presses=self.stored.no_news_presses,
            max_steps=self.stored.max_steps,
            wait_new_s=self.stored.wait_new_s,
        ).clamped()

    # ----------------------------------------------------------------- bridge
    def start_bridge(self) -> None:
        if self.running:
            return
        other = getattr(self.app, "_chrome_bridge", None)
        scan = getattr(self.app, "_chrome_scan_window", None)
        if (other is not None and other.running) or (scan is not None and scan.alive() and scan.running):
            self.say(t("chrome.bridge_busy"), BAD)
            return
        limits = self.read_limits()
        if limits is None:
            return
        if not (limits.posts or limits.new_accounts or limits.stories):
            self.say(t("feed.nothing_to_do"), WARN)
            return
        mode = self.speed_labels[self.speed_var.get()]
        options = JobOptions(
            delay_between_accounts_s=self.profiles[mode].accounts_s,
            delay_between_steps_ms=self.profiles[mode].steps_ms,
            speed_mode=mode,
        )
        try:
            save_feed_settings(self.connection, limits)
            plan = plan_feed_job(self.connection, limits, options)
            path, _text = save_feed_job_file(plan, jobs_dir(self.app.settings.sqlite_gui_db_path))
            bridge = ScanBridge(
                plan.to_dict(), checker=database_checker(self.app.settings.sqlite_gui_db_path)
            ).start()
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.say(t("chrome.start_failed", error=str(exc)), BAD)
            return
        self.bridge = bridge
        self.app._chrome_bridge = bridge
        self.job_options = options
        self.auto_run = bool(self.auto_var.get())
        self.app._write_console(t("feed.bridge_log", job=plan.job_id, port=bridge.port, path=str(path)) + "\n")
        self.code_entry.configure(state="normal")
        self.code_entry.delete(0, tk.END)
        self.code_entry.insert(0, bridge.link_code)
        self.code_entry.configure(state="readonly")
        self.code_row.grid()
        self.stop_button.pack(side=tk.RIGHT, padx=(0, 6), before=self.start_button)
        self.start_button.state(["disabled"])
        self.close_button.state(["disabled"])
        self.set_inputs(False)
        self.say(t("feed.waiting") + "\n" + t("feed.hint"), INFO)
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
                    self.say(t("feed.connected"), INFO)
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
        counters = data.get("counters") if isinstance(data.get("counters"), dict) else {}
        limits = data.get("limits") if isinstance(data.get("limits"), dict) else {}
        self.say(
            t(
                "feed.progress",
                phase=t(f"feed.phase.{data.get('phase')}") if data.get("phase") in ("stories", "posts") else "",
                stories=counters.get("stories", 0),
                stories_max=limits.get("stories", "?"),
                posts=counters.get("posts", 0),
                posts_max=limits.get("posts", "?"),
                new=counters.get("new_accounts", 0),
                new_max=limits.get("new_accounts", "?"),
                steps=data.get("steps", 0),
            ),
            INFO,
        )

    def end_bridge(self) -> None:
        bridge = self.bridge
        if bridge is not None:
            bridge.stop(notify=False)
        if getattr(self.app, "_chrome_bridge", None) is bridge:
            self.app._chrome_bridge = None
        self.bridge = None
        self.code_row.grid_remove()
        self.stop_button.pack_forget()
        self.start_button.state(["!disabled"])
        self.close_button.state(["!disabled"])
        self.set_inputs(True)

    def disconnect(self) -> None:
        if self.running:
            self.end_bridge()
            self.auto_run = False
            self.say(t("feed.disconnected"), WARN)

    # ----------------------------------------------------------------- result
    def on_result(self, raw: str) -> None:
        """Final (or partial) result: candidates saved, controlled accounts handed to the scan window."""

        try:
            feed = parse_feed_result(raw)
        except FeedError as exc:
            self.auto_run = False
            self.say(t("chrome.invalid", error=str(exc)), BAD)
            return
        auto, self.auto_run = self.auto_run, False
        self.app._chrome_sweep_discarded([story.username for story in feed.stories])
        try:
            created = save_candidates(self.connection, feed)
        except sqlite3.Error as exc:
            self.say(t("chrome.start_failed", error=str(exc)), BAD)
            return
        summary = self.summary(feed, created)
        self.app._write_console(summary.replace("\n", " · ") + "\n")
        if feed.seen:  # feat-gui-64: the report comes first, the batch is prepared from it
            try:
                report_id = save_report(self.connection, feed, raw)
            except sqlite3.Error as exc:
                self.say(t("chrome.start_failed", error=str(exc)), BAD)
                return
            self.app._chrome_feed_report_open(report_id, auto=auto, job_options=self.job_options)
            report = getattr(self.app, "_chrome_feed_report_window", None)
            if report is not None and report.alive():
                report.say((report.status.get() + "\n" if report.status.get() else "") + t("feed.candidates_saved", count=len(created)), GOOD)
            self.on_close()
            return
        scan_result = to_scan_result(feed)
        if not scan_result["accounts"]:
            self.say(summary + "\n" + t("feed.nothing_to_import"), WARN if feed.aborted else GOOD)
            return
        try:
            plan = feed_scan_plan(self.connection, feed, options=self.job_options)
            self.app._chrome_scan_open_window(plan, [], [c.account_id for c in plan.candidates], False)
            dialog = self.app._chrome_scan_window
            dialog.apply_scan_result(scan_result, auto=auto)
        except (sqlite3.Error, ValueError, KeyError) as exc:
            self.say(summary + "\n" + t("chrome.start_failed", error=str(exc)), BAD)
            return
        if dialog.alive():  # the scan window shows the table; the candidates note goes there too
            dialog.say(dialog.status.get() + "\n" + summary, GOOD)
        self.on_close()

    @staticmethod
    def summary(feed: FeedResult, created: list[str]) -> str:
        lines = [
            t("feed.finished", reason=feed.aborted or feed.stopped_by or "-", steps=feed.steps),
            t("feed.result_counts", stories=len(feed.stories), posts=len(feed.posts), new=len(feed.new_accounts)),
        ]
        existing = already_by_account(feed)
        if existing:
            names = ", ".join(f"{name} ({number})" for name, number in sorted(existing.values(), key=lambda v: v[0].casefold()))
            lines.append(t("feed.already_downloaded", count=len(feed.already), accounts=names))
        lines.append(t("feed.candidates_saved", count=len(created)))
        return "\n".join(lines)

    # ------------------------------------------------------------------ close
    def on_close(self) -> None:
        if self.running:
            self.say(t("feed.close_busy"), WARN)
            return
        if getattr(self.app, "_chrome_feed_window", None) is self:
            self.app._chrome_feed_window = None
        try:
            self.window.destroy()
        except tk.TclError:
            pass
