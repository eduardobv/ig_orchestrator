from __future__ import annotations

from pathlib import Path

from ig_orchestrator.db import connect, init_database
from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
from ig_orchestrator.gui.batch_draft_service import save_batch_draft
from ig_orchestrator.gui.batches.eta import (
    average_seconds_per_url,
    estimate_seconds,
    format_batch_date,
    format_duration,
    pending_url_counts,
)
from ig_orchestrator.telemetry.schema import ensure_telemetry_schema


def test_format_batch_date() -> None:
    assert format_batch_date("2026-11-15 10:20:30") == "2026-11-15 10:20.30"
    assert format_batch_date("2026-11-15T10:20:30.123456") == "2026-11-15 10:20.30"
    assert format_batch_date("garbage") == "garbage"


def test_format_duration() -> None:
    assert format_duration(None) == "—"
    assert format_duration(45) == "45 s"
    assert format_duration(125) == "2 min 05 s"
    assert format_duration(3900) == "1 h 05 min"


def test_estimate_seconds() -> None:
    assert estimate_seconds(10, 8.0, 2.0) == 100.0
    assert estimate_seconds(0, 8.0, 2.0) is None
    assert estimate_seconds(10, None, 2.0) is None


def test_average_and_pending_counts(tmp_path: Path) -> None:
    db_path = tmp_path / "orchestrator.db"
    init_database(db_path)
    with connect(db_path) as connection:
        assert average_seconds_per_url(connection) is None  # no telemetry table yet
        ensure_telemetry_schema(connection)
        assert average_seconds_per_url(connection) is None
        for total_ms, outcome in ((4000, "COMPLETED"), (8000, "COMPLETED"), (99000, "FAILED")):
            connection.execute(
                "INSERT INTO url_job_attempts (url_job_id, started_at, finished_at,"
                " t_total_ms, outcome) VALUES (1, 'a', 'b', ?, ?)",
                (total_ms, outcome),
            )
        assert average_seconds_per_url(connection) == 6.0
        draft = BatchDraft(
            batch_name="eta_batch",
            default_start_now_date="2026-10-27",
            accounts=[
                AccountDraft(
                    username="eta_user",
                    urls=[
                        "https://www.instagram.com/reel/R1/",
                        "https://www.instagram.com/reel/R2/",
                    ],
                    start_now_date="2026-10-27",
                )
            ],
        )
        batch_id = save_batch_draft(draft, connection).batch.id
        counts = pending_url_counts(connection)
        assert counts.get(batch_id) == 2
