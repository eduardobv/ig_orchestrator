"""Discarded media travels from the main instance to the workers (feat-uc4-10). No Tk.

The main instance writes ``discards_<instance>.json`` in each worker's shared folder with the
**whole** list of its discards; the worker replaces what it had received from that instance.
So a restore is simply an entry that is no longer there, and reading twice changes nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from ig_orchestrator.db.discarded import ARRIVED, REMOTE
from ig_orchestrator.db.instances_repository import Instance, InstanceRepository
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.exchange.inbox_scan import long_path
from ig_orchestrator.exchange.publish import local_exchange_root
from ig_orchestrator.logging_config import get_logger
from ig_orchestrator.media_viewer.files import file_kind, media_id_of

FORMAT = "ig_orchestrator.discards"
FORMAT_VERSION = "1"
PREFIX = "discards_"
SENT_SETTING = "exchange.discards_sent"
APPLIED_SETTING = "exchange.discards_applied."  # + source instance

NEW, SAME, OLDER, INVALID = "new", "same", "older", "invalid"

logger = get_logger()
_LOCK = threading.Lock()  # two automatic triggers must not write the same file at once


class DiscardSyncError(ValueError):
    """This instance cannot send or apply (``code``: no_instance, not_main, no_exchange)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(slots=True)
class Snapshot:
    data: dict
    present: int = 0  # marks left out because this instance still has the media

    @property
    def count(self) -> int:
        return len(self.data["discards"])


@dataclass(slots=True)
class SendResult:
    count: int = 0
    present: int = 0
    written: list[str] = field(default_factory=list)  # instance names
    errors: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Incoming:
    path: Path
    status: str
    source: str = ""
    generated_at: str = ""
    received: int = 0
    added: int = 0
    removed: int = 0
    unassigned: int = 0  # same username, other Instagram id: exact media id only
    data: dict = field(default_factory=dict)

    @property
    def applicable(self) -> bool:
        return self.status in (NEW, SAME)


def file_name(instance: str) -> str:
    return PREFIX + (re.sub(r"[^A-Za-z0-9._-]+", "_", instance).strip("._") or "pkg") + ".json"


def _local(conn: sqlite3.Connection) -> Instance:
    local = InstanceRepository(conn).get_local()
    if local is None:
        raise DiscardSyncError("no_instance")
    return local


def targets(conn: sqlite3.Connection) -> list[Instance]:
    return [
        i for i in InstanceRepository(conn).list()
        if not i.is_local and i.role == "WORKER" and i.exchange_path
    ]


# ------------------------------------------------------------------ settings
def read_setting(conn: sqlite3.Connection, key: str) -> str:
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return str(row[0]) if row else ""


def _write_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO app_settings (key, value, value_type, updated_at) VALUES (?, ?, 'TEXT', datetime('now'))"
        " ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (key, value),
    )


# ------------------------------------------------------------------ accounts
def _account(conn: sqlite3.Connection, username: str) -> tuple[int, str, str] | None:
    """``(id, current username, Instagram id)`` by current or former name."""

    row = conn.execute(
        "SELECT id, username, COALESCE(instagram_user_id, '') FROM catalog_accounts"
        " WHERE username = ? COLLATE NOCASE",
        (username,),
    ).fetchone()
    if row is None:
        row = conn.execute(
            "SELECT a.id, a.username, COALESCE(a.instagram_user_id, '') FROM account_usernames u"
            " JOIN catalog_accounts a ON a.id = u.catalog_account_id WHERE u.username = ? ORDER BY a.id",
            (username,),
        ).fetchone()
    return None if row is None else (int(row[0]), str(row[1]), str(row[2]))


def _former_names(conn: sqlite3.Connection, account_id: int, current: str) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT username FROM account_usernames WHERE catalog_account_id = ?", (account_id,)
    ).fetchall()
    return [str(r[0]) for r in rows if str(r[0]).casefold() != current.casefold()]


# ------------------------------------------------------------------ send
class _Downloads:
    """Media ids still in the download folder, per account folder (``''``: loose in the root)."""

    def __init__(self, root: Path | str | None) -> None:
        self.root = Path(root) if root else None
        self._cache: dict[str, set[str]] = {}

    def ids(self, folder: str) -> set[str]:
        key = folder.casefold()
        if key not in self._cache:
            self._cache[key] = self._read(folder)
        return self._cache[key]

    def _read(self, folder: str) -> set[str]:
        if self.root is None or not self.root.is_dir():
            return set()
        if folder:
            names = [n for _, _, files in os.walk(self.root / folder) for n in files]
        else:
            names = [p.name for p in self.root.iterdir() if p.is_file()]
        return {media_id_of(n) for n in names if file_kind(n) != "other"}


def build_snapshot(conn: sqlite3.Connection, working: Path | str | None) -> Snapshot:
    """Every discard of this instance (not the received ones), without those whose media it still has."""

    local = _local(conn)
    downloads = _Downloads(working)
    rows = conn.execute(
        "SELECT username, kind, media_id, original_name, origin, discarded_at FROM media_discarded"
        " WHERE origin <> ? ORDER BY id",
        (REMOTE,),
    ).fetchall()
    accounts: dict[str, tuple[str, str, list[str], int | None]] = {}
    entries: dict[tuple[str, str], dict] = {}
    present: set[tuple[str, str]] = set()
    for username, kind, media_id, original_name, origin, discarded_at in rows:
        stored = str(username)
        if stored.casefold() not in accounts:
            found = _account(conn, stored) if stored else None
            accounts[stored.casefold()] = (
                (found[1], found[2], _former_names(conn, found[0], found[1]), found[0])
                if found else (stored, "", [], None)
            )
        name, owner, former, account_id = accounts[stored.casefold()]
        media = str(media_id)
        key = (name.casefold(), media)
        folders = {name, stored, *former} if name else {""}
        if any(media in downloads.ids(folder) for folder in folders) or (
            account_id is not None and media.isdigit() and conn.execute(
                "SELECT 1 FROM media_index WHERE account_id = ? AND media_id = ? LIMIT 1",
                (account_id, int(media)),
            ).fetchone()
        ):
            present.add(key)
            continue
        entries[key] = {
            "username": name, "former_usernames": former, "owner_id": owner, "kind": str(kind),
            "media_id": media, "original_name": str(original_name), "origin": str(origin),
            "discarded_at": str(discarded_at),
        }
    data = {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "source": local.name,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
        "discards": list(entries.values()),
    }
    return Snapshot(data, len(present))


def _digest(data: dict) -> str:
    return hashlib.sha256(json.dumps(data["discards"], sort_keys=True).encode("utf-8")).hexdigest()


def _already_sent(conn: sqlite3.Connection, digest: str, workers: list[Instance], source: str) -> bool:
    try:
        sent = json.loads(read_setting(conn, SENT_SETTING) or "{}")
    except ValueError:
        return False
    return (
        sent.get("digest") == digest
        and {w.name for w in workers} <= set(sent.get("to", []))
        and all(os.path.isfile(long_path(Path(w.exchange_path) / file_name(source))) for w in workers)
    )


def send_discards(
    conn: sqlite3.Connection, working: Path | str | None, *, only_if_changed: bool = False
) -> SendResult:
    """Write the snapshot in every worker's shared folder (atomic: ``.tmp`` then replace).

    ``only_if_changed``: nothing is written when every worker already holds this same list."""

    with _LOCK:
        return _send(conn, working, only_if_changed)


def _send(conn: sqlite3.Connection, working: Path | str | None, only_if_changed: bool) -> SendResult:
    local = _local(conn)
    if local.role != "MAIN":
        raise DiscardSyncError("not_main")
    workers = targets(conn)
    if not workers:
        raise DiscardSyncError("no_exchange")
    snapshot = build_snapshot(conn, working)
    result = SendResult(snapshot.count, snapshot.present)
    digest = _digest(snapshot.data)
    if only_if_changed and _already_sent(conn, digest, workers, local.name):
        return result
    text = json.dumps(snapshot.data, ensure_ascii=False)
    for worker in workers:
        root = Path(worker.exchange_path)
        if not os.path.isdir(root):
            result.errors.append(f"{worker.name}: {root}")
            continue
        target = root / file_name(local.name)
        temporary = Path(str(target) + ".tmp")
        try:
            with open(long_path(temporary), "w", encoding="utf-8") as handle:
                handle.write(text)
            os.replace(long_path(temporary), long_path(target))
        except OSError as exc:
            result.errors.append(f"{worker.name}: {exc}")
            continue
        result.written.append(worker.name)
    if result.written:
        sent = {"at": snapshot.data["generated_at"], "count": result.count, "to": result.written,
                "digest": digest}
        _write_setting(conn, SENT_SETTING, json.dumps(sent))
        conn.commit()
    return result


# ------------------------------------------------------------------ apply
def _valid(data: object) -> bool:
    if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("format_version") != FORMAT_VERSION:
        return False
    if not (isinstance(data.get("source"), str) and data["source"] and isinstance(data.get("generated_at"), str)):
        return False
    entries = data.get("discards")
    return isinstance(entries, list) and all(
        isinstance(e, dict) and isinstance(e.get("username"), str) and str(e.get("media_id", "")).isdigit()
        for e in entries
    )


def _resolve(conn: sqlite3.Connection, entry: dict) -> tuple[str, bool]:
    """``(username to store under, unassigned)``. Never creates an account."""

    sent = str(entry["username"])
    if not sent:
        return "", False
    owner = str(entry.get("owner_id") or "")
    if owner:
        row = conn.execute(
            "SELECT a.username FROM catalog_accounts a JOIN catalog_account_statuses s ON s.id = a.status_id"
            " WHERE a.instagram_user_id = ? ORDER BY a.username = ? COLLATE NOCASE DESC,"
            " s.code IN ('DELETED', 'ARCHIVED'), a.id LIMIT 1",
            (owner, sent),
        ).fetchone()
        if row is not None:
            return str(row[0]), False
    other_person = False
    for name in [sent, *(str(n) for n in entry.get("former_usernames") or [])]:
        found = _account(conn, name)
        if found is None:
            continue
        if owner and found[2] and found[2] != owner:
            other_person = other_person or name == sent
            continue
        return found[1], False
    return ("", True) if other_person else (sent, False)


def _received(conn: sqlite3.Connection, source: str) -> set[tuple[str, str]]:
    rows = conn.execute(
        "SELECT username, media_id FROM media_discarded WHERE origin = ? AND instance = ?", (REMOTE, source)
    ).fetchall()
    return {(str(r[0]).casefold(), str(r[1])) for r in rows}


def _rows(conn: sqlite3.Connection, data: dict) -> tuple[list[tuple], int]:
    rows: dict[tuple[str, str], tuple] = {}
    unassigned = 0
    for entry in data["discards"]:
        username, orphan = _resolve(conn, entry)
        unassigned += orphan
        media = str(entry["media_id"])
        rows[(username.casefold(), media)] = (
            username, str(entry.get("kind") or "post"), media, str(entry.get("original_name") or media),
            REMOTE, str(entry.get("discarded_at") or data["generated_at"]), data["source"],
        )
    return list(rows.values()), unassigned


def _inspect(conn: sqlite3.Connection, path: Path, local_name: str) -> Incoming | None:
    try:
        with open(long_path(path), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return Incoming(path, INVALID)
    if not _valid(data):
        return Incoming(path, INVALID)
    source = data["source"]
    if source.casefold() == local_name.casefold():
        return None
    applied = read_setting(conn, APPLIED_SETTING + source)
    status = NEW
    if applied:
        status = SAME if data["generated_at"] == applied else (OLDER if data["generated_at"] < applied else NEW)
    rows, unassigned = _rows(conn, data)
    new = {(r[0].casefold(), r[2]) for r in rows}
    old = _received(conn, source)
    return Incoming(path, status, source, data["generated_at"], len(new), len(new - old), len(old - new),
                    unassigned, data)


def incoming_discards(conn: sqlite3.Connection) -> list[Incoming]:
    """What is waiting in the shared folder of this instance, without changing anything."""

    local = _local(conn)
    root = local_exchange_root(conn)
    if root is None or not os.path.isdir(root):
        raise DiscardSyncError("no_exchange")
    found = [_inspect(conn, path, local.name) for path in sorted(Path(root).glob(PREFIX + "*.json"))]
    return [item for item in found if item is not None]


def _apply(conn: sqlite3.Connection, item: Incoming) -> None:
    rows, _ = _rows(conn, item.data)
    with conn:
        before = {media for _, media in _received(conn, item.source)}
        conn.execute("DELETE FROM media_discarded WHERE origin = ? AND instance = ?", (REMOTE, item.source))
        conn.executemany(
            "INSERT INTO media_discarded (username, kind, media_id, original_name, origin, discarded_at,"
            " instance, trash_ref) VALUES (?, ?, ?, ?, ?, ?, ?, NULL)",
            rows,
        )
        # restored on the other side: forget also what this instance noted when it arrived here
        for media in before - {r[2] for r in rows}:
            conn.execute(
                "DELETE FROM media_discarded WHERE media_id = ? AND origin = ? AND NOT EXISTS"
                " (SELECT 1 FROM media_discarded d WHERE d.media_id = ? AND d.origin = ?)",
                (media, ARRIVED, media, REMOTE),
            )
        _write_setting(conn, APPLIED_SETTING + item.source, item.generated_at)


def apply_discards(conn: sqlite3.Connection) -> list[Incoming]:
    """Replace what was received by each instance with its current list. Returns what was seen;
    ``added`` / ``removed`` describe what each applicable one changed."""

    with _LOCK:
        items = incoming_discards(conn)
        for item in items:
            if item.status == NEW or (item.status == SAME and (item.added or item.removed)):
                _apply(conn, item)
    return items


# ------------------------------------------------------------------ automatic
@dataclass(slots=True)
class AutoResult:
    sent: SendResult | None = None
    applied: list[Incoming] = field(default_factory=list)  # only those that changed something
    error: str = ""


def auto_sync(conn: sqlite3.Connection, working: Path | str | None, *, send: bool = True) -> AutoResult:
    """What this instance has to do on its own (feat-uc4-11): MAIN sends, the others apply.
    Never raises: a missing share or configuration must not stop the application or a batch."""

    result = AutoResult()
    try:
        if not is_gui_schema(conn):
            return result
        local = InstanceRepository(conn).get_local()
        if local is None:
            return result
        if local.role == "MAIN":
            if send and targets(conn):
                result.sent = send_discards(conn, working, only_if_changed=True)
        else:
            result.applied = [
                i for i in apply_discards(conn) if i.applicable and (i.added or i.removed)
            ]
    except DiscardSyncError:
        pass  # not configured: the window says why
    except (OSError, sqlite3.Error, ValueError) as exc:
        logger.warning("Automatic discard sync failed: {}", exc)
        result.error = str(exc)
    return result
