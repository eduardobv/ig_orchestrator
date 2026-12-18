"""feat-gui-69: the batch of new accounts (draft, catalog registration, candidate markers)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.feed import list_candidates, mark_candidates_batched, set_candidate_status
from ig_orchestrator.chrome_scan.newaccounts import (
    NewScanError,
    ScanRow,
    apply_account,
    batch_urls,
    build_newscan_draft,
    parse_newscan_account,
    plan_from_candidates,
    rows_from_plan,
    suggest_newscan_batch_name,
    tick_by_default,
)
from ig_orchestrator.db import connect, init_gui_database
from tests.chrome_scan.test_newscan_result import A, B, C, OWNER, cand, raw_account

DEFAULT = r"G:\4K Stogram\02.NEWS"


@pytest.fixture()
def conn(tmp_path):
    path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(path)
    connection = connect(path)
    yield connection
    connection.close()


def scanned_row(username="nova", **extra) -> ScanRow:
    row = ScanRow(username, DEFAULT)
    row.result = parse_newscan_account(raw_account(username=username, **extra))
    return row


def test_urls_posts_and_reels_newest_first_then_highlights(conn) -> None:
    account = scanned_row().result
    urls = batch_urls(conn, account)
    assert urls == [
        f"https://www.instagram.com/p/{A}/",
        f"https://www.instagram.com/p/{C}/",
        f"https://www.instagram.com/reel/{B}/",
        "https://www.instagram.com/stories/highlights/17991234567890123/",
    ]


def test_draft_is_a_new_account_with_owner_date_path_and_urls(conn) -> None:
    row = scanned_row()
    draft = build_newscan_draft(conn, [row], "  Chrome_NEWS ", "2026-12-18")
    assert (draft.batch_name, draft.default_start_now_date) == ("Chrome_NEWS", "2026-12-18")
    account = draft.accounts[0]
    assert (account.username, account.is_new_account, account.download_stories) == ("nova", True, False)
    assert (account.owner_id, account.start_init_date, account.destination_path) == (OWNER, "2014-06-26", DEFAULT)
    assert len(account.urls) == 4 and not account.is_renew and not account.is_catalog_update


def test_draft_uses_the_edited_path_of_the_row(conn) -> None:
    row = scanned_row()
    row.path = r"D:\Otra\NEWS"
    assert build_newscan_draft(conn, [row], "x", "2026-12-18").accounts[0].destination_path == r"D:\Otra\NEWS"


def test_draft_refuses_incomplete_or_unscanned_rows(conn) -> None:
    with pytest.raises(NewScanError):
        build_newscan_draft(conn, [ScanRow("ana", DEFAULT)], "x", "2026-12-18")
    with pytest.raises(NewScanError):
        build_newscan_draft(conn, [scanned_row(status="CUTOFF_NOT_REACHED", first_post_date="", first_post_media_id="")], "x", "2026-12-18")


def test_urls_completed_in_another_batch_are_left_out(conn) -> None:
    account_id = conn.execute(
        "INSERT INTO catalog_accounts (username, status_id, created_at, updated_at)"
        " VALUES ('nova', (SELECT id FROM catalog_account_statuses WHERE code='ENABLED'), 'x', 'x')"
    ).lastrowid
    batch_id = conn.execute(
        "INSERT INTO batches (name, schema_version, status_id, start_date, created_at, updated_at)"
        " VALUES ('old', '1.0', (SELECT id FROM batch_statuses WHERE code='DRAFT'), '2026-01-01', 'x', 'x')"
    ).lastrowid
    def first_id(table: str, code: str | None = None) -> int:
        where = f" WHERE code = '{code}'" if code else ""
        return int(conn.execute(f"SELECT id FROM {table}{where} ORDER BY id LIMIT 1").fetchone()[0])

    ba = conn.execute(
        "INSERT INTO batch_accounts (batch_id, catalog_account_id, status_id, sort_order, created_at, updated_at)"
        " VALUES (?, ?, ?, 0, 'x', 'x')",
        (batch_id, account_id, first_id("batch_account_statuses", "COMPLETED")),
    ).lastrowid
    conn.execute(
        "INSERT INTO batch_urls (batch_account_id, url, publication_type_id, source_id, status_id, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, 'x', 'x')",
        (ba, f"https://www.instagram.com/p/{A}/", first_id("publication_types"), first_id("url_sources"),
         first_id("batch_url_statuses", "COMPLETED")),
    )
    conn.commit()
    urls = batch_urls(conn, scanned_row().result)
    assert f"https://www.instagram.com/p/{A}/" not in urls and len(urls) == 3
    only = scanned_row(posts=[f"https://www.instagram.com/p/{A}/"], reels=[], highlights=[])
    assert build_newscan_draft(conn, [only], "x", "2026-12-18").accounts == []  # nothing new: left out


def test_suggested_name_and_suffix(conn) -> None:
    now = datetime(2026, 12, 18, 10, 0)
    assert suggest_newscan_batch_name(conn, now=now) == "Chrome_2026-12-18_NEWS"
    conn.execute(
        "INSERT INTO batches (name, schema_version, status_id, start_date, created_at, updated_at)"
        " VALUES ('Chrome_2026-12-18_NEWS', '1.0', (SELECT id FROM batch_statuses WHERE code='DRAFT'), 'x', 'x', 'x')"
    )
    assert suggest_newscan_batch_name(conn, now=now) == "Chrome_2026-12-18_NEWS_2"


def _save(conn, names):
    from ig_orchestrator.chrome_scan.feed import save_candidates
    from tests.chrome_scan.test_feed_gui import _feed_raw
    from ig_orchestrator.chrome_scan.feed import parse_feed_result

    save_candidates(conn, parse_feed_result(_feed_raw(new_accounts=[{"username": n} for n in names])))


def test_candidates_leave_pending_but_keep_dismissed_state(conn) -> None:
    _save(conn, ["nova", "otra", "tercera"])
    set_candidate_status(conn, ["otra"], "APPROVED")
    set_candidate_status(conn, ["tercera"], "RENAMED")
    assert mark_candidates_batched(conn, ["NOVA", "otra", "tercera", "nadie"], 7, "Lote 7") == 3
    by_name = {a.username: a for a in list_candidates(conn)}
    assert (by_name["nova"].status, by_name["nova"].batch_id, by_name["nova"].batch_name) == ("APPROVED", 7, "Lote 7")
    assert by_name["nova"].decided_at  # decision time stored when it was pending
    assert by_name["otra"].status == "APPROVED" and by_name["tercera"].status == "RENAMED"
    assert not tick_by_default(by_name["nova"])  # in a batch already: not ticked by default
    assert [a.username for a in list_candidates(conn, "NEW")] == []


def test_old_candidates_table_gets_the_batch_columns(tmp_path: Path) -> None:
    import sqlite3

    from ig_orchestrator.chrome_scan.schema import ensure_chrome_scan_schema

    connection = sqlite3.connect(tmp_path / "old.sqlite")
    connection.execute(
        """CREATE TABLE feed_candidate_accounts (id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
        status TEXT NOT NULL DEFAULT 'NEW' CHECK (status IN ('NEW','APPROVED','DISMISSED','RENAMED')),
        times_seen INTEGER NOT NULL DEFAULT 1, example_shortcode TEXT NOT NULL DEFAULT '', example_url TEXT NOT NULL DEFAULT '',
        follow_seen INTEGER NOT NULL DEFAULT 0, first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL,
        first_run_job_id TEXT, last_run_job_id TEXT, decided_at TEXT, origin TEXT NOT NULL DEFAULT 'UNKNOWN')"""
    )
    connection.execute("INSERT INTO feed_candidate_accounts (username, first_seen_at, last_seen_at) VALUES ('ana', 'x', 'x')")
    ensure_chrome_scan_schema(connection)
    ensure_chrome_scan_schema(connection)  # idempotent
    columns = {r[1] for r in connection.execute("PRAGMA table_info(feed_candidate_accounts)")}
    assert {"batch_id", "batch_name"} <= columns
    assert connection.execute("SELECT username, batch_id, batch_name FROM feed_candidate_accounts").fetchall() == [("ana", None, "")]
    connection.close()


# ------------------------------------------------------------------ window


def test_window_creates_the_batch_and_registers_the_accounts(tmp_path: Path, tk_root) -> None:
    from tests.chrome_scan.test_feed_gui import _App, _candidates, _db
    from ig_orchestrator.gui.batches.resume import load_batch_draft
    from ig_orchestrator.gui.chrome_scan.candidates_dialog import CandidatesDialog
    from ig_orchestrator.gui.chrome_scan.newscan_dialog import NewScanDialog
    from ig_orchestrator.gui.chrome_scan.table import TICK_NONE
    from ig_orchestrator.gui.i18n import t

    path, db, _ids = _db(tmp_path)
    _candidates(db)
    app = _App(db, path, tk_root)
    candidates = app._chrome_candidates_window = CandidatesDialog(app)
    loaded = []
    app._load_persisted_draft = lambda batch_id, draft: loaded.append((batch_id, draft))
    plan = plan_from_candidates([a for a in list_candidates(db) if a.username in ("nova", "otra")])
    dialog = NewScanDialog(app, plan)
    assert dialog.name_var.get() == suggest_newscan_batch_name(db) and "disabled" in dialog.batch_button.state()
    assert dialog.create_batch() is False and dialog.status.get() == t("ns.nothing_ticked")

    apply_account(dialog.rows, parse_newscan_account(raw_account(username="nova")))
    apply_account(dialog.rows, parse_newscan_account(raw_account(username="otra", status="NOT_FOUND", owner_id="", first_post_date="")))
    dialog.ticked.add("nova")
    dialog.refresh()
    assert "disabled" not in dialog.batch_button.state()
    dialog.name_var.set("  ")
    assert dialog.create_batch() is False and dialog.status.get() == t("chrome.name_required")
    dialog.name_var.set("Chrome_NEWS")
    assert dialog.create_batch() is True

    # batch saved as a draft with the account as «new account»
    batch = db.execute("SELECT id, name FROM batches WHERE name = 'Chrome_NEWS'").fetchone()
    assert batch is not None and dialog.batch_id == batch[0]
    draft = load_batch_draft(db, batch[0])
    assert [a.username for a in draft.accounts] == ["nova"]
    account = draft.accounts[0]
    assert account.is_new_account and account.owner_id == OWNER and account.start_init_date == "2014-06-26"
    assert account.destination_path == DEFAULT and len(account.urls) == 4
    # ...and registered in the catalog (account_history) when saving the batch
    row = db.execute(
        "SELECT a.instagram_user_id, a.start_init_date, f.full_path FROM catalog_accounts a "
        "LEFT JOIN catalog_folders f ON f.id = a.folder_id WHERE a.username = 'nova' COLLATE NOCASE"
    ).fetchone()
    assert row[0] == OWNER and row[1] == "2014-06-26" and row[2].endswith("02.NEWS")
    # the candidate left «Pendientes», the window shows the batch, the row cannot be ticked again
    nova = next(a for a in list_candidates(db) if a.username == "nova")
    assert (nova.status, nova.batch_id, nova.batch_name) == ("APPROVED", batch[0], "Chrome_NEWS")
    assert dialog.rows[0].batch_name == "Chrome_NEWS" and dialog.tree.set("0", "tick") == TICK_NONE
    assert t("ns.in_batch", name="Chrome_NEWS") in dialog.tree.set("0", "reason")
    assert dialog.tree.set("0", "tick") == TICK_NONE and not dialog.ticked
    dialog.toggle_tick(0)
    assert dialog.status.get() == t("ns.already_in_batch", account="nova", name="Chrome_NEWS")
    assert dialog.name_var.get() == suggest_newscan_batch_name(db)  # a fresh suggestion for the next batch
    assert "disabled" not in dialog.open_batch_button.state()
    assert "nova" not in [a.username for a in candidates.accounts]  # reloaded: no longer pending
    candidates.filter_var.set("APPROVED")
    candidates.reload()
    shown = {candidates.accounts[int(i)].username: candidates.tree.set(i, "batch") for i in candidates.tree.get_children()}
    assert shown == {"nova": "Chrome_NEWS"}
    dialog.open_batch()
    assert loaded and loaded[0][0] == batch[0]
    dialog.on_close()
    candidates.on_close()
    db.close()
