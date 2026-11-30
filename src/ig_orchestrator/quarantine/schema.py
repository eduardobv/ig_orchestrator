"""Additive tables of the account quarantine (GUI database only)."""

from __future__ import annotations

from sqlite3 import Connection

# Internal URL error: the URL was closed because its account entered the quarantine.
ERROR_CODE = "ACCOUNT_QUARANTINED"


def ensure_quarantine_schema(connection: Connection) -> None:
    connection.execute(
        """
        INSERT OR IGNORE INTO batch_account_statuses (id, code, name, description, sort_order, is_active)
        VALUES (7, 'QUARANTINED', 'Quarantined',
                'The account does not exist on Instagram right now; kept in the quarantine.', 7, 1)
        """
    )
    connection.execute(
        """
        INSERT OR IGNORE INTO bot_errors
            (id, code, match_pattern, match_kind, is_retryable, max_retries_override,
             notify_on_match, notify_template, description, is_active, sort_order)
        VALUES (16, 'ACCOUNT_QUARANTINED', 'ACCOUNT_QUARANTINED', 'CONTAINS', 0, NULL, 0, NULL,
                'Internal: the account entered the quarantine before this URL finished.', 0, 16)
        """
    )
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS quarantine_entries (
            id INTEGER PRIMARY KEY,
            catalog_account_id INTEGER NOT NULL REFERENCES catalog_accounts(id) ON DELETE CASCADE,
            username TEXT NOT NULL,
            instagram_user_id TEXT,
            is_new_account INTEGER NOT NULL DEFAULT 0,
            case_code TEXT NOT NULL DEFAULT 'A',      -- A nothing downloaded | B downloaded, URLs pending
            state TEXT NOT NULL DEFAULT 'ACTIVE',     -- ACTIVE | RELEASED | DELETED | HANDED_OVER
            entered_at TEXT NOT NULL,
            instance TEXT,
            trigger_kind TEXT NOT NULL,               -- PRECHECK | ERROR_STREAK | MANUAL | ACCOUNT_CHECK | KNOWN
            trigger_detail TEXT,
            check_http_status INTEGER,
            check_detail TEXT,
            source_batch_id INTEGER,
            source_batch_name TEXT,
            source_batch_account_id INTEGER,
            original_rel_path TEXT,                   -- existing accounts: their untouched library folder
            download_stories INTEGER NOT NULL DEFAULT 0,
            is_catalog_update INTEGER NOT NULL DEFAULT 0,
            owner_id TEXT,
            start_init_date TEXT,
            destination_path TEXT,
            start_now_date TEXT,
            priority INTEGER NOT NULL DEFAULT 0,
            disk_state TEXT NOT NULL DEFAULT 'PENDING_MOVE',  -- PENDING_MOVE | IN_QUARANTINE | RETURNED | TRASHED
            continuation_batch_id INTEGER,
            last_check_at TEXT,
            last_check_status TEXT,                   -- EXISTS | MISSING | DOUBTFUL
            last_check_detail TEXT,
            available_again_at TEXT,
            closed_at TEXT,
            closed_reason TEXT,
            updated_at TEXT NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS uq_quarantine_active
            ON quarantine_entries(catalog_account_id) WHERE state = 'ACTIVE';
        CREATE TABLE IF NOT EXISTS quarantine_urls (
            id INTEGER PRIMARY KEY,
            entry_id INTEGER NOT NULL REFERENCES quarantine_entries(id) ON DELETE CASCADE,
            url TEXT NOT NULL,
            publication_type TEXT NOT NULL,
            source TEXT NOT NULL,
            status TEXT NOT NULL,
            error_code TEXT,
            error_text TEXT,
            files INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            UNIQUE (entry_id, url)
        );
        CREATE TABLE IF NOT EXISTS quarantine_events (
            id INTEGER PRIMARY KEY,
            entry_id INTEGER NOT NULL REFERENCES quarantine_entries(id) ON DELETE CASCADE,
            at TEXT NOT NULL,
            kind TEXT NOT NULL,
            instance TEXT,
            detail TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_quarantine_events ON quarantine_events(entry_id, id);
        """
    )


__all__ = ["ERROR_CODE", "ensure_quarantine_schema"]
