"""Scheduled scan in batches (feat-gui-77)."""

from __future__ import annotations

import tkinter as tk
from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from ig_orchestrator.chrome_scan import launch, schedule
from ig_orchestrator.gui.chrome_scan.schedule_dialog import ScanScheduleMixin
from ig_orchestrator.gui.i18n import load_language
from test_scan_jobs import _App, env  # noqa: F401

AT = datetime(2026, 12, 22, 15, 10)


def test_times_are_parsed_and_wrong_ones_rejected() -> None:
    assert schedule.parse_times("15:00, 3:05;15:00") == [(3, 5), (15, 0)]
    assert schedule.format_times([(3, 5)]) == "03:05"
    for bad in ("24:00", "3", "03:60", "noon"):
        with pytest.raises(ValueError):
            schedule.parse_times(bad)


def test_a_slot_is_due_for_an_hour_only() -> None:
    times = [(15, 0), (23, 30)]
    assert schedule.due_slot(times, AT) == "2026-12-22 15:00"
    assert schedule.due_slot(times, AT.replace(hour=16, minute=0)) is None
    assert schedule.due_slot(times, datetime(2026, 12, 23, 0, 10)) == "2026-12-22 23:30"
    assert schedule.next_slot(times, AT) == datetime(2026, 12, 22, 23, 30)


def _scanned(conn, username: str, stamp: str) -> None:
    conn.execute("UPDATE chrome_scan_job_accounts SET status = 'ERROR', scanned_at = ? WHERE username = ?",
                 (stamp, username))


def test_the_tanda_takes_the_accounts_waiting_longest(env) -> None:
    conn, _db, _folder, _ids = env
    first = schedule.plan_scheduled(conn, schedule.SCOPE_ALL, 2)
    assert [c.username for c in first.selected] == ["ana", "bea"]
    from ig_orchestrator.chrome_scan.store import create_scan_job

    create_scan_job(conn, first)
    _scanned(conn, "ana", "2020-01-02T00:00:00")  # a failed scan counts too
    _scanned(conn, "bea", "2020-01-01T00:00:00")
    assert sorted(c.username for c in schedule.plan_scheduled(conn, "all", 2).selected) == ["cris", "dani"]
    assert {c.username for c in schedule.plan_scheduled(conn, "all", 3).selected} == {"cris", "dani", "bea"}
    assert schedule.plan_scheduled(conn, schedule.SCOPE_FAVORITES, 5) is None


class _Scheduled(ScanScheduleMixin, _App):
    pass


@pytest.fixture()
def app(env, monkeypatch):
    conn, db, _folder, _ids = env
    load_language("es")
    monkeypatch.setattr(launch, "open_scan_tab", lambda code: True)
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    scheduled = _Scheduled(conn, db, root)
    schedule.save_schedule(conn, schedule.ScheduleSettings(enabled=True, times="15:00", batch=2))
    yield scheduled
    bridge = getattr(scheduled, "_chrome_bridge", None)
    if bridge is not None:
        bridge.stop(notify=False)
    root.destroy()


def test_a_due_slot_scans_once_without_touching_the_saved_ticks(app) -> None:
    app._schedule_check(AT)
    dialog = app._schedule_run
    assert dialog.running and len(dialog.plan.selected) == 2
    assert dialog.auto_var.get() and dialog.skip_failed_var.get()
    assert not launch.load_flag(app.connection, launch.SKIP_FAILED_SETTING)
    assert schedule.load_schedule(app.connection).last_slot == "2026-12-22 15:00"


def test_busy_app_puts_the_tanda_off(app) -> None:
    app.process_runner = type("Busy", (), {"is_running": lambda self: True})()
    app._schedule_check(AT)
    assert app._schedule_run is None and schedule.load_schedule(app.connection).last_slot == ""


def test_two_silent_chromes_turn_the_schedule_off(app) -> None:
    for day in (0, 1):
        now = AT + timedelta(days=day)
        app._schedule_check(now)
        dialog = app._schedule_run
        app._schedule_check(now + schedule.CONNECT_TIMEOUT)
        assert app._schedule_run is None and not dialog.alive()
        assert schedule.load_schedule(app.connection).enabled is (day == 0)


def test_an_aborted_scan_turns_the_schedule_off(app) -> None:
    app._schedule_check(AT)
    dialog = app._schedule_run
    dialog.end_bridge()
    dialog.auto_continue("rate_limited", 0)
    app._schedule_check(AT)
    settings = schedule.load_schedule(app.connection)
    assert not settings.enabled and "rate_limited" in settings.note and not dialog.alive()


def test_a_finished_tanda_is_noted_and_the_schedule_goes_on(app) -> None:
    app._schedule_check(AT)
    dialog = app._schedule_run
    dialog.end_bridge()
    dialog.auto_stop("chrome.auto_stop_nothing")
    app._schedule_check(AT)
    settings = schedule.load_schedule(app.connection)
    assert settings.enabled and settings.failures == 0 and settings.note and not dialog.alive()


def test_the_window_saves_and_does_not_launch_a_slot_already_reached(app) -> None:
    schedule.save_schedule(app.connection, replace(schedule.ScheduleSettings(), times=""))
    app._schedule_open()
    window = app._schedule_window
    widgets = window.winfo_children()[0].winfo_children()
    check, entry = widgets[0], widgets[2]
    now = datetime.now()
    entry.delete(0, tk.END)
    entry.insert(0, f"{now:%H:%M}")
    check.invoke()
    widgets[-1].winfo_children()[1].invoke()  # Guardar
    settings = schedule.load_schedule(app.connection)
    assert settings.enabled and settings.times == f"{now:%H:%M}" and settings.last_slot
    app._schedule_check(datetime.now())
    assert app._schedule_run is None
    window.destroy()

def test_disconnecting_by_hand_is_not_a_chrome_failure(app) -> None:
    app._schedule_check(AT)
    app._schedule_run.disconnect()
    app._schedule_check(AT)
    settings = schedule.load_schedule(app.connection)
    assert settings.enabled and settings.failures == 0
