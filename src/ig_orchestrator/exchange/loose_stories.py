"""Stories that no batch carries (feat-uc4-14). No Tk.

Chrome downloads stories while scanning, also for accounts with no new post: those have no batch, so
a publication of batches never took them. A worker adds them to its packages.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from ig_orchestrator.chrome_scan.remote import is_worker
from ig_orchestrator.media_viewer.files import file_kind

STORY_FOLDER = "story"
STABLE_SECONDS = 5  # a file written just now may still be arriving
SENT_SETTING = "exchange.loose_stories_copied"  # COPY mode: what stayed here but already travelled


@dataclass(frozen=True, slots=True)
class LooseStories:
    username: str  # name of the account folder
    folder: Path
    files: tuple[tuple[Path, int, float], ...]  # (path inside the account folder, size, mtime)


def _catalog_names(conn: sqlite3.Connection) -> set[str]:
    names = {str(r[0]).casefold() for r in conn.execute("SELECT username FROM catalog_accounts")}
    try:
        names |= {str(r[0]).casefold() for r in conn.execute("SELECT username FROM account_usernames")}
    except sqlite3.OperationalError:
        pass
    return names


def _owned_by_a_batch(conn: sqlite3.Connection) -> set[str]:
    """Accounts whose stories a batch still downloads itself: they travel with that batch."""

    published: set[int] = set()
    for row in conn.execute("SELECT batch_ids FROM exchange_publications WHERE status = 'PUBLISHED'"):
        try:
            published.update(int(i) for i in json.loads(row[0]))
        except (ValueError, TypeError):
            continue
    return {
        str(username).casefold()
        for batch_id, username in conn.execute(
            "SELECT ba.batch_id, a.username FROM batch_accounts ba"
            " JOIN catalog_accounts a ON a.id = ba.catalog_account_id WHERE ba.download_stories = 1"
        )
        if int(batch_id) not in published
    }


def copied_paths(conn: sqlite3.Connection) -> set[str]:
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (SENT_SETTING,)).fetchone()
    try:
        return set(json.loads(row[0])) if row else set()
    except (ValueError, TypeError):
        return set()


def remember_copied(conn: sqlite3.Connection, working: Path, paths: set[str]) -> None:
    """Add *paths* (``user/story/file``) and forget those no longer on disk."""

    kept = sorted(p for p in copied_paths(conn) | paths if os.path.isfile(working / p))
    conn.execute(
        "INSERT INTO app_settings (key, value, value_type, updated_at) VALUES (?, ?, 'TEXT', datetime('now'))"
        " ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (SENT_SETTING, json.dumps(kept)),
    )
    conn.commit()


def find_loose_stories(
    conn: sqlite3.Connection, working: Path, *, skip: set[str] = frozenset(), now: float | None = None
) -> list[LooseStories]:
    """Story files of catalog accounts waiting in the download folder of a worker.

    ``skip``: casefolded usernames already in the package (their whole folder travels). Empty on
    ``MAIN``, where the download folder is where the user reviews.
    """

    if not is_worker(conn):
        return []
    try:
        entries = sorted((e for e in os.scandir(working) if e.is_dir()), key=lambda e: e.name.casefold())
    except OSError:
        return []
    known = _catalog_names(conn)
    owned = _owned_by_a_batch(conn)
    copied = copied_paths(conn)
    newest = (time.time() if now is None else now) - STABLE_SECONDS
    found = []
    for entry in entries:
        key = entry.name.casefold()
        if key not in known or key in owned or key in skip:
            continue
        files = []
        try:
            stories = [f for f in os.scandir(Path(entry.path) / STORY_FOLDER) if f.is_file()]
        except OSError:
            continue
        for item in sorted(stories, key=lambda f: f.name):
            stat = item.stat()
            relative = f"{entry.name}/{STORY_FOLDER}/{item.name}"
            if file_kind(item.name) != "other" and stat.st_mtime <= newest and relative not in copied:
                files.append((Path(STORY_FOLDER) / item.name, stat.st_size, stat.st_mtime))
        if files:
            found.append(LooseStories(entry.name, Path(entry.path), tuple(files)))
    return found
