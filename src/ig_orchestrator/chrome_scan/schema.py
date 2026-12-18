"""Tables of the saved Chrome scan jobs (feat-gui-50). Registered from ``db.gui_migrations``."""

from __future__ import annotations

from sqlite3 import Connection


_CANDIDATES_SQL = """
    -- «Posibles cuentas a seguir» of the «Para ti» feed scan (feat-gui-59). ``RENAMED`` and ``origin`` are from
    -- feat-gui-65 (``origin`` = UNKNOWN: not in the catalog; CATALOG: in the catalog but not controlled).
    CREATE TABLE IF NOT EXISTS feed_candidate_accounts (
        id INTEGER PRIMARY KEY,
        username TEXT NOT NULL UNIQUE COLLATE NOCASE,
        status TEXT NOT NULL DEFAULT 'NEW' CHECK (status IN ('NEW', 'APPROVED', 'DISMISSED', 'RENAMED')),
        times_seen INTEGER NOT NULL DEFAULT 1,
        example_shortcode TEXT NOT NULL DEFAULT '',
        example_url TEXT NOT NULL DEFAULT '',
        follow_seen INTEGER NOT NULL DEFAULT 0,
        first_seen_at TEXT NOT NULL,
        last_seen_at TEXT NOT NULL,
        first_run_job_id TEXT,
        last_run_job_id TEXT,
        decided_at TEXT,
        origin TEXT NOT NULL DEFAULT 'UNKNOWN',
        batch_id INTEGER,
        batch_name TEXT NOT NULL DEFAULT ''
    );
"""


def _ensure_candidates(connection: Connection) -> None:
    """Create the candidates table, or rebuild an older one (its CHECK lacked ``RENAMED``; no ``origin``)."""

    row = connection.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='feed_candidate_accounts'").fetchone()
    if row is None:
        connection.executescript(_CANDIDATES_SQL)
        return
    if "RENAMED" in str(row[0]):
        _add_batch_columns(connection)
        return
    connection.executescript(
        "ALTER TABLE feed_candidate_accounts RENAME TO feed_candidate_accounts_old;"
        + _CANDIDATES_SQL
        + """
        INSERT INTO feed_candidate_accounts
            (id, username, status, times_seen, example_shortcode, example_url, follow_seen, first_seen_at,
             last_seen_at, first_run_job_id, last_run_job_id, decided_at)
        SELECT id, username, status, times_seen, example_shortcode, example_url, follow_seen, first_seen_at,
               last_seen_at, first_run_job_id, last_run_job_id, decided_at
        FROM feed_candidate_accounts_old;
        DROP TABLE feed_candidate_accounts_old;
        """
    )


def _add_batch_columns(connection: Connection) -> None:
    """feat-gui-69: the batch an approved candidate went into (it leaves the «pending» list but keeps its state)."""

    columns = {str(r[1]) for r in connection.execute("PRAGMA table_info(feed_candidate_accounts)")}
    if "batch_id" not in columns:
        connection.execute("ALTER TABLE feed_candidate_accounts ADD COLUMN batch_id INTEGER")
    if "batch_name" not in columns:
        connection.execute("ALTER TABLE feed_candidate_accounts ADD COLUMN batch_name TEXT NOT NULL DEFAULT ''")


def ensure_chrome_scan_schema(connection: Connection) -> None:
    _ensure_candidates(connection)
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS chrome_scan_jobs (
            id INTEGER PRIMARY KEY,
            job_id TEXT NOT NULL UNIQUE,
            source_kind TEXT NOT NULL,
            source_path TEXT NOT NULL DEFAULT '',
            state TEXT NOT NULL DEFAULT 'PREPARED',
            options_json TEXT,
            runs INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chrome_scan_job_accounts (
            id INTEGER PRIMARY KEY,
            scan_job_id INTEGER NOT NULL REFERENCES chrome_scan_jobs(id) ON DELETE CASCADE,
            position INTEGER NOT NULL,
            account_id INTEGER,
            username TEXT NOT NULL,
            folder_rel TEXT NOT NULL DEFAULT '',
            selected INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'PENDING',
            run_job_id TEXT,
            scanned_at TEXT,
            stories_downloaded INTEGER NOT NULL DEFAULT 0,
            stories_skipped INTEGER NOT NULL DEFAULT 0,
            urls_post INTEGER NOT NULL DEFAULT 0,
            urls_reel INTEGER NOT NULL DEFAULT 0,
            on_disk INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT '',
            result_json TEXT,
            batch_id INTEGER,
            batch_name TEXT,
            UNIQUE (scan_job_id, username)
        );
        CREATE INDEX IF NOT EXISTS idx_chrome_scan_accounts_user
            ON chrome_scan_job_accounts(username, scanned_at);
        CREATE TABLE IF NOT EXISTS chrome_scan_runs (
            run_job_id TEXT PRIMARY KEY,
            scan_job_id INTEGER NOT NULL REFERENCES chrome_scan_jobs(id) ON DELETE CASCADE,
            mode TEXT NOT NULL DEFAULT 'bridge',
            accounts INTEGER NOT NULL DEFAULT 0,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            aborted TEXT
        );
        -- Report of each feed scan: everything the script saw and why (feat-gui-64).
        CREATE TABLE IF NOT EXISTS feed_reports (
            id INTEGER PRIMARY KEY,
            job_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            stopped_by TEXT NOT NULL DEFAULT '',
            aborted TEXT,
            steps INTEGER NOT NULL DEFAULT 0,
            result_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS feed_report_rows (
            id INTEGER PRIMARY KEY,
            report_id INTEGER NOT NULL REFERENCES feed_reports(id) ON DELETE CASCADE,
            position INTEGER NOT NULL,
            kind TEXT NOT NULL,
            username TEXT NOT NULL,
            shortcode TEXT NOT NULL DEFAULT '',
            verdict TEXT NOT NULL,
            count INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_feed_report_rows_report ON feed_report_rows(report_id, position);
        -- Scan of new accounts (feat-gui-67): one run per job, one row per scanned account.
        CREATE TABLE IF NOT EXISTS chrome_newscan_runs (
            job_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            started_at TEXT NOT NULL DEFAULT '',
            finished_at TEXT NOT NULL DEFAULT '',
            aborted TEXT,
            accounts_planned INTEGER NOT NULL DEFAULT 0,
            plan_json TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS chrome_newscan_accounts (
            id INTEGER PRIMARY KEY,
            job_id TEXT NOT NULL REFERENCES chrome_newscan_runs(job_id) ON DELETE CASCADE,
            username TEXT NOT NULL COLLATE NOCASE,
            status TEXT NOT NULL,
            owner_id TEXT NOT NULL DEFAULT '',
            first_post_date TEXT NOT NULL DEFAULT '',
            path TEXT NOT NULL DEFAULT '',
            posts INTEGER NOT NULL DEFAULT 0,
            reels INTEGER NOT NULL DEFAULT 0,
            highlights INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT '',
            account_json TEXT NOT NULL,
            scanned_at TEXT NOT NULL,
            UNIQUE (job_id, username)
        );
        """
    )
