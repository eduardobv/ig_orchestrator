"""What a worker takes into account to scan without the library (feat-uc4-13). No Tk, no network.

Two sources, read on top of ``media_index`` and never written into it: the state the main instance
sent (``remote_scan_state``) and what this instance has already downloaded. Both apply only on an
instance that is not ``MAIN``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from sqlite3 import Connection, OperationalError

# A URL in one of these will not be downloaded again, so it does not hold the cutoff back.
_FINAL = ("COMPLETED", "FAILED_FINAL")


@dataclass(frozen=True, slots=True)
class RemoteState:
    cutoff: int | None = None  # everything up to it has been seen by the sender
    known_ids: frozenset[int] = field(default_factory=frozenset)  # files it has
    done_ids: frozenset[int] = field(default_factory=frozenset)  # posts it completed
    story_ids: frozenset[int] = field(default_factory=frozenset)  # stories of the last 48 h it has
    owner_id: str = ""
    private: bool = False
    generated_at: str = ""
    source: str = ""


def is_worker(connection: Connection) -> bool:
    try:
        row = connection.execute("SELECT role FROM instances WHERE is_local = 1 LIMIT 1").fetchone()
    except OperationalError:
        return False
    return row is not None and str(row[0]) != "MAIN"


def has_received_state(connection: Connection) -> bool:
    """A worker that got the list of the main instance scans only the accounts in it (all active there)."""

    if not is_worker(connection):
        return False
    try:
        return connection.execute("SELECT 1 FROM remote_scan_state LIMIT 1").fetchone() is not None
    except OperationalError:  # nothing was ever applied
        return False


def _account(connection: Connection, username: str) -> tuple[str, list[str]]:
    """``(Instagram id, current and former names)`` of the account in this catalog."""

    row = connection.execute(
        "SELECT id, COALESCE(instagram_user_id, '') FROM catalog_accounts WHERE username = ? COLLATE NOCASE",
        (username,),
    ).fetchone()
    if row is None:
        return "", [username]
    try:
        former = connection.execute(
            "SELECT username FROM account_usernames WHERE catalog_account_id = ?", (row[0],)
        ).fetchall()
    except OperationalError:
        former = []
    return str(row[1]), [username, *(str(r[0]) for r in former)]


def _rows(connection: Connection, owner: str, names: list[str]) -> list[tuple]:
    """Entries of this account: by Instagram id or by name; the same name with another id is not it."""

    columns = "SELECT source, owner_id, payload FROM remote_scan_state"
    if owner:
        rows = connection.execute(columns + " WHERE owner_id = ?", (owner,)).fetchall()
        if rows:
            return rows
    marks = ",".join("?" * len(names))
    rows = connection.execute(columns + f" WHERE username IN ({marks})", names).fetchall()
    if not rows:  # renamed here after the sender last saw it: look among its former names
        folded = names[0].casefold()
        rows = [
            r for r in connection.execute(columns + " WHERE instr(lower(payload), ?) > 0", (f'"{folded}"',))
            if folded in {str(n).casefold() for n in json.loads(r[2]).get("former_usernames") or []}
        ]
    return [r for r in rows if not (owner and r[1] and str(r[1]) != owner)]


def remote_state(connection: Connection, username: str) -> RemoteState | None:
    """What was received about *username*; ``None`` on ``MAIN`` or when nothing arrived."""

    if not is_worker(connection):
        return None
    owner, names = _account(connection, username)
    try:
        rows = _rows(connection, owner, names)
    except OperationalError:  # nothing was ever applied
        return None
    if not rows:
        return None
    sent = []
    for source, _owner, payload in rows:
        entry = json.loads(payload)
        stamp = connection.execute(
            "SELECT value FROM app_settings WHERE key = ?", (f"exchange.scan_state_applied.{source}",)
        ).fetchone()
        sent.append((str(source), entry, str(stamp[0]) if stamp else ""))
    cutoffs = [int(e["cutoff"]) for _s, e, _g in sent if e.get("cutoff")]
    return RemoteState(
        cutoff=max(cutoffs, default=None),
        known_ids=frozenset(int(i) for _s, e, _g in sent for i in e.get("known_ids") or []),
        done_ids=frozenset(int(i) for _s, e, _g in sent for i in e.get("done_ids") or []),
        story_ids=frozenset(int(i) for _s, e, _g in sent for i in e.get("story_ids") or []),
        owner_id=next((str(e["owner_id"]) for _s, e, _g in sent if e.get("owner_id")), ""),
        private=any(e.get("private") for _s, e, _g in sent),
        generated_at=max(g for _s, _e, g in sent),
        source=", ".join(sorted({s for s, _e, _g in sent})),
    )


def advance_with_own_downloads(connection: Connection, account_id: int, cutoff: int) -> int:
    """Raise *cutoff* to the newest post this worker completed, never past a URL still to download."""

    from ig_orchestrator.chrome_scan.result import publication_key  # result imports this module

    if not is_worker(connection):
        return cutoff
    completed: set[int] = set()
    unfinished: set[int] = set()
    for url, code in connection.execute(
        "SELECT u.url, s.code FROM batch_urls u"
        " JOIN batch_url_statuses s ON s.id = u.status_id"
        " JOIN batch_accounts b ON b.id = u.batch_account_id WHERE b.catalog_account_id = ?",
        (account_id,),
    ):
        key = publication_key(str(url))
        if key is None:
            continue
        if code == "COMPLETED":
            completed.add(key[0])
        elif code not in _FINAL:
            unfinished.add(key[0])
    limit = min((m for m in unfinished - completed if m > cutoff), default=None)
    return max((m for m in completed if m > cutoff and (limit is None or m < limit)), default=cutoff)
