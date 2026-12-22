"""«Escaneo programado…»: settings window and the timer that launches the tandas (feat-gui-77)."""

from __future__ import annotations

import sqlite3
import tkinter as tk
from dataclasses import replace
from datetime import datetime
from tkinter import ttk

from ig_orchestrator.chrome_scan import schedule
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.gui.i18n import t

TICK_MS = 30_000


class ScanScheduleMixin:
    _schedule_run = None  # the scan window a tanda opened, while it is going on
    _schedule_started: datetime | None = None
    _schedule_window: tk.Toplevel | None = None
    _schedule_waiting = ""  # slot put off because something was running (logged once)

    def _schedule_tick(self) -> None:
        try:
            self._schedule_check(datetime.now())
        except Exception as exc:  # noqa: BLE001 - the timer must go on
            self._write_console(t("sch.log_error", error=str(exc)) + "\n")
        self.root.after(TICK_MS, self._schedule_tick)

    def _schedule_check(self, now: datetime) -> None:
        if not is_gui_schema(self.connection):
            return
        if self._schedule_run is not None:
            self._schedule_watch(now)
            return
        settings = schedule.load_schedule(self.connection)
        if not settings.enabled:
            return
        slot = schedule.due_slot(schedule.parse_times(settings.times), now)
        if slot is None or slot <= settings.last_slot:
            return
        if self._schedule_busy():
            if self._schedule_waiting != slot:
                self._schedule_waiting = slot
                self._write_console(t("sch.log_busy", slot=slot) + "\n")
            return
        schedule.save_schedule(self.connection, replace(settings, last_slot=slot))
        getattr(self, "_discards_before_scan", lambda then: then())(lambda: self._schedule_launch(now))

    def _schedule_busy(self) -> bool:
        runner = getattr(self, "process_runner", None)
        window = getattr(self, "_chrome_scan_window", None)
        bridge = getattr(self, "_chrome_bridge", None)
        return bool(
            (runner is not None and runner.is_running())
            or (window is not None and window.alive())
            or (bridge is not None and bridge.running)
        )

    def _schedule_note(self, note: str, **changes: object) -> None:
        stamped = f"{datetime.now():%d/%m %H:%M} · {note}"
        settings = schedule.load_schedule(self.connection)
        schedule.save_schedule(self.connection, replace(settings, note=stamped, **changes))
        self._write_console(t("sch.log", note=note) + "\n")

    def _schedule_launch(self, now: datetime) -> bool:
        """One tanda: the scan window, unattended (automatic flow, connect by itself, skip failures)."""

        if self._schedule_run is not None or self._schedule_busy():
            self._write_console(t("sch.log", note=t("sch.note_busy")) + "\n")
            return False
        settings = schedule.load_schedule(self.connection)
        plan = schedule.plan_scheduled(self.connection, settings.scope, settings.batch)
        if plan is None:
            self._schedule_note(t("sch.note_nothing"))
            return False
        self._chrome_scan_open_window(plan, [], [], False)
        dialog = self._chrome_scan_window
        dialog.auto_var.set(True)
        dialog.skip_failed_var.set(True)  # set() does not save: the user's ticks stay as they were
        dialog.connect_var.set(True)
        dialog.ticked = {c.account_id for c in plan.candidates}
        dialog.refresh_options()
        self._schedule_run, self._schedule_started = dialog, now
        self._write_console(t("sch.log_start", count=len(plan.candidates)) + "\n")
        dialog.start_bridge()
        return True

    def _schedule_watch(self, now: datetime) -> None:
        """Give up on a Chrome that does not answer; when the tanda is over, close its window and note it."""

        dialog = self._schedule_run
        if dialog.alive() and dialog.running:
            if not dialog.connected:
                if now - self._schedule_started < schedule.CONNECT_TIMEOUT:
                    return
                dialog.end_bridge(aborted="not_connected")
            elif now - (dialog.last_event_at or self._schedule_started) >= schedule.PROGRESS_TIMEOUT:
                dialog.end_bridge(aborted="no_progress")
            else:
                return
        self._schedule_run = None
        failures = schedule.load_schedule(self.connection).failures
        if dialog.scan_aborted:
            # Instagram said stop (429, session, checkpoint) or the user did: nobody insists
            self._schedule_note(t("sch.note_aborted", reason=dialog.scan_aborted), enabled=False, failures=0)
        elif dialog.stopped_here:
            self._schedule_note(t("sch.note_stopped"), failures=0)
        elif dialog.outcome is None:
            failures += 1
            off = failures >= schedule.MAX_FAILURES
            self._schedule_note(t("sch.note_off" if off else "sch.note_no_chrome", count=failures),
                                failures=0 if off else failures, **({"enabled": False} if off else {}))
        else:
            self._schedule_note(dialog.outcome, failures=0)
        if dialog.alive():
            dialog.on_close()

    # ------------------------------------------------------------ window
    def _schedule_open(self) -> None:
        current = self._schedule_window
        if current is not None and current.winfo_exists():
            current.lift()
            return
        settings = schedule.load_schedule(self.connection)
        window = self._schedule_window = tk.Toplevel(self.root)
        window.title(t("sch.title"))
        window.transient(self.root)
        window.resizable(False, False)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        enabled = tk.BooleanVar(window, settings.enabled)
        times = tk.StringVar(window, settings.times)
        batch = tk.StringVar(window, str(settings.batch))
        labels = {t(f"sch.scope_{scope}"): scope for scope in schedule.SCOPES}
        scope = tk.StringVar(window, t(f"sch.scope_{settings.scope}"))
        status = tk.StringVar(window)

        ttk.Checkbutton(frame, text=t("sch.enabled"), variable=enabled).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frame, text=t("sch.times")).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(frame, textvariable=times, width=34).grid(row=1, column=1, sticky="w", pady=(8, 0))
        ttk.Label(frame, text=t("sch.batch")).grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Spinbox(frame, from_=1, to=50, textvariable=batch, width=6).grid(row=2, column=1, sticky="w", pady=(6, 0))
        ttk.Label(frame, text=t("sch.scope")).grid(row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Combobox(frame, textvariable=scope, values=list(labels), state="readonly", width=31).grid(
            row=3, column=1, sticky="w", pady=(6, 0))
        ttk.Label(frame, text=t("sch.help"), wraplength=460, justify=tk.LEFT, foreground="#555555").grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(frame, textvariable=status, wraplength=460, justify=tk.LEFT).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))

        def show() -> None:
            current_settings = schedule.load_schedule(self.connection)
            enabled.set(current_settings.enabled)
            upcoming = None
            if current_settings.enabled:
                upcoming = schedule.next_slot(schedule.parse_times(current_settings.times), datetime.now())
            lines = [t("sch.next", when=f"{upcoming:%d/%m %H:%M}") if upcoming else t("sch.off")]
            if current_settings.note:
                lines.append(t("sch.last", note=current_settings.note))
            status.set("\n".join(lines))

        def save() -> bool:
            try:
                parsed = schedule.parse_times(times.get())
            except ValueError as exc:
                status.set(t("sch.bad_time", text=str(exc)))
                return False
            if enabled.get() and not parsed:
                status.set(t("sch.no_times"))
                return False
            old = schedule.load_schedule(self.connection)
            size = int(batch.get()) if batch.get().isdigit() else schedule.DEFAULT_BATCH
            try:
                schedule.save_schedule(self.connection, replace(
                    old,
                    enabled=enabled.get(),
                    times=schedule.format_times(parsed),
                    batch=max(1, min(50, size)),
                    scope=labels[scope.get()],
                    # a slot already reached when saving is not launched
                    last_slot=max(old.last_slot, schedule.due_slot(parsed, datetime.now()) or ""),
                    failures=0,
                ))
            except sqlite3.Error as exc:
                status.set(str(exc))
                return False
            times.set(schedule.format_times(parsed))
            show()
            return True

        def run_now() -> None:
            if save():
                if self._schedule_launch(datetime.now()):
                    window.destroy()
                else:
                    show()
                    status.set(status.get() + "\n" + t("sch.not_started"))

        buttons = ttk.Frame(frame)
        buttons.grid(row=6, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text=t("sch.run_now"), command=run_now).pack(side=tk.LEFT)
        ttk.Button(buttons, text=t("sch.save"), command=save).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(buttons, text=t("chrome.close"), command=window.destroy).pack(side=tk.LEFT, padx=(6, 0))
        window.bind("<Escape>", lambda _e: window.destroy())
        show()
