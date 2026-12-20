"""Media the user discarded in the viewer (feat-uc2-35).

Keyed by username (not by local id) so the rows can travel between instances.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from sqlite3 import Connection, OperationalError

SCHEMA = """
CREATE TABLE IF NOT EXISTS media_discarded (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL COLLATE NOCASE,  -- '' when the file was not in an account folder
    kind TEXT NOT NULL,                     -- post / reel / story / highlight
    media_id TEXT NOT NULL,
    original_name TEXT NOT NULL,
    origin TEXT NOT NULL,                   -- where it was deleted from: downloads
    discarded_at TEXT NOT NULL,
    instance TEXT NOT NULL DEFAULT '',
    trash_ref TEXT                          -- trash item; restoring it removes the row
);
CREATE INDEX IF NOT EXISTS idx_media_discarded_user ON media_discarded(username, media_id);
CREATE INDEX IF NOT EXISTS idx_media_discarded_media ON media_discarded(media_id);
CREATE INDEX IF NOT EXISTS idx_media_discarded_trash ON media_discarded(trash_ref);
"""


@dataclass(frozen=True, slots=True)
class Discard:
    username: str
    kind: str
    media_id: str
    original_name: str
    trash_ref: str
    origin: str = "downloads"


def ensure_discarded_schema(connection: Connection) -> None:
    connection.executescript(SCHEMA)


class DiscardedRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def instance_name(self) -> str:
        try:
            row = self._connection.execute(
                "SELECT name FROM instances WHERE is_local = 1 LIMIT 1"
            ).fetchone()
        except OperationalError:  # the name is informative: record the discard anyway
            return ""
        return str(row[0]) if row else ""

    def add(self, discards: Iterable[Discard]) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        instance = self.instance_name()
        with self._connection:
            self._connection.executemany(
                "INSERT INTO media_discarded (username, kind, media_id, original_name, origin,"
                " discarded_at, instance, trash_ref) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (d.username, d.kind, d.media_id, d.original_name, d.origin, now, instance, d.trash_ref)
                    for d in discards
                ],
            )

    def has_user(self, username: str) -> bool:
        try:
            row = self._connection.execute(
                "SELECT 1 FROM media_discarded WHERE username = ? LIMIT 1", (username,)
            ).fetchone()
        except OperationalError:  # database without the table yet
            return False
        return row is not None

    def remove(self, trash_ref: str) -> None:
        with self._connection:
            self._connection.execute("DELETE FROM media_discarded WHERE trash_ref = ?", (trash_ref,))
