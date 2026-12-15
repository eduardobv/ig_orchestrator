"""Saved Chrome scan jobs (feat-gui-50; no Tk, no network).

A *scan job* is what «Preparar escaneo en Chrome» shows in its table: every candidate account of the
selection, which ones are ticked and how far the scan went. It lives in SQLite (GUI base only) so it
can be stopped, turned into a batch with what was scanned so far, reopened later and continued with
the accounts still pending.

* ``chrome_scan_jobs``: one row per scan job (``job_id`` = id of its first run).
* ``chrome_scan_job_accounts``: one row per account of the job, with the per-account result.
* ``chrome_scan_runs``: each time the job goes to Chrome (bridge or clipboard). A run has its own
  ``ig-scan-job/1`` id (``<job_id>`` for the first, ``<job_id>-r2``… later) and job file, so a result
  pasted by hand still finds its scan job.

The result of an account is stored as soon as it arrives (bridge progress, final result or a pasted
result); the dialog only redraws its table at the end or when Chrome stops.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from sqlite3 import Connection

from ig_orchestrator.chrome_scan.job import Candidate, JobPlan
from ig_orchestrator.chrome_scan.result import (
    OK_STATUS,
    AccountResult,
    ScanResult,
    is_interrupted,
    parse_account,
    plan_import,
    private_downloads_json,
)
from ig_orchestrator.chrome_scan.schema import ensure_chrome_scan_schema  # noqa: F401 - re-exported

# Scan job states
PREPARED = "PREPARED"  # saved, never sent to Chrome
RUNNING = "RUNNING"  # a run is out (bridge waiting/connected or job copied to the clipboard)
STOPPED = "STOPPED"  # the last run ended early (🛑 in Chrome, abort, bridge closed)
FINISHED = "FINISHED"  # the last run finished every account it carried

# Account row statuses: the ``ig-scan-result/1`` statuses plus PENDING (not scanned yet)
PENDING = "PENDING"

SCANNED_HOURS_KEY = "chrome.scanned_hours"
SCANNED_HIGHLIGHT_KEY = "chrome.scanned_highlight"
SCANNED_COLOR_KEY = "ui.color_scanned_fg"
DEFAULT_SCANNED_HOURS = 12
DEFAULT_SCANNED_COLOR = "#1565c0"


def _now(now: datetime | None = None) -> str:
    return (now or datetime.now()).strftime("%Y-%m-%dT%H:%M:%S")


# --------------------------------------------------------------------------- rows
@dataclass(slots=True)
class ScanJobInfo:
    id: int
    job_id: str
    source_kind: str
    source_path: str
    state: str
    runs: int
    created_at: str
    updated_at: str
    total: int = 0
    scanned: int = 0
    pending_selected: int = 0
    in_batch: int = 0

    @property
    def label(self) -> str:
        return self.source_path or self.source_kind


@dataclass(slots=True)
class ScanAccountRow:
    id: int
    position: int
    account_id: int | None
    username: str
    folder_rel: str
    selected: bool
    status: str
    run_job_id: str
    scanned_at: str
    stories_downloaded: int
    stories_skipped: int
    urls_post: int
    urls_reel: int
    on_disk: int
    notes: str
    has_result: bool
    batch_id: int | None
    batch_name: str

    @property
    def processed(self) -> bool:
        return self.status != PENDING

    @property
    def stories_found(self) -> bool:
        return (self.stories_downloaded + self.stories_skipped) > 0


_ROW_SQL = """
    SELECT id, position, account_id, username, folder_rel, selected, status, COALESCE(run_job_id, ''),
           COALESCE(scanned_at, ''), stories_downloaded, stories_skipped, urls_post, urls_reel, on_disk,
           notes, result_json IS NOT NULL, batch_id, COALESCE(batch_name, '')
    FROM chrome_scan_job_accounts
"""


def _row(values) -> ScanAccountRow:
    return ScanAccountRow(
        id=int(values[0]),
        position=int(values[1]),
        account_id=int(values[2]) if values[2] is not None else None,
        username=str(values[3]),
        folder_rel=str(values[4]),
        selected=bool(values[5]),
        status=str(values[6]),
        run_job_id=str(values[7]),
        scanned_at=str(values[8]),
        stories_downloaded=int(values[9]),
        stories_skipped=int(values[10]),
        urls_post=int(values[11]),
        urls_reel=int(values[12]),
        on_disk=int(values[13]),
        notes=str(values[14] or ""),
        has_result=bool(values[15]),
        batch_id=int(values[16]) if values[16] is not None else None,
        batch_name=str(values[17]),
    )


def load_rows(connection: Connection, scan_job_id: int) -> list[ScanAccountRow]:
    rows = connection.execute(_ROW_SQL + " WHERE scan_job_id = ? ORDER BY position", (scan_job_id,)).fetchall()
    return [_row(r) for r in rows]


def _folder_rel(candidate: Candidate) -> str:
    rel = candidate.rel_path.replace("/", "\\")
    return rel.rsplit("\\", 1)[0] if "\\" in rel else ""


# ----------------------------------------------------------------------- scan jobs
def create_scan_job(connection: Connection, plan: JobPlan, *, now: datetime | None = None) -> int:
    """Save *plan* (every candidate, ticked or not) as a new scan job; ``plan.job_id`` may get a suffix."""

    stamp = _now(now)
    base, number = plan.job_id, 2
    taken = {
        str(r[0])
        for r in connection.execute(
            "SELECT job_id FROM chrome_scan_jobs WHERE job_id = ? OR job_id LIKE ?", (base, base + "-%")
        )
    }
    while plan.job_id in taken:
        plan.job_id = f"{base}-{number}"
        number += 1
    cursor = connection.execute(
        "INSERT INTO chrome_scan_jobs (job_id, source_kind, source_path, state, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (plan.job_id, plan.source_kind, plan.source_path, PREPARED, stamp, stamp),
    )
    scan_job_id = int(cursor.lastrowid)
    chosen = {c.account_id for c in plan.selected}
    for position, candidate in enumerate(plan.candidates):
        connection.execute(
            "INSERT INTO chrome_scan_job_accounts (scan_job_id, position, account_id, username, folder_rel, selected)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (scan_job_id, position, candidate.account_id, candidate.username, _folder_rel(candidate),
             int(candidate.account_id in chosen)),
        )
    connection.commit()
    return scan_job_id


def add_candidates(connection: Connection, scan_job_id: int, candidates: list[Candidate]) -> None:
    """Rows for candidates the job does not have yet (after a disk sync gave them files)."""

    known = {
        str(r[0]).casefold()
        for r in connection.execute("SELECT username FROM chrome_scan_job_accounts WHERE scan_job_id = ?", (scan_job_id,))
    }
    position = int(
        connection.execute(
            "SELECT COALESCE(MAX(position), -1) FROM chrome_scan_job_accounts WHERE scan_job_id = ?", (scan_job_id,)
        ).fetchone()[0]
    )
    for candidate in candidates:
        if candidate.username.casefold() in known:
            continue
        position += 1
        connection.execute(
            "INSERT INTO chrome_scan_job_accounts (scan_job_id, position, account_id, username, folder_rel)"
            " VALUES (?, ?, ?, ?, ?)",
            (scan_job_id, position, candidate.account_id, candidate.username, _folder_rel(candidate)),
        )
    connection.commit()


def start_run(
    connection: Connection, scan_job_id: int, plan: JobPlan, *, mode: str = "bridge", now: datetime | None = None
) -> str:
    """Register a run of the ticked accounts; sets ``plan.job_id`` to the run id and returns it."""

    stamp = _now(now)
    job_id, runs = connection.execute(
        "SELECT job_id, runs FROM chrome_scan_jobs WHERE id = ?", (scan_job_id,)
    ).fetchone()
    run_job_id = str(job_id) if int(runs) == 0 else f"{job_id}-r{int(runs) + 1}"
    plan.job_id = run_job_id
    selected = plan.selected
    sent = {c.username.casefold() for c in selected}
    chosen = {c.account_id for c in selected}
    connection.execute(
        "INSERT OR REPLACE INTO chrome_scan_runs (run_job_id, scan_job_id, mode, accounts, started_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (run_job_id, scan_job_id, mode, len(selected), stamp),
    )
    for row in load_rows(connection, scan_job_id):
        connection.execute(
            "UPDATE chrome_scan_job_accounts SET selected = ?, run_job_id = CASE WHEN ? THEN ? ELSE run_job_id END"
            " WHERE id = ?",
            (int(row.account_id in chosen), int(row.username.casefold() in sent), run_job_id, row.id),
        )
    connection.execute(
        "UPDATE chrome_scan_jobs SET state = ?, runs = runs + 1, options_json = ?, updated_at = ? WHERE id = ?",
        (RUNNING, json.dumps(plan.to_dict()["options"]), stamp, scan_job_id),
    )
    connection.commit()
    return run_job_id


def remove_pending_accounts(connection: Connection, scan_job_id: int, usernames: list[str]) -> int:
    """Take accounts out of a saved scan job (feat-gui-55). Only rows still ``PENDING`` are removed."""

    removed = 0
    for username in usernames:
        cursor = connection.execute(
            "DELETE FROM chrome_scan_job_accounts WHERE scan_job_id = ? AND status = ? AND username = ? COLLATE NOCASE",
            (scan_job_id, PENDING, username),
        )
        removed += cursor.rowcount
    connection.commit()
    return removed


def save_selection(connection: Connection, scan_job_id: int, account_ids: list[int]) -> None:
    chosen = set(account_ids)
    for row in load_rows(connection, scan_job_id):
        connection.execute(
            "UPDATE chrome_scan_job_accounts SET selected = ? WHERE id = ?", (int(row.account_id in chosen), row.id)
        )
    connection.commit()


def scan_job_for_run(connection: Connection, run_job_id: str) -> int | None:
    row = connection.execute("SELECT scan_job_id FROM chrome_scan_runs WHERE run_job_id = ?", (run_job_id,)).fetchone()
    return int(row[0]) if row else None


def _counts(connection: Connection, account: AccountResult) -> tuple[int, int, int]:
    """New post URLs, new reel URLs (not on disk) and URLs already on disk of an OK account."""

    if account.status != OK_STATUS:
        return 0, 0, 0
    plan = plan_import(connection, ScanResult("", None, "", "", [account]))
    item = plan.accounts[0] if plan.accounts else None
    if item is None:
        return 0, 0, 0
    reels = sum(1 for url in item.urls if "/reel/" in url)
    return len(item.urls) - reels, reels, item.already_on_disk


def record_account(
    connection: Connection,
    run_job_id: str,
    account: AccountResult,
    *,
    aborted: str | None = None,
    now: datetime | None = None,
    commit: bool = True,
) -> bool:
    """Store one account result of a run. False when the run or the account is not in a scan job."""

    scan_job_id = scan_job_for_run(connection, run_job_id)
    if scan_job_id is None:
        return False
    row = connection.execute(
        "SELECT id FROM chrome_scan_job_accounts WHERE scan_job_id = ? AND username = ? COLLATE NOCASE",
        (scan_job_id, account.username),
    ).fetchone()
    if row is None:
        return False
    notes = "; ".join(account.notes)
    if is_interrupted(account, aborted):
        connection.execute(
            "UPDATE chrome_scan_job_accounts SET status = ?, notes = ? WHERE id = ?", (PENDING, notes, row[0])
        )
    else:
        posts, reels, on_disk = _counts(connection, account)
        connection.execute(
            """
            UPDATE chrome_scan_job_accounts
            SET status = ?, scanned_at = ?, stories_downloaded = ?, stories_skipped = ?, urls_post = ?,
                urls_reel = ?, on_disk = ?, notes = ?, result_json = ?, run_job_id = ?, batch_id = NULL,
                batch_name = NULL
            WHERE id = ?
            """,
            (
                account.status,
                _now(now),
                account.stories_downloaded,
                account.stories_skipped,
                posts,
                reels,
                on_disk,
                notes,
                json.dumps(_account_json(account), ensure_ascii=False),
                run_job_id,
                row[0],
            ),
        )
    connection.execute("UPDATE chrome_scan_jobs SET updated_at = ? WHERE id = ?", (_now(now), scan_job_id))
    if commit:
        connection.commit()
    return True


def _account_json(account: AccountResult) -> dict:
    return {
        "username": account.username,
        "status": account.status,
        "owner_id_seen": account.owner_id_seen,
        "current_username": account.current_username,
        "urls": list(account.urls),
        "gaps": list(account.gaps),
        "stories": {"downloaded": account.stories_downloaded, "skipped": account.stories_skipped,
                    "dir": account.stories_dir},
        "liked": account.liked,
        "notes": list(account.notes),
        "private_downloads": private_downloads_json(account),
    }


def record_result(connection: Connection, scan: ScanResult, *, now: datetime | None = None) -> int | None:
    """Store a final (or partial) result of a run and close the run. Returns the scan job id or None."""

    scan_job_id = scan_job_for_run(connection, scan.job_id)
    if scan_job_id is None:
        return None
    for account in scan.accounts:
        record_account(connection, scan.job_id, account, aborted=scan.aborted, now=now, commit=False)
    finish_run(connection, scan.job_id, scan.aborted, now=now)
    return scan_job_id


def finish_run(connection: Connection, run_job_id: str, aborted: str | None, *, now: datetime | None = None) -> None:
    """Close a run (also when the bridge was closed without a result: *aborted* says why)."""

    scan_job_id = scan_job_for_run(connection, run_job_id)
    if scan_job_id is None:
        return
    stamp = _now(now)
    connection.execute(
        "UPDATE chrome_scan_runs SET finished_at = COALESCE(finished_at, ?), aborted = ? WHERE run_job_id = ?",
        (stamp, aborted, run_job_id),
    )
    left = connection.execute(
        "SELECT COUNT(*) FROM chrome_scan_job_accounts WHERE scan_job_id = ? AND run_job_id = ? AND status = ?",
        (scan_job_id, run_job_id, PENDING),
    ).fetchone()[0]
    state = STOPPED if aborted or left else FINISHED
    connection.execute(
        "UPDATE chrome_scan_jobs SET state = ?, updated_at = ? WHERE id = ?", (state, stamp, scan_job_id)
    )
    connection.commit()


def list_scan_jobs(connection: Connection) -> list[ScanJobInfo]:
    rows = connection.execute(
        """
        SELECT j.id, j.job_id, j.source_kind, j.source_path, j.state, j.runs, j.created_at, j.updated_at,
               COUNT(a.id),
               SUM(CASE WHEN a.status != 'PENDING' THEN 1 ELSE 0 END),
               SUM(CASE WHEN a.status = 'PENDING' AND a.selected = 1 THEN 1 ELSE 0 END),
               SUM(CASE WHEN a.batch_id IS NOT NULL THEN 1 ELSE 0 END)
        FROM chrome_scan_jobs j
        LEFT JOIN chrome_scan_job_accounts a ON a.scan_job_id = j.id
        GROUP BY j.id
        ORDER BY j.updated_at DESC, j.id DESC
        """
    ).fetchall()
    return [
        ScanJobInfo(
            id=int(r[0]), job_id=str(r[1]), source_kind=str(r[2]), source_path=str(r[3]), state=str(r[4]),
            runs=int(r[5]), created_at=str(r[6]), updated_at=str(r[7]), total=int(r[8] or 0),
            scanned=int(r[9] or 0), pending_selected=int(r[10] or 0), in_batch=int(r[11] or 0),
        )
        for r in rows
    ]


def load_scan_job(connection: Connection, scan_job_id: int) -> ScanJobInfo | None:
    for info in list_scan_jobs(connection):
        if info.id == scan_job_id:
            return info
    return None


def delete_scan_job(connection: Connection, scan_job_id: int) -> None:
    connection.execute("DELETE FROM chrome_scan_runs WHERE scan_job_id = ?", (scan_job_id,))
    connection.execute("DELETE FROM chrome_scan_job_accounts WHERE scan_job_id = ?", (scan_job_id,))
    connection.execute("DELETE FROM chrome_scan_jobs WHERE id = ?", (scan_job_id,))
    connection.commit()


# ------------------------------------------------------------------- batch from rows
def stored_scan(connection: Connection, scan_job_id: int, *, only_without_batch: bool = True) -> ScanResult:
    """The scanned accounts of a job as a ``ScanResult`` (what «Crear lote» imports)."""

    row = connection.execute("SELECT job_id FROM chrome_scan_jobs WHERE id = ?", (scan_job_id,)).fetchone()
    sql = "SELECT result_json FROM chrome_scan_job_accounts WHERE scan_job_id = ? AND result_json IS NOT NULL"
    if only_without_batch:
        sql += " AND batch_id IS NULL"
    accounts: list[AccountResult] = []
    for (raw,) in connection.execute(sql + " ORDER BY position", (scan_job_id,)).fetchall():
        try:
            accounts.append(parse_account(json.loads(raw)))
        except (ValueError, TypeError):
            continue
    return ScanResult(job_id=str(row[0]) if row else "", aborted=None, started_at="", finished_at="", accounts=accounts)


def mark_batch(connection: Connection, scan_job_id: int, usernames: list[str], batch_id: int, batch_name: str) -> None:
    for username in usernames:
        connection.execute(
            "UPDATE chrome_scan_job_accounts SET batch_id = ?, batch_name = ?"
            " WHERE scan_job_id = ? AND username = ? COLLATE NOCASE",
            (batch_id, batch_name, scan_job_id, username),
        )
    connection.commit()


# ------------------------------------------------------------------ deleted accounts
def deleted_usernames(connection: Connection) -> set[str]:
    """Usernames (casefold) already marked as deleted in the catalog (feat-gui-54)."""

    rows = connection.execute(
        "SELECT a.username FROM catalog_accounts a JOIN catalog_account_statuses s ON s.id = a.status_id"
        " WHERE s.code = 'DELETED'"
    ).fetchall()
    return {str(r[0]).casefold() for r in rows}


# ------------------------------------------------------------------ scanned recently
def last_scans(connection: Connection) -> dict[str, str]:
    """``username (casefold) -> last scanned_at`` over every scan job (errors and pending excluded)."""

    rows = connection.execute(
        "SELECT username, MAX(scanned_at) FROM chrome_scan_job_accounts"
        " WHERE scanned_at IS NOT NULL AND status NOT IN ('PENDING', 'ERROR') GROUP BY lower(username)"
    ).fetchall()
    return {str(r[0]).casefold(): str(r[1]) for r in rows}


def recently_scanned(connection: Connection, hours: int, *, now: datetime | None = None) -> set[str]:
    """Usernames (casefold) scanned in Chrome in the last *hours* (0 = none)."""

    if hours <= 0:
        return set()
    limit = _now((now or datetime.now()) - timedelta(hours=hours))
    try:
        return {user for user, stamp in last_scans(connection).items() if stamp >= limit}
    except Exception:  # noqa: BLE001 - a v1 base or a base without the table: nothing is highlighted
        return set()


def default_selection(
    candidates: list[Candidate],
    limit: int,
    *,
    recent: set[str],
    processed: set[str] | None = None,
) -> list[int]:
    """Ticked by default: the first *limit* candidates not scanned recently nor already in this job."""

    processed = processed or set()
    chosen: list[int] = []
    for candidate in candidates:
        key = candidate.username.casefold()
        if key in recent or key in processed:
            continue
        chosen.append(candidate.account_id)
        if len(chosen) >= limit:
            break
    return chosen


# ------------------------------------------------------------------------- settings
@dataclass(frozen=True, slots=True)
class ScannedSettings:
    highlight: bool = True
    hours: int = DEFAULT_SCANNED_HOURS
    color: str = DEFAULT_SCANNED_COLOR


def _setting(connection: Connection, key: str) -> str | None:
    try:
        row = connection.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    except Exception:  # noqa: BLE001 - v1 base
        return None
    return None if row is None else str(row[0])


def load_scanned_settings(connection: Connection) -> ScannedSettings:
    highlight = _setting(connection, SCANNED_HIGHLIGHT_KEY)
    hours = _setting(connection, SCANNED_HOURS_KEY)
    color = _setting(connection, SCANNED_COLOR_KEY)
    try:
        hours_value = max(0, min(24 * 30, int(hours))) if hours not in (None, "") else DEFAULT_SCANNED_HOURS
    except ValueError:
        hours_value = DEFAULT_SCANNED_HOURS
    return ScannedSettings(
        highlight=highlight not in {"0", "false"},
        hours=hours_value,
        color=color if color and color.startswith("#") else DEFAULT_SCANNED_COLOR,
    )


def save_scanned_settings(connection: Connection, settings: ScannedSettings) -> None:
    for key, value, kind in (
        (SCANNED_HIGHLIGHT_KEY, "1" if settings.highlight else "0", "BOOLEAN"),
        (SCANNED_HOURS_KEY, str(settings.hours), "INTEGER"),
        (SCANNED_COLOR_KEY, settings.color, "TEXT"),
    ):
        connection.execute(
            "INSERT INTO app_settings (key, value, value_type, updated_at) VALUES (?, ?, ?, datetime('now'))"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (key, value, kind),
        )
    connection.commit()


def highlighted_usernames(connection: Connection, *, now: datetime | None = None) -> tuple[set[str], str]:
    """What the catalog paints: usernames scanned recently and the text colour (empty set when off)."""

    settings = load_scanned_settings(connection)
    if not settings.highlight:
        return set(), settings.color
    return recently_scanned(connection, settings.hours, now=now), settings.color
