"""feat-gui-37: per-URL result callback and stop after N consecutive failed URLs."""

from __future__ import annotations

import asyncio
from pathlib import Path

from tests.orchestration.test_account_orchestrator import (  # type: ignore
    FakeUrlJobProcessor,
    _create_job,
    _stored_account,
)

from ig_orchestrator.cli.main import _print_url_result
from ig_orchestrator.gui.run.process_runner import build_run_continue_command
from ig_orchestrator.models import UrlJobStatus, UrlSource
from ig_orchestrator.orchestration import AccountOrchestrator, AccountOrchestratorConfig

F = UrlJobStatus.RETRY_PENDING
C = UrlJobStatus.COMPLETED


def _run(tmp_path: Path, outcomes: list[UrlJobStatus], *, limit: int):
    stored = _stored_account(tmp_path)
    jobs = [
        _create_job(
            stored.job_repo,
            stored.account.id,
            UrlSource.INPUT_URL,
            url=f"https://www.instagram.com/reel/AAA{index}/",
        )
        for index in range(len(outcomes))
    ]
    processor = FakeUrlJobProcessor(
        stored.job_repo, {job.id: [outcome] for job, outcome in zip(jobs, outcomes, strict=True)}
    )
    seen: list[tuple[str, bool]] = []
    orchestrator = AccountOrchestrator(
        account_repository=stored.account_repo,
        url_job_repository=stored.job_repo,
        download_repository=stored.download_repo,
        run_repository=stored.run_repo,
        url_job_processor=processor,
        config=AccountOrchestratorConfig(
            stop_after_failures=limit,
            url_result_callback=lambda _account, job, retry: seen.append((job.status.value, retry)),
        ),
    )
    asyncio.run(orchestrator.process_account(stored.account.id))
    return orchestrator, processor, seen, stored


def test_stops_after_n_consecutive_failures(tmp_path: Path) -> None:
    orchestrator, processor, seen, stored = _run(tmp_path, [F, F, C, C, C], limit=2)

    assert orchestrator.stopped_by_failures is True
    assert len(processor.calls) == 2  # the other three URLs were never sent
    assert seen == [("RETRY_PENDING", False), ("RETRY_PENDING", False)]
    untouched = [j for j in stored.job_repo.list_by_account(stored.account.id) if j.status is UrlJobStatus.PENDING]
    assert len(untouched) == 3


def test_a_success_resets_the_failure_counter(tmp_path: Path) -> None:
    orchestrator, processor, seen, _stored = _run(tmp_path, [F, C, F, C, F], limit=2)

    assert orchestrator.stopped_by_failures is False
    assert len(processor.calls) >= 5
    assert [status for status, _retry in seen[:5]] == [
        "RETRY_PENDING", "COMPLETED", "RETRY_PENDING", "COMPLETED", "RETRY_PENDING"
    ]


def test_limit_zero_never_stops(tmp_path: Path) -> None:
    orchestrator, processor, _seen, _stored = _run(tmp_path, [F, F, F, F], limit=0)

    assert orchestrator.stopped_by_failures is False
    assert len(processor.calls) >= 4


def test_url_result_line_for_the_gui(capsys) -> None:
    from types import SimpleNamespace

    account = SimpleNamespace(username="alice")
    ok = SimpleNamespace(status=UrlJobStatus.COMPLETED, last_error_type=None)
    bad = SimpleNamespace(status=UrlJobStatus.RETRY_PENDING, last_error_type="MEDIA_NOT_FOUND")

    _print_url_result(account, ok, False)
    _print_url_result(account, bad, True)

    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        "[GUI_URL_RESULT] alice: OK",
        "[GUI_URL_RESULT] alice: FAIL MEDIA_NOT_FOUND retry",
    ]


def test_run_continue_command_carries_the_failure_limit() -> None:
    command = build_run_continue_command(5, account_ids=frozenset({3}), stop_after_failures=4)
    assert command[-4:] == ["--accounts", "3", "--stop-after-failures", "4"]
    assert "--stop-after-failures" not in build_run_continue_command(5)
