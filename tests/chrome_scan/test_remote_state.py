"""A worker scans with the state received from the main instance (feat-uc4-13)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.job import JobOptions, plan_job, recent_media_ids
from ig_orchestrator.chrome_scan.result import AccountResult, ScanResult, plan_import
from ig_orchestrator.db import Instance, InstanceRepository, connect, init_gui_database

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
SECOND = 1000 << 23
BASE = 3_500_000_000_000_000_000
CUTOFF = BASE + 1_000_000 * SECOND


def url(media_id: int) -> str:
    code, value = "", media_id
    while value:
        code = _ALPHABET[value % 64] + code
        value //= 64
    return f"https://www.instagram.com/p/{code}/"


def later(days: int) -> int:
    return CUTOFF + days * 86_400 * SECOND


@pytest.fixture()
def db(tmp_path: Path):
    path = tmp_path / "inst1.sqlite"
    init_gui_database(path)
    conn = connect(path)
    InstanceRepository(conn).save(Instance(None, "inst1", "WORKER", True))
    yield conn
    conn.close()


def lookup(conn, table: str, code: str) -> int:
    return conn.execute(f"SELECT id FROM {table} WHERE code = ?", (code,)).fetchone()[0]


def account(conn, username: str, owner: str = "") -> int:
    return conn.execute(
        "INSERT INTO catalog_accounts (username, instagram_user_id, status_id, created_at, updated_at)"
        " VALUES (?, ?, ?, 'x', 'x')",
        (username, owner or None, lookup(conn, "catalog_account_statuses", "ENABLED"))).lastrowid


def receive(conn, username: str = "ana", cutoff: int | None = CUTOFF, owner: str = "", known=(), done=(),
            private: bool = False, former=(), age_days: int = 0) -> None:
    entry = {"username": username, "former_usernames": list(former), "owner_id": owner,
             "cutoff": None if cutoff is None else str(cutoff), "known_ids": [str(i) for i in known],
             "done_ids": [str(i) for i in done], "story_ids": [], "private": private}
    conn.execute("INSERT OR REPLACE INTO remote_scan_state (source, username, owner_id, payload)"
                 " VALUES ('pc1', ?, ?, ?)", (username, owner, json.dumps(entry)))
    conn.execute(
        "INSERT OR REPLACE INTO app_settings (key, value, value_type, updated_at)"
        " VALUES ('exchange.scan_state_applied.pc1', ?, 'TEXT', 'x')",
        ((NOW - timedelta(days=age_days)).isoformat(),))


def urls_in_batch(conn, account_id: int, *items: tuple[int, str]) -> None:
    batch = conn.execute(
        "INSERT INTO batches (name, schema_version, status_id, start_date, created_at, updated_at)"
        " VALUES ('b', '1.0', ?, 'x', 'x', 'x')", (lookup(conn, "batch_statuses", "COMPLETED"),)).lastrowid
    row = conn.execute(
        "INSERT INTO batch_accounts (batch_id, catalog_account_id, download_stories, is_new_account,"
        " is_catalog_update, status_id, working_folder_rel, sort_order, priority, created_at, updated_at)"
        " VALUES (?, ?, 0, 0, 0, ?, 'x', 1, 0, 'x', 'x')",
        (batch, account_id, lookup(conn, "batch_account_statuses", "COMPLETED"))).lastrowid
    for media_id, status in items:
        conn.execute(
            "INSERT INTO batch_urls (batch_account_id, url, publication_type_id, source_id, status_id, retries,"
            " non_retryable, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 0, 0, 'x', 'x')",
            (row, url(media_id), lookup(conn, "publication_types", "UNKNOWN"),
             lookup(conn, "url_sources", "INPUT_URL"), lookup(conn, "batch_url_statuses", status)))


def only(conn, account_id: int):
    plan = plan_job(conn, account_ids=[account_id], options=JobOptions(recent_check=24), now=NOW)
    return plan, (plan.candidates[0] if plan.candidates else None)


def imported(conn, urls: list[int], gaps: list[int] = []):
    scan = ScanResult("job", None, "", "", [
        AccountResult("ana", "OK", urls=[url(i) for i in urls], gaps=[url(i) for i in gaps])])
    return plan_import(conn, scan).accounts[0].urls


def test_an_account_without_own_index_is_scanned_with_the_received_cutoff(db) -> None:
    ana = account(db, "ana")
    bea = account(db, "bea")
    receive(db, owner="111", private=True, known=[CUTOFF])

    plan, ana_row = only(db, ana)
    assert (ana_row.cutoff_media_id, ana_row.owner_id, ana_row.is_private, ana_row.remote) == (
        CUTOFF, "111", True, True)
    assert (plan.stale, plan.stale_remote) == ([], [])
    assert only(db, bea)[0].not_in_main == ["bea"]  # not active on the main instance
    receive(db, "bea", cutoff=None)
    assert only(db, bea)[0].skipped_no_files == ["bea"]  # never scanned from zero


def test_cutoff_takes_the_newest_of_own_index_received_and_own_downloads(db) -> None:
    ana = account(db, "ana")
    db.execute("INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
               " VALUES (?, 0, 1, ?, '2026-01-01T00:00:00+00:00', 'scanner')", (ana, later(1)))
    receive(db)
    assert only(db, ana)[1].cutoff_media_id == later(1)

    urls_in_batch(db, ana, (later(2), "COMPLETED"), (later(3), "FAILED_FINAL"), (later(4), "COMPLETED"),
                  (later(5), "PENDING"), (later(6), "COMPLETED"))
    # a failed-for-good URL does not hold it back, a pending one does
    assert only(db, ana)[1].cutoff_media_id == later(4)


def test_an_old_received_state_is_reported_apart(db) -> None:
    ana = account(db, "ana")
    receive(db, age_days=30)

    plan, _row = only(db, ana)

    assert plan.stale == [] and [c.username for c in plan.stale_remote] == ["ana"]


def test_import_skips_what_the_main_instance_already_has(db) -> None:
    account(db, "ana")
    receive(db, known=[later(10)], done=[later(20)])
    old_pinned, gap = CUTOFF - 500 * 86_400 * SECOND, CUTOFF - 86_400 * SECOND

    assert imported(db, [old_pinned, CUTOFF, later(10), later(10) + 60 * SECOND, later(20), later(30)],
                    gaps=[gap]) == [url(later(30)), url(gap)]
    assert str(later(20)) in recent_media_ids(db, 1, 5, "ana")


def test_matched_by_instagram_id_or_former_name_but_not_by_a_reused_name(db) -> None:
    renamed = account(db, "new_name", "111")
    former = account(db, "old_here")
    other = account(db, "ana", "999")
    receive(db, username="ana", owner="111")
    receive(db, username="newer", former=["old_here"])

    assert only(db, renamed)[1].cutoff_media_id == CUTOFF
    assert only(db, former)[1].cutoff_media_id == CUTOFF
    assert only(db, other)[1] is None


def test_the_main_instance_ignores_all_of_it(db) -> None:
    ana = account(db, "ana")
    receive(db)
    urls_in_batch(db, ana, (later(2), "COMPLETED"))
    db.execute("UPDATE instances SET role = 'MAIN'")

    assert only(db, ana)[1] is None
    assert imported(db, [CUTOFF - SECOND * 9999]) == [url(CUTOFF - SECOND * 9999)]

def test_a_worker_scans_only_what_the_main_instance_sends_as_active(db) -> None:
    ana = account(db, "ana")
    old = account(db, "old")  # archived or deleted on the main instance: not in its list
    for account_id in (ana, old):
        db.execute("INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
                   " VALUES (?, 0, 1, ?, 'x', 'SCAN')", (account_id, CUTOFF))
    everything = plan_job(db, account_ids=[ana, old], now=NOW)  # nothing received yet: as before
    assert [c.username for c in everything.candidates] == ["ana", "old"] and not everything.not_in_main

    receive(db)
    plan = plan_job(db, account_ids=[ana, old], now=NOW)
    assert [c.username for c in plan.candidates] == ["ana"]
    assert plan.not_in_main == ["old"] and not plan.skipped_no_files


def test_the_main_instance_is_never_filtered(db) -> None:
    ana = account(db, "ana")
    bea = account(db, "bea")
    for account_id in (ana, bea):
        db.execute("INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
                   " VALUES (?, 0, 1, ?, 'x', 'SCAN')", (account_id, CUTOFF))
    receive(db)
    db.execute("UPDATE instances SET role = 'MAIN'")
    assert len(plan_job(db, account_ids=[ana, bea], now=NOW).candidates) == 2


def test_the_job_carries_the_stories_the_main_instance_has(db) -> None:
    ana = account(db, "ana")
    receive(db)
    db.execute("UPDATE remote_scan_state SET payload = json_set(payload, '$.story_ids', json(?))",
               (json.dumps([str(CUTOFF + 2), str(CUTOFF + 1)]),))
    plan = plan_job(db, account_ids=[ana], now=NOW)
    assert plan.to_dict(db)["accounts"][0]["known_story_ids"] == [str(CUTOFF + 1), str(CUTOFF + 2)]
    plan.options = JobOptions(stories=False)
    assert plan.to_dict(db)["accounts"][0]["known_story_ids"] == []
    db.execute("UPDATE instances SET role = 'MAIN'")
    plan.options = JobOptions()
    assert plan.to_dict(db)["accounts"][0]["known_story_ids"] == []
