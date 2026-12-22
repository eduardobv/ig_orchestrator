"""A worker tells the main instance what it downloaded lately (feat-uc4-15).

``downloaded_<instance>.json`` in the shared folder is the whole list every time, so restoring or an old
file needs no merge: the reader replaces what it had from that instance with a newer one.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from loguru import logger

from ig_orchestrator.chrome_scan.result import publication_key
from ig_orchestrator.db.instances_repository import InstanceRepository
from ig_orchestrator.db.remote_downloaded import ensure_remote_downloaded_schema
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.exchange.discard_sync import _write_setting, read_setting, targets
from ig_orchestrator.exchange.inbox_scan import long_path
from ig_orchestrator.exchange.publish import local_exchange_root

PREFIX = "downloaded_"
FORMAT = "ig_orchestrator.downloaded"
DAYS = 30
SENT_SETTING = "exchange.downloaded.sent_digest"
APPLIED_SETTING = "exchange.downloaded.applied."


def file_name(instance: str) -> str:
    return PREFIX + (re.sub(r"[^A-Za-z0-9._-]+", "_", instance).strip("._") or "pkg") + ".json"


def completed_lately(conn: sqlite3.Connection, *, now: datetime | None = None) -> dict[str, list[str]]:
    """``username -> post ids`` of the URLs completed in the last ``DAYS`` days."""

    since = ((now or datetime.now(timezone.utc)) - timedelta(days=DAYS)).isoformat()
    found: dict[str, set[int]] = {}
    for username, url in conn.execute(
        "SELECT a.username, u.url FROM batch_urls u"
        " JOIN batch_url_statuses s ON s.id = u.status_id"
        " JOIN batch_accounts b ON b.id = u.batch_account_id"
        " JOIN catalog_accounts a ON a.id = b.catalog_account_id"
        " WHERE s.code = 'COMPLETED' AND COALESCE(u.finished_at, u.updated_at) >= ?",
        (since,),
    ):
        key = publication_key(str(url))
        if key is not None:
            found.setdefault(str(username), set()).add(key[0])
    return {name: [str(i) for i in sorted(ids)] for name, ids in sorted(found.items())}


def send_downloaded(conn: sqlite3.Connection, *, now: datetime | None = None) -> int | None:
    """Write the list when it changed. The number of publications written, or None."""

    local = InstanceRepository(conn).get_local()
    root = local_exchange_root(conn)
    if local is None or local.role == "MAIN" or root is None or not os.path.isdir(root):
        return None
    accounts = completed_lately(conn, now=now)
    digest = hashlib.sha256(json.dumps(accounts, sort_keys=True).encode("utf-8")).hexdigest()
    target = root / file_name(local.name)
    if read_setting(conn, SENT_SETTING) == digest and os.path.isfile(long_path(target)):
        return None
    data = {"format": FORMAT, "format_version": "1", "source": local.name,
            "generated_at": (now or datetime.now(timezone.utc)).isoformat(), "accounts": accounts}
    temporary = Path(str(target) + ".tmp")
    with open(long_path(temporary), "w", encoding="utf-8") as handle:
        json.dump(data, handle, separators=(",", ":"))
    os.replace(long_path(temporary), long_path(target))
    _write_setting(conn, SENT_SETTING, digest)
    conn.commit()
    return sum(map(len, accounts.values()))


def _read(path: Path) -> dict | None:
    try:
        with open(long_path(path), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("format_version") != "1":
        return None
    accounts = data.get("accounts")
    valid = (
        isinstance(data.get("source"), str) and data["source"] and isinstance(data.get("generated_at"), str)
        and isinstance(accounts, dict)
        and all(isinstance(v, list) and all(isinstance(i, str) and i.isdigit() for i in v) for v in accounts.values())
    )
    return data if valid else None


def apply_downloaded(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    """On the main instance: ``(source, publications)`` of each newer list taken now."""

    local = InstanceRepository(conn).get_local()
    if local is None or local.role != "MAIN":
        return []
    ensure_remote_downloaded_schema(conn)
    applied: list[tuple[str, int]] = []
    for worker in targets(conn):
        data = _read(Path(worker.exchange_path) / file_name(worker.name))
        if data is None:  # missing or broken: keep what there is
            continue
        source = data["source"]
        if data["generated_at"] <= read_setting(conn, APPLIED_SETTING + source):
            continue
        rows = [(source, name, media_id) for name, ids in data["accounts"].items() for media_id in ids]
        with conn:
            conn.execute("DELETE FROM remote_downloaded WHERE source = ?", (source,))
            conn.executemany("INSERT OR IGNORE INTO remote_downloaded VALUES (?, ?, ?)", rows)
            _write_setting(conn, APPLIED_SETTING + source, data["generated_at"])
        applied.append((source, len(rows)))
    return applied


def auto_downloaded(conn: sqlite3.Connection) -> tuple[int | None, list[tuple[str, int]]]:
    """A worker sends, the main instance applies. Never raises."""

    try:
        if not is_gui_schema(conn):
            return None, []
        return send_downloaded(conn), apply_downloaded(conn)
    except (OSError, sqlite3.Error, ValueError) as exc:
        logger.warning("Automatic downloaded-list sync failed: {}", exc)
        return None, []
