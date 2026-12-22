"""What the main instance knows about each account travels to the workers (feat-uc4-12). No Tk.

``scan_state_<instance>.json`` in each worker's shared folder, the **whole** state every time; the
worker replaces what it had received from that instance. Same rules as the discards
(``discard_sync``). The scan does not use it yet (feat-uc4-13).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ig_orchestrator.chrome_scan.discards import library_publications
from ig_orchestrator.chrome_scan.job import (
    _is_excluded_folder,
    _library_root,
    _relative,
    cutoff_with_discards,
)
from ig_orchestrator.chrome_scan.result import publication_key
from ig_orchestrator.db.instances_repository import InstanceRepository
from ig_orchestrator.db.remote_scan_state import ensure_remote_scan_state_schema
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.exchange.discard_sync import (
    _LOCK,
    INVALID,
    NEW,
    OLDER,
    SAME,
    DiscardSyncError,
    _account,
    _former_names,
    _local,
    _write_setting,
    read_setting,
    targets,
)
from ig_orchestrator.exchange.inbox_scan import long_path
from ig_orchestrator.exchange.publish import local_exchange_root
from ig_orchestrator.logging_config import get_logger
from ig_orchestrator.media_viewer.files import file_kind, media_id_of

FORMAT = "ig_orchestrator.scan_state"
FORMAT_VERSION = "1"
PREFIX = "scan_state_"
SENT_SETTING = "exchange.scan_state_sent"
APPLIED_SETTING = "exchange.scan_state_applied."  # + source instance

IDS_PER_ACCOUNT = 50
STORY_WINDOW = timedelta(hours=48)  # a story lives 24 h
_EPOCH_MS = 1314220021721  # Instagram: (id >> 23) + epoch = milliseconds

logger = get_logger()


@dataclass(slots=True)
class SendResult:
    count: int = 0
    written: list[str] = field(default_factory=list)  # instance names
    errors: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Incoming:
    path: Path
    status: str
    source: str = ""
    generated_at: str = ""
    accounts: int = 0
    known: int = 0  # in this catalog (same name, former name or Instagram id)
    indexed: int = 0  # of those, with files in this instance's own index
    data: dict = field(default_factory=dict)

    @property
    def applicable(self) -> bool:
        return self.status in (NEW, SAME)


def file_name(instance: str) -> str:
    return PREFIX + (re.sub(r"[^A-Za-z0-9._-]+", "_", instance).strip("._") or "pkg") + ".json"


# ------------------------------------------------------------------ send
def _download_ids(root: Path | None, folders: set[str]) -> tuple[set[int], set[int]]:
    """``(post/reel ids, story ids)`` still in the download folder of one account."""

    publications: set[int] = set()
    stories: set[int] = set()
    if root is None:
        return publications, stories
    for folder in folders:
        base = root / folder
        for directory, _, names in os.walk(base):
            sub = Path(directory).relative_to(base).as_posix().casefold()
            bucket = publications if sub in (".", "reels") else stories if sub == "story" else None
            if bucket is None:
                continue
            bucket.update(int(media_id_of(n)) for n in names if file_kind(n) != "other" and media_id_of(n))
    return publications, stories


def _completed(conn: sqlite3.Connection) -> dict[int, set[int]]:
    """Post ids of the completed URLs, per catalog account (a carousel keeps its own id only here)."""

    found: dict[int, set[int]] = {}
    for account_id, url in conn.execute(
        "SELECT b.catalog_account_id, u.url FROM batch_urls u"
        " JOIN batch_url_statuses s ON s.id = u.status_id"
        " JOIN batch_accounts b ON b.id = u.batch_account_id WHERE s.code = 'COMPLETED'"
    ):
        key = publication_key(str(url))
        if key is not None:
            found.setdefault(int(account_id), set()).add(key[0])
    return found


def _newest(ids: set[int], count: int = IDS_PER_ACCOUNT) -> list[str]:
    return [str(i) for i in sorted(ids, reverse=True)[:count]]


def build_snapshot(conn: sqlite3.Connection, working: Path | str | None, *, now: datetime | None = None) -> dict:
    """One entry per account a scan could pick: active and outside quarantine / deleted / inactive."""

    local = _local(conn)
    root = Path(working) if working and os.path.isdir(working) else None
    now = now or datetime.now(timezone.utc)
    oldest_story = (int((now - STORY_WINDOW).timestamp() * 1000) - _EPOCH_MS) << 23
    library = _library_root(conn)
    completed = _completed(conn)
    columns = {r[1] for r in conn.execute("PRAGMA table_info(catalog_accounts)")}
    private = "a.is_private" if "is_private" in columns else "0"
    rows = conn.execute(
        f"SELECT a.id, a.username, COALESCE(a.instagram_user_id, ''), COALESCE(f.full_path, ''),"
        f" a.is_favorite, {private} FROM catalog_accounts a"
        " JOIN catalog_account_statuses s ON s.id = a.status_id"
        " LEFT JOIN catalog_folders f ON f.id = a.folder_id"
        " WHERE s.code = 'ENABLED' ORDER BY a.username COLLATE NOCASE"
    ).fetchall()
    accounts = []
    for account_id, username, owner, folder, favorite, is_private in rows:
        username, folder = str(username), str(folder)
        if _is_excluded_folder(folder):
            continue
        # the cutoff of this instance's own scan (plan_job), discards included
        tops = [int(r[0]) for r in conn.execute(
            "SELECT max_media_id FROM media_index_state WHERE account_id = ? AND kind IN (0, 1)", (account_id,)
        ) if r[0] is not None]
        tops = tops or library_publications(conn, username)
        cutoff = cutoff_with_discards(conn, int(account_id), username, max(tops)) if tops else None
        former = _former_names(conn, int(account_id), username)
        on_disk, stories = _download_ids(root, {username, *former})
        for media_id, kind in conn.execute(
            "SELECT media_id, kind FROM media_index WHERE account_id = ? AND kind IN (0, 1)"
            " ORDER BY media_id DESC LIMIT ?", (account_id, IDS_PER_ACCOUNT),
        ):
            on_disk.add(int(media_id))
        stories.update(int(r[0]) for r in conn.execute(
            "SELECT media_id FROM media_index WHERE account_id = ? AND kind = 2 AND media_id >= ?",
            (account_id, oldest_story),
        ))
        accounts.append({
            "username": username,
            "former_usernames": former,
            "owner_id": str(owner),
            "folder": _relative(folder, library),
            "private": bool(is_private),
            "favorite": bool(favorite),
            "cutoff": None if cutoff is None else str(cutoff),
            "known_ids": _newest(on_disk),
            "done_ids": _newest(completed.get(int(account_id), set())),
            "story_ids": [str(i) for i in sorted(stories, reverse=True) if i >= oldest_story],
        })
    return {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "source": local.name,
        "generated_at": now.astimezone(timezone.utc).isoformat(timespec="microseconds"),
        "accounts": accounts,
    }


def send_scan_state(
    conn: sqlite3.Connection, working: Path | str | None, *, only_if_changed: bool = False
) -> SendResult:
    """Write the state in every worker's shared folder (atomic: ``.tmp`` then replace).

    ``only_if_changed``: nothing is written when every worker already holds these same accounts."""

    with _LOCK:
        local = _local(conn)
        if local.role != "MAIN":
            raise DiscardSyncError("not_main")
        workers = targets(conn)
        if not workers:
            raise DiscardSyncError("no_exchange")
        data = build_snapshot(conn, working)
        result = SendResult(len(data["accounts"]))
        digest = hashlib.sha256(json.dumps(data["accounts"], sort_keys=True).encode("utf-8")).hexdigest()
        if only_if_changed and _already_sent(conn, digest, workers, local.name):
            return result
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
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
            sent = {"at": data["generated_at"], "count": result.count, "to": result.written, "digest": digest}
            _write_setting(conn, SENT_SETTING, json.dumps(sent))
            conn.commit()
        return result


def _already_sent(conn: sqlite3.Connection, digest: str, workers: list, source: str) -> bool:
    try:
        sent = json.loads(read_setting(conn, SENT_SETTING) or "{}")
    except ValueError:
        return False
    return (
        sent.get("digest") == digest
        and {w.name for w in workers} <= set(sent.get("to", []))
        and all(os.path.isfile(long_path(Path(w.exchange_path) / file_name(source))) for w in workers)
    )


# ------------------------------------------------------------------ receive
def _ids_ok(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(i, str) and i.isdigit() for i in value)


def _valid(data: object) -> bool:
    if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("format_version") != FORMAT_VERSION:
        return False
    if not (isinstance(data.get("source"), str) and data["source"] and isinstance(data.get("generated_at"), str)):
        return False
    entries = data.get("accounts")
    return isinstance(entries, list) and all(
        isinstance(e, dict)
        and isinstance(e.get("username"), str) and e["username"]
        and (e.get("cutoff") is None or (isinstance(e["cutoff"], str) and e["cutoff"].isdigit()))
        and all(_ids_ok(e.get(k)) for k in ("known_ids", "done_ids", "story_ids"))
        for e in entries
    )


def _local_account(conn: sqlite3.Connection, entry: dict) -> int | None:
    """Catalog account of this instance: by Instagram id, else by current or former name."""

    owner = str(entry.get("owner_id") or "")
    if owner:
        row = conn.execute("SELECT id FROM catalog_accounts WHERE instagram_user_id = ?", (owner,)).fetchone()
        if row is not None:
            return int(row[0])
    for name in [entry["username"], *(str(n) for n in entry.get("former_usernames") or [])]:
        found = _account(conn, name)
        if found is not None and not (owner and found[2] and found[2] != owner):
            return found[0]
    return None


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
    item = Incoming(path, status, source, data["generated_at"], len(data["accounts"]), data=data)
    for entry in data["accounts"]:
        account_id = _local_account(conn, entry)
        if account_id is None:
            continue
        item.known += 1
        item.indexed += conn.execute(
            "SELECT 1 FROM media_index WHERE account_id = ? LIMIT 1", (account_id,)
        ).fetchone() is not None
    return item


def incoming_scan_state(conn: sqlite3.Connection) -> list[Incoming]:
    """What is waiting in the shared folder of this instance, without changing anything."""

    local = _local(conn)
    root = local_exchange_root(conn)
    if root is None or not os.path.isdir(root):
        raise DiscardSyncError("no_exchange")
    found = [_inspect(conn, path, local.name) for path in sorted(Path(root).glob(PREFIX + "*.json"))]
    return [item for item in found if item is not None]


def apply_scan_state(conn: sqlite3.Connection) -> list[Incoming]:
    """Replace what was received by each instance with its newer state. Returns what was seen;
    the items with status ``new`` are the ones applied now."""

    with _LOCK:
        ensure_remote_scan_state_schema(conn)
        items = incoming_scan_state(conn)
        for item in items:
            if item.status != NEW:
                continue
            rows = {
                e["username"].casefold(): (
                    item.source, e["username"], str(e.get("owner_id") or ""), json.dumps(e, ensure_ascii=False)
                )
                for e in item.data["accounts"]
            }
            with conn:
                conn.execute("DELETE FROM remote_scan_state WHERE source = ?", (item.source,))
                conn.executemany(
                    "INSERT INTO remote_scan_state (source, username, owner_id, payload) VALUES (?, ?, ?, ?)",
                    list(rows.values()),
                )
                _write_setting(conn, APPLIED_SETTING + item.source, item.generated_at)
        return items


# ------------------------------------------------------------------ automatic
@dataclass(slots=True)
class AutoResult:
    sent: SendResult | None = None
    applied: list[Incoming] = field(default_factory=list)
    error: str = ""


def auto_scan_state(conn: sqlite3.Connection, working: Path | str | None, *, send: bool = True) -> AutoResult:
    """MAIN sends when something changed, the others apply. Never raises."""

    result = AutoResult()
    try:
        if not is_gui_schema(conn):
            return result
        local = InstanceRepository(conn).get_local()
        if local is None:
            return result
        if local.role == "MAIN":
            if send and targets(conn):
                result.sent = send_scan_state(conn, working, only_if_changed=True)
        else:
            result.applied = [i for i in apply_scan_state(conn) if i.status == NEW]
    except DiscardSyncError:
        pass  # not configured: the window says why
    except (OSError, sqlite3.Error, ValueError) as exc:
        logger.warning("Automatic scan state sync failed: {}", exc)
        result.error = str(exc)
    return result
