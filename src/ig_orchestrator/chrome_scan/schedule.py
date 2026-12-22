"""Scan by itself at set times, a batch of accounts each time (feat-gui-77). No Tk."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from sqlite3 import Connection, Error

from ig_orchestrator.chrome_scan.job import MAX_ACCOUNTS_LIMIT, JobOptions, JobPlan, plan_job
from ig_orchestrator.chrome_scan.store import load_scanned_settings, recently_scanned

SCOPE_ALL = "all"
SCOPE_FAVORITES = "favorites"
SCOPES = (SCOPE_ALL, SCOPE_FAVORITES)
DEFAULT_BATCH = 25
# A slot missed by more than this (app closed, or busy all along) is dropped, not caught up.
GRACE = timedelta(minutes=60)
CONNECT_TIMEOUT = timedelta(minutes=2)
PROGRESS_TIMEOUT = timedelta(minutes=60)
MAX_FAILURES = 2  # tandas in a row without Chrome answering before the schedule turns itself off

_PREFIX = "chrome.schedule."


@dataclass(frozen=True, slots=True)
class ScheduleSettings:
    enabled: bool = False
    times: str = ""  # "03:00, 15:00"
    batch: int = DEFAULT_BATCH
    scope: str = SCOPE_ALL
    last_slot: str = ""  # "YYYY-MM-DD HH:MM" already taken
    note: str = ""  # what happened last
    failures: int = 0


def parse_times(text: str) -> list[tuple[int, int]]:
    """``"3:00, 15:30"`` -> sorted (hour, minute); ValueError on anything else."""

    found: set[tuple[int, int]] = set()
    for part in re.split(r"[,;\s]+", text.strip()):
        if not part:
            continue
        match = re.fullmatch(r"(\d{1,2}):(\d{2})", part)
        if match is None or int(match[1]) > 23 or int(match[2]) > 59:
            raise ValueError(part)
        found.add((int(match[1]), int(match[2])))
    return sorted(found)


def format_times(times: list[tuple[int, int]]) -> str:
    return ", ".join(f"{h:02d}:{m:02d}" for h, m in times)


def _slots(times: list[tuple[int, int]], now: datetime) -> list[datetime]:
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return sorted(today + timedelta(days=d, hours=h, minutes=m) for d in (-1, 0, 1) for h, m in times)


def due_slot(times: list[tuple[int, int]], now: datetime) -> str | None:
    """The latest slot reached less than ``GRACE`` ago, as its key."""

    due = [s for s in _slots(times, now) if s <= now < s + GRACE]
    return due[-1].strftime("%Y-%m-%d %H:%M") if due else None


def next_slot(times: list[tuple[int, int]], now: datetime) -> datetime | None:
    return next((s for s in _slots(times, now) if s > now), None)


def load_schedule(connection: Connection) -> ScheduleSettings:
    try:
        rows = connection.execute("SELECT key, value FROM app_settings WHERE key LIKE ?", (_PREFIX + "%",))
        values = {str(r[0])[len(_PREFIX):]: str(r[1]) for r in rows}
    except Error:
        return ScheduleSettings()

    def number(key: str, default: int) -> int:
        text = values.get(key, "")
        return int(text) if text.isdigit() else default

    scope = values.get("scope", SCOPE_ALL)
    return ScheduleSettings(
        enabled=values.get("enabled") == "1",
        times=values.get("times", ""),
        batch=max(1, min(MAX_ACCOUNTS_LIMIT, number("batch", DEFAULT_BATCH))),
        scope=scope if scope in SCOPES else SCOPE_ALL,
        last_slot=values.get("last_slot", ""),
        note=values.get("note", ""),
        failures=number("failures", 0),
    )


def save_schedule(connection: Connection, settings: ScheduleSettings) -> None:
    for name in ScheduleSettings.__slots__:
        value = getattr(settings, name)
        text = ("1" if value else "0") if isinstance(value, bool) else str(value)
        connection.execute(
            "INSERT INTO app_settings (key, value, value_type, updated_at) VALUES (?, ?, 'STRING', datetime('now'))"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (_PREFIX + name, text),
        )
    connection.commit()


def _last_attempts(connection: Connection) -> dict[str, str]:
    """Like ``store.last_scans`` but errors count: a failing account must not take a place every time."""

    rows = connection.execute(
        "SELECT lower(username), MAX(scanned_at) FROM chrome_scan_job_accounts"
        " WHERE scanned_at IS NOT NULL AND status <> 'PENDING' GROUP BY lower(username)"
    ).fetchall()
    return {str(r[0]).casefold(): str(r[1]) for r in rows}


def plan_scheduled(connection: Connection, scope: str, batch: int, options: JobOptions | None = None) -> JobPlan | None:
    """The accounts scanned longest ago (never scanned first), without those scanned recently."""

    options = options or JobOptions()
    if scope == SCOPE_FAVORITES:
        everything = plan_job(connection, favorites=True, options=options)
    else:
        ids = [int(r[0]) for r in connection.execute("SELECT id FROM catalog_accounts")]
        everything = plan_job(connection, account_ids=ids, options=options) if ids else None
    if everything is None:
        return None
    recent = recently_scanned(connection, load_scanned_settings(connection).hours)
    last = _last_attempts(connection)
    waiting = [c for c in everything.candidates if c.username.casefold() not in recent]
    waiting.sort(key=lambda c: (last.get(c.username.casefold(), ""), c.username.casefold()))
    picked = [c.account_id for c in waiting[:batch]]
    if not picked:
        return None
    plan = plan_job(connection, account_ids=picked, options=options)
    plan.chosen = [c.account_id for c in plan.candidates]
    return plan
