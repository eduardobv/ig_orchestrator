from __future__ import annotations

from pathlib import Path

import pytest

from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.batches.bot_complete import (
    finish_bot_completion,
    list_failed_candidates,
    mark_account_needs_rename,
    reset_failed_urls,
)
from ig_orchestrator.gui.batches.resume import mark_accounts_renamed

NOW = "2026-10-10T10:00:00"


def code_id(conn, table: str, code: str) -> int:
    return conn.execute(f"SELECT id FROM {table} WHERE code = ?", (code,)).fetchone()[0]


def build(conn, *, batch_status="PARTIAL", account_status="FAILED", urls=None):
    """One batch, one account, URLs: list of (suffix, type, status)."""

    urls = urls or [("a", "POST", "COMPLETED"), ("b", "REEL", "FAILED_FINAL"), ("c", "POST", "FAILED_FINAL")]
    batch_id = conn.execute(
        "INSERT INTO batches (name, schema_version, status_id, start_date, created_at, updated_at)"
        " VALUES ('b', '1.0', ?, '2026-10-10', ?, ?)",
        (code_id(conn, "batch_statuses", batch_status), NOW, NOW),
    ).lastrowid
    catalog = conn.execute(
        "INSERT INTO catalog_accounts (username, instagram_user_id, status_id, created_at, updated_at)"
        " VALUES ('alice', 'id_alice', 1, ?, ?)", (NOW, NOW)).lastrowid
    ba = conn.execute(
        "INSERT INTO batch_accounts (batch_id, catalog_account_id, download_stories, is_new_account, status_id,"
        " sort_order, created_at, updated_at) VALUES (?, ?, 0, 0, ?, 1, ?, ?)",
        (batch_id, catalog, code_id(conn, "batch_account_statuses", account_status), NOW, NOW),
    ).lastrowid
    for suffix, ptype, status in urls:
        conn.execute(
            "INSERT INTO batch_urls (batch_account_id, url, publication_type_id, source_id, status_id, retries,"
            " non_retryable, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 3, ?, ?, ?)",
            (ba, f"https://www.instagram.com/p/{suffix}/", code_id(conn, "publication_types", ptype),
             code_id(conn, "url_sources", "INPUT_URL"), code_id(conn, "batch_url_statuses", status),
             int(status == "FAILED_FINAL"), NOW, NOW),
        )
    conn.commit()
    account_id = conn.execute("SELECT id FROM accounts WHERE batch_id = ?", (batch_id,)).fetchone()[0]
    return batch_id, account_id


def statuses(conn, account_id):
    return {
        r["url"][-2]: r["status"]
        for r in conn.execute("SELECT url, status FROM url_jobs WHERE account_id = ?", (account_id,))
    }


@pytest.fixture()
def conn(tmp_path: Path):
    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    connection = connect(db)
    yield connection
    connection.close()


def test_reset_reopens_only_the_chosen_failed_urls(conn) -> None:
    batch_id, account_id = build(conn, batch_status="AWAITING_RENAME", account_status="COMPLETED")
    candidates = list_failed_candidates(conn, account_id)
    assert [c.publication_type for c in candidates] == ["REEL", "POST"]

    reopened = reset_failed_urls(conn, batch_id=batch_id, account_id=account_id, job_ids=[candidates[0].job_id])

    assert reopened == 1
    assert statuses(conn, account_id) == {"a": "COMPLETED", "b": "PENDING", "c": "FAILED_FINAL"}
    row = conn.execute("SELECT retries, non_retryable FROM url_jobs WHERE id = ?", (candidates[0].job_id,)).fetchone()
    assert (row["retries"], row["non_retryable"]) == (0, 0)
    assert conn.execute("SELECT status FROM accounts WHERE id = ?", (account_id,)).fetchone()[0] == "PARTIAL"
    assert conn.execute("SELECT status FROM input_batches WHERE id = ?", (batch_id,)).fetchone()[0] == "PARTIAL"


def test_reset_refuses_a_finished_batch(conn) -> None:
    batch_id, account_id = build(conn, batch_status="COMPLETED")
    ids = [c.job_id for c in list_failed_candidates(conn, account_id)]
    with pytest.raises(ValueError):
        reset_failed_urls(conn, batch_id=batch_id, account_id=account_id, job_ids=ids)


def test_finish_closes_what_the_run_did_not_reach(conn) -> None:
    batch_id, account_id = build(conn)
    ids = [c.job_id for c in list_failed_candidates(conn, account_id)]
    reset_failed_urls(conn, batch_id=batch_id, account_id=account_id, job_ids=ids)
    # The run completed "b" and was stopped before "c".
    conn.execute("UPDATE url_jobs SET status = 'COMPLETED' WHERE id = ?", (ids[0],))
    conn.commit()

    result = finish_bot_completion(conn, account_id=account_id, job_ids=ids)

    assert (result.completed, result.restored, result.still_failed) == (1, 1, 0)
    assert statuses(conn, account_id) == {"a": "COMPLETED", "b": "COMPLETED", "c": "FAILED_FINAL"}
    assert result.account_status == "PARTIAL"


def test_completed_download_sends_a_renamed_account_back_to_rename(conn) -> None:
    batch_id, account_id = build(conn, batch_status="AWAITING_RENAME", account_status="COMPLETED")
    mark_accounts_renamed(conn, batch_id=batch_id, account_ids=[account_id])
    ids = [c.job_id for c in list_failed_candidates(conn, account_id)]
    reset_failed_urls(conn, batch_id=batch_id, account_id=account_id, job_ids=ids)
    conn.execute("UPDATE url_jobs SET status = 'COMPLETED' WHERE id = ?", (ids[0],))
    conn.commit()

    result = finish_bot_completion(conn, account_id=account_id, job_ids=ids)

    assert result.needs_rename is True
    assert conn.execute("SELECT renamed_at FROM accounts WHERE id = ?", (account_id,)).fetchone()[0] is None


def test_nothing_downloaded_keeps_the_account_renamed(conn) -> None:
    batch_id, account_id = build(conn, batch_status="AWAITING_RENAME", account_status="COMPLETED")
    mark_accounts_renamed(conn, batch_id=batch_id, account_ids=[account_id])
    ids = [c.job_id for c in list_failed_candidates(conn, account_id)]
    reset_failed_urls(conn, batch_id=batch_id, account_id=account_id, job_ids=ids)
    # Both URLs fail again.
    conn.execute(f"UPDATE url_jobs SET status = 'FAILED_FINAL' WHERE id IN ({','.join('?' * len(ids))})", ids)
    conn.commit()

    result = finish_bot_completion(conn, account_id=account_id, job_ids=ids)

    assert (result.completed, result.needs_rename) == (0, False)
    assert conn.execute("SELECT renamed_at FROM accounts WHERE id = ?", (account_id,)).fetchone()[0] is not None
    assert mark_account_needs_rename(conn, account_id) is True  # the HTTP path uses this directly
