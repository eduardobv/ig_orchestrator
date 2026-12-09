"""feat-uc4-8: a batch with too many undownloaded URLs is not published automatically."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ig_orchestrator.exchange.manifest import read_package
from ig_orchestrator.exchange.publish import (
    DEFAULT_MAX_PENDING,
    pending_url_counts,
    publish_batches,
    read_max_pending,
    split_by_pending,
    unpublished_batches,
    write_max_pending,
)
from tests.exchange.test_publish_import import add_batch, make_db

SQL_DIR = Path(__file__).resolve().parents[2] / "inst_sync" / "sql"


def _urls(status: str, count: int, prefix: str = "p") -> list[tuple]:
    return [(f"https://www.instagram.com/p/{prefix}{i}/", "POST", status, None, 0) for i in range(count)]


def test_pending_counts_ignore_completed_and_final_failures(tmp_path: Path) -> None:
    conn = make_db(tmp_path / "db.sqlite")
    done = add_batch(conn, "done", "PARTIAL", {"a": _urls("COMPLETED", 3) + _urls("FAILED_FINAL", 2, "f")})
    mixed = add_batch(
        conn, "mixed", "PARTIAL",
        {"b": _urls("PENDING", 4) + _urls("RETRY_PENDING", 2, "r") + _urls("SENT_TO_BOT", 1, "s")
         + _urls("COMPLETED", 5, "c")},
    )
    assert pending_url_counts(conn, [done, mixed]) == {done: 0, mixed: 7}
    assert pending_url_counts(conn, []) == {}
    conn.close()


def test_default_limit_is_ten_and_invalid_values_fall_back(tmp_path: Path) -> None:
    conn = make_db(tmp_path / "db.sqlite")
    assert read_max_pending(conn) == DEFAULT_MAX_PENDING == 10
    write_max_pending(conn, 25)
    assert read_max_pending(conn) == 25
    write_max_pending(conn, -3)
    assert read_max_pending(conn) == 0
    conn.execute("UPDATE app_settings SET value = 'x' WHERE key = 'exchange.auto_publish_max_pending'")
    assert read_max_pending(conn) == DEFAULT_MAX_PENDING
    conn.close()


def test_split_by_pending_blocks_only_batches_over_the_limit(tmp_path: Path) -> None:
    conn = make_db(tmp_path / "db.sqlite")
    ok = add_batch(conn, "ok", "PARTIAL", {"a": _urls("COMPLETED", 20) + _urls("PENDING", 10, "q")})
    over = add_batch(conn, "over", "PARTIAL", {"b": _urls("PENDING", 11)})
    finished = add_batch(conn, "finished", "COMPLETED", {"c": _urls("COMPLETED", 3)})

    allowed, blocked, limit = split_by_pending(conn, [ok, over, finished])
    assert (allowed, blocked, limit) == ([ok, finished], {over: 11}, 10)

    write_max_pending(conn, 0)  # only finished batches
    allowed, blocked, _ = split_by_pending(conn, [ok, over, finished])
    assert allowed == [finished] and set(blocked) == {ok, over}
    conn.close()


def test_the_update212_case_is_blocked(tmp_path: Path) -> None:
    """652 pending URLs after the bot went down: never published on its own."""

    conn = make_db(tmp_path / "db.sqlite")
    batch = add_batch(
        conn, "update212", "PARTIAL",
        {"x": _urls("COMPLETED", 740, "c") + _urls("PENDING", 639, "p") + _urls("RETRY_PENDING", 13, "r")
         + _urls("FAILED_FINAL", 2, "f")},
    )
    allowed, blocked, _ = split_by_pending(conn, [batch])
    assert allowed == [] and blocked == {batch: 652}
    conn.close()


def test_manifest_reports_pending_urls_for_the_pull(tmp_path: Path) -> None:
    conn = make_db(tmp_path / "db.sqlite")
    work = tmp_path / "work"
    (work / "a").mkdir(parents=True)
    (work / "a" / "1.jpg").write_bytes(b"x" * 5)
    shared = tmp_path / "shared"
    shared.mkdir()
    batch = add_batch(conn, "partial", "PARTIAL", {"a": _urls("COMPLETED", 2) + _urls("PENDING", 3, "q")})
    result = publish_batches(conn, [batch], work, shared, instance="inst1", mode="COPY")
    assert result.ok
    assert read_package(result.path).pending_urls == 3
    conn.close()


def test_reopen_sql_makes_the_batch_publishable_again_and_is_inert_elsewhere(tmp_path: Path) -> None:
    script = next(SQL_DIR.glob("001_*.sql")).read_text(encoding="utf-8")
    conn = make_db(tmp_path / "db.sqlite")
    batch = add_batch(conn, "update212", "PARTIAL", {"x": _urls("PENDING", 50)})
    conn.execute(
        "INSERT INTO exchange_publications (package_id, batch_ids, status, created_at, updated_at)"
        " VALUES ('8e01ffb704464f6c91067cca88af3eb9', ?, 'PUBLISHED', 'n', 'n')", (json.dumps([batch]),))
    conn.commit()
    assert unpublished_batches(conn) == []

    conn.executescript(script)
    assert [b for b, _n, _s in unpublished_batches(conn)] == [batch]
    status = conn.execute("SELECT status FROM exchange_publications").fetchone()[0]
    assert status == "FAILED"

    # another instance: no matching row, nothing changes
    other = sqlite3.connect(tmp_path / "other.sqlite")
    other.execute("CREATE TABLE exchange_publications (package_id TEXT, status TEXT, error TEXT, updated_at TEXT)")
    other.execute("INSERT INTO exchange_publications VALUES ('zzz', 'PUBLISHED', NULL, 'n')")
    other.executescript(script)
    assert other.execute("SELECT status FROM exchange_publications").fetchone()[0] == "PUBLISHED"
    other.close()
    conn.close()


def test_resume_sql_makes_the_stopped_batch_visible_in_the_batches_modal(tmp_path: Path) -> None:
    from ig_orchestrator.gui.batches.resume import list_pending_batches

    script = (SQL_DIR / "002_resume_visible_update212.sql").read_text(encoding="utf-8")
    conn = make_db(tmp_path / "db.sqlite")
    batch = add_batch(
        conn, "descargas_2026_11_10_update212", "PARTIAL",
        {"cut": _urls("COMPLETED", 3, "c") + _urls("PENDING", 4, "p"),   # stopped by the guard
         "done": _urls("COMPLETED", 2, "d")},                              # really finished
    )
    other = add_batch(conn, "otro_lote", "PARTIAL", {"z": _urls("PENDING", 2, "z")})
    failed = conn.execute("SELECT id FROM batch_account_statuses WHERE code = 'FAILED'").fetchone()[0]
    conn.execute("UPDATE batch_accounts SET status_id = ? WHERE batch_id IN (?, ?)"
                 " AND catalog_account_id IN (SELECT id FROM catalog_accounts WHERE username IN ('cut', 'z'))",
                 (failed, batch, other))
    conn.commit()
    assert list_pending_batches(conn) == []  # the reported symptom

    conn.executescript(script)
    shown = {b.batch_id for b in list_pending_batches(conn)}
    assert shown == {batch}  # the other batch (different name) is untouched
    statuses = dict(conn.execute("SELECT username, status FROM accounts WHERE batch_id = ?", (batch,)).fetchall())
    assert statuses == {"cut": "PARTIAL", "done": "COMPLETED"}
    other_status = conn.execute("SELECT status FROM accounts WHERE batch_id = ?", (other,)).fetchone()[0]
    assert other_status == "FAILED"
    conn.close()
