"""Scan state received from another instance (feat-uc4-12).

Its own table on purpose: ``media_index`` mirrors the disk (the scanner rebuilds it and the renamer
takes it as reference), so data of another instance never goes there. Accounts are kept by name, with
the Instagram id, and are never created in the catalog.
"""

from __future__ import annotations

from sqlite3 import Connection

SCHEMA = """
CREATE TABLE IF NOT EXISTS remote_scan_state (
    source TEXT NOT NULL,                   -- instance that sent it
    username TEXT NOT NULL COLLATE NOCASE,  -- name in the sender's catalog
    owner_id TEXT NOT NULL DEFAULT '',
    payload TEXT NOT NULL,                  -- the account entry of the file (JSON)
    PRIMARY KEY (source, username)
);
"""


def ensure_remote_scan_state_schema(connection: Connection) -> None:
    connection.executescript(SCHEMA)
