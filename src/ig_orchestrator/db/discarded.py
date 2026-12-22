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


REMOTE = "remote"  # origin of the rows received from another instance (feat-uc4-10)
ARRIVED = "arrived"  # noted when discarded media was downloaded again
DERIVED = (REMOTE, ARRIVED)  # they follow a mark made elsewhere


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

    def is_discarded(self, media_id: str, folder: str | None = None) -> bool:
        """``folder``: account folder the file is in (``''``: loose). A mark made here holds anywhere;
        a received one only in the folder of its account (any name) or if it has no account."""

        try:
            rows = self._connection.execute(
                "SELECT username, origin FROM media_discarded WHERE media_id = ?", (media_id,)
            ).fetchall()
        except OperationalError:  # v1 or a database without the table yet
            return False
        if folder is None or any(str(origin) not in DERIVED for _, origin in rows):
            return bool(rows)
        names = self._names_of(folder) if rows else set()
        return any(not str(username) or str(username).casefold() in names for username, _ in rows)

    def _names_of(self, folder: str) -> set[str]:
        """The folder name and every other name of its catalog account."""

        names = {folder.casefold()}
        try:
            rows = self._connection.execute(
                "SELECT a.id, a.username FROM catalog_accounts a WHERE a.username = ? COLLATE NOCASE"
                " UNION SELECT a.id, a.username FROM account_usernames u"
                " JOIN catalog_accounts a ON a.id = u.catalog_account_id WHERE u.username = ?",
                (folder, folder),
            ).fetchall()
            for account_id, username in rows:
                names.add(str(username).casefold())
                names.update(str(r[0]).casefold() for r in self._connection.execute(
                    "SELECT username FROM account_usernames WHERE catalog_account_id = ?", (account_id,)))
        except OperationalError:
            pass
        return names

    def media_of(self, usernames: Iterable[str]) -> list[tuple[str, str, str, str]]:
        """``(username, kind, media_id, origin)`` of those users; ``''`` asks for the files outside any account."""

        names = list(usernames)
        if not names:
            return []
        try:
            rows = self._connection.execute(
                "SELECT username, kind, media_id, origin FROM media_discarded WHERE username IN (%s)"
                % ",".join("?" * len(names)),
                names,
            ).fetchall()
        except OperationalError:
            return []
        return [(str(r[0]), str(r[1]), str(r[2]), str(r[3])) for r in rows]

    def remove(self, trash_ref: str) -> None:
        """A restored item is wanted again: forget every discard of its media, also earlier copies."""

        with self._connection:
            self._connection.execute(
                "DELETE FROM media_discarded WHERE media_id IN"
                " (SELECT media_id FROM media_discarded WHERE trash_ref = ?)",
                (trash_ref,),
            )
