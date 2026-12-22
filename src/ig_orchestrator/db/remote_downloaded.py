"""Publications another instance already downloaded (feat-uc4-15).

Only used to leave them out of new batches: they move no cutoff and never go to ``media_index``.
"""

from __future__ import annotations

from sqlite3 import Connection, OperationalError

SCHEMA = """
CREATE TABLE IF NOT EXISTS remote_downloaded (
    source TEXT NOT NULL,                   -- instance that downloaded it
    username TEXT NOT NULL COLLATE NOCASE,
    media_id TEXT NOT NULL,                 -- post/reel id (text: it exceeds 2^53)
    PRIMARY KEY (source, username, media_id)
);
"""


def ensure_remote_downloaded_schema(connection: Connection) -> None:
    connection.executescript(SCHEMA)


def downloaded_elsewhere(connection: Connection, username: str) -> set[int]:
    try:
        rows = connection.execute("SELECT media_id FROM remote_downloaded WHERE username = ?", (username,))
        return {int(r[0]) for r in rows}
    except OperationalError:  # a base without the table (CLI database)
        return set()
