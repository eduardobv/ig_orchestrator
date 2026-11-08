"""v4.30.1: the error types written by the code must exist in ``bot_errors``.

On the GUI database ``url_jobs.last_error_type`` is a foreign key to ``bot_errors``;
a code without a row was stored as NULL, so the bot-down guard never saw a
silent bot (batch 184 on inst1).
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest

from ig_orchestrator.db import (
    AccountRepository,
    BatchRepository,
    UrlJobRepository,
    connect,
    init_gui_database,
)
from ig_orchestrator.models import (
    Account,
    AccountStatus,
    InputBatch,
    InputBatchStatus,
    PublicationType,
    UrlJob,
    UrlJobStatus,
    UrlSource,
)

SRC = Path(__file__).resolve().parents[2] / "src" / "ig_orchestrator"


def _job(connection) -> tuple[UrlJobRepository, UrlJob]:
    batch = BatchRepository(connection).create(
        InputBatch(batch_name="codes", schema_version="1.0", status=InputBatchStatus.DRAFT)
    )
    account = AccountRepository(connection).create(
        Account(
            batch_id=batch.id,
            username="alice",
            start_now_date=date.today(),
            download_stories=False,
            status=AccountStatus.PENDING,
        )
    )
    repo = UrlJobRepository(connection)
    job = repo.create(
        UrlJob(
            account_id=account.id,
            url="https://www.instagram.com/p/DJryedPJmGk/",
            publication_type=PublicationType.POST,
            source=UrlSource.INPUT_URL,
            status=UrlJobStatus.PENDING,
        )
    )
    return repo, job


@pytest.mark.parametrize(
    "code",
    [
        "NO_BOT_RESPONSE",
        "RETRY_PENDING",
        "NO_FILES_DETECTED",
        "MOVE_FILES_FAILED",
        "SEND_MESSAGE_FAILED",
        "MANUAL_ACCOUNT_REMOVAL",
    ],
)
def test_internal_error_codes_survive_a_round_trip(tmp_path: Path, code: str) -> None:
    db_path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(db_path)
    with connect(db_path) as connection:
        repo, job = _job(connection)
        stored = repo.update_error(
            job.id,
            status=UrlJobStatus.RETRY_PENDING,
            last_error="x",
            last_error_type=code,
            non_retryable=False,
        )
        assert stored.last_error_type == code
        assert repo.get_by_id(job.id).last_error_type == code


def test_every_error_type_literal_in_the_code_has_a_bot_errors_row(tmp_path: Path) -> None:
    pattern = re.compile(r'last_error_type="([A-Z_]+)"')
    used = set()
    for path in SRC.rglob("*.py"):
        used.update(pattern.findall(path.read_text(encoding="utf-8")))
    assert "NO_BOT_RESPONSE" in used
    db_path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(db_path)
    with connect(db_path) as connection:
        known = {row["code"] for row in connection.execute("SELECT code FROM bot_errors")}
    assert used <= known, used - known


def test_migration_restores_the_type_of_old_silent_jobs(tmp_path: Path) -> None:
    from ig_orchestrator.db.gui_migrations import apply_gui_migrations
    from ig_orchestrator.orchestration.retry_policy import NO_BOT_RESPONSE_TEXT

    db_path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(db_path)
    with connect(db_path) as connection:
        repo, job = _job(connection)
        connection.execute(
            "UPDATE batch_urls SET last_error_text = ?, last_error_id = NULL WHERE id = ?",
            (NO_BOT_RESPONSE_TEXT, job.id),
        )
        connection.commit()
        assert repo.get_by_id(job.id).last_error_type is None

        apply_gui_migrations(connection)

        assert repo.get_by_id(job.id).last_error_type == "NO_BOT_RESPONSE"
