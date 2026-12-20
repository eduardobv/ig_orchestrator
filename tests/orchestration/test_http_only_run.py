"""feat-run-45: a whole batch over HTTP behaves like the normal run (order, statuses), no bot."""

from __future__ import annotations

import asyncio
import dataclasses
from pathlib import Path

from ig_orchestrator.db import (
    AccountRepository,
    BatchRepository,
    DownloadRepository,
    RunRepository,
    UrlJobRepository,
    init_database,
)
from ig_orchestrator.db.connection import connect
from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
from ig_orchestrator.gui.batch_draft_service import save_batch_draft
from ig_orchestrator.http_fallback.client import MediaFile
from ig_orchestrator.http_fallback.config import HttpFallbackConfig
from ig_orchestrator.http_fallback.coordinator import HttpFallbackCoordinator
from ig_orchestrator.models import AccountStatus, UrlJobStatus
from ig_orchestrator.orchestration.account_orchestrator import (
    AccountOrchestrator,
    AccountOrchestratorConfig,
)
from ig_orchestrator.orchestration.batch_orchestrator import (
    BatchOrchestrator,
    BatchOrchestratorConfig,
)
from ig_orchestrator.orchestration.url_job_processor import UrlJobProcessorResult

REEL = "https://www.instagram.com/reel/{}/"


class FakeClient:
    def fetch_media_files(self, url):
        return [MediaFile(url="http://cdn/x", name="1", extension=".mp4")]

    def download(self, media, destination):
        Path(destination).write_bytes(b"x")


class FakeProcessor:
    """Completes HTTP downloads; the bot path must never be used."""

    def __init__(self, jobs: UrlJobRepository) -> None:
        self.jobs = jobs
        self.order: list[str] = []

    async def process(self, url_job_id):  # pragma: no cover - would be a bot call
        raise AssertionError("the bot must not be used in an HTTP-only run")

    async def process_http(self, url_job_id, paths):
        job = self.jobs.update_status(url_job_id, UrlJobStatus.COMPLETED)
        self.order.append(job.url)
        return UrlJobProcessorResult(job=job)


def _run(tmp_path, accounts: list[AccountDraft], prepare=None, **fallback_kwargs):
    db = tmp_path / "gui.db"
    init_database(db)
    connection = connect(db)
    saved = save_batch_draft(
        BatchDraft(batch_name="http_only", default_start_now_date="2026-08-08", accounts=accounts),
        connection,
    )
    batch_id = saved.batch.id
    if prepare is not None:
        prepare(connection, batch_id)
    accounts_repo, jobs = AccountRepository(connection), UrlJobRepository(connection)
    processor = FakeProcessor(jobs)
    config = HttpFallbackConfig(
        enabled=True, sessionid="abc", interval_seconds=0, jitter_percent=0,
        night_enabled=False, **fallback_kwargs,
    )
    coordinator = HttpFallbackCoordinator(
        config=config, client=FakeClient(), url_job_repository=jobs,
        account_repository=accounts_repo, processor=processor,
        download_folder=tmp_path, connection=connection, http_only=True,
    )
    account_orchestrator = AccountOrchestrator(
        account_repository=accounts_repo, url_job_repository=jobs,
        download_repository=DownloadRepository(connection), run_repository=RunRepository(connection),
        url_job_processor=processor, fallback=coordinator,
        config=AccountOrchestratorConfig(default_working_folder=tmp_path / "work"),
    )
    batch = BatchOrchestrator(
        batch_repository=BatchRepository(connection), account_repository=accounts_repo,
        url_job_repository=jobs, download_repository=DownloadRepository(connection),
        run_repository=RunRepository(connection), account_orchestrator=account_orchestrator,
        fallback=coordinator, config=BatchOrchestratorConfig(stories_first=True),
    )
    asyncio.run(batch.process_batch(batch_id))
    return connection, batch_id, processor, coordinator, accounts_repo, jobs


def test_http_only_batch_uses_the_normal_order_and_closes_accounts(tmp_path) -> None:
    drafts = [
        AccountDraft(username="big", urls=[REEL.format(f"B{i}") for i in range(3)]),
        AccountDraft(username="small", urls=[REEL.format("S0")]),
        AccountDraft(
            username="mixed",
            urls=[REEL.format("M0"), "https://www.instagram.com/stories/mixed/123/"],
        ),
        AccountDraft(username="done", urls=[REEL.format("D0")]),
    ]

    def stale_done(connection, batch_id) -> None:
        # «done» has all its URLs completed but its account status is stale (PENDING).
        done = [a for a in AccountRepository(connection).list_by_batch(batch_id) if a.username == "done"][0]
        for job in UrlJobRepository(connection).list_by_account(done.id):
            UrlJobRepository(connection).update_status(job.id, UrlJobStatus.COMPLETED)

    connection, batch_id, processor, _c, accounts, jobs = _run(tmp_path, drafts, prepare=stale_done)
    by_name = {a.username: a for a in accounts.list_by_batch(batch_id)}
    # Same order as the normal run: fewest open URLs first (small, mixed: 1 each, batch order), then big.
    assert [u.rstrip("/").rsplit("/", 1)[-1] for u in processor.order] == [
        "S0", "M0", "B0", "B1", "B2",
    ]
    assert by_name["done"].status is AccountStatus.COMPLETED  # stale status closed
    assert by_name["small"].status is AccountStatus.COMPLETED
    assert by_name["big"].status is AccountStatus.COMPLETED
    # The story is left for the bot: the account is not completed.
    assert by_name["mixed"].status is not AccountStatus.COMPLETED
    story = [j for j in jobs.list_by_account(by_name["mixed"].id) if "stories" in j.url][0]
    assert story.status is UrlJobStatus.PENDING


def test_http_only_without_session_stops_the_run_and_touches_nothing(tmp_path) -> None:
    db_drafts = [AccountDraft(username="a", urls=[REEL.format("A0")])]
    db = tmp_path / "gui.db"
    init_database(db)
    connection = connect(db)
    saved = save_batch_draft(
        BatchDraft(batch_name="nosession", default_start_now_date="2026-08-08", accounts=db_drafts),
        connection,
    )
    jobs = UrlJobRepository(connection)
    accounts_repo = AccountRepository(connection)
    processor = FakeProcessor(jobs)
    config = HttpFallbackConfig(enabled=True, sessionid="")
    coordinator = HttpFallbackCoordinator(
        config=config, client=FakeClient(), url_job_repository=jobs,
        account_repository=accounts_repo, processor=processor,
        download_folder=tmp_path, connection=connection, http_only=True,
    )
    job = jobs.list_by_account(saved.accounts[0].id)[0]
    result = asyncio.run(coordinator.download_private(job, saved.accounts[0]))
    assert result is not None and result.job.status is UrlJobStatus.PENDING
    assert coordinator.aborted and coordinator.bot_blocked
    assert processor.order == []


def test_http_only_limit_stops_after_n_downloads(tmp_path) -> None:
    drafts = [AccountDraft(username="a", urls=[REEL.format(f"L{i}") for i in range(4)])]
    connection, batch_id, processor, coordinator, accounts, jobs = _run(
        tmp_path, drafts, max_per_run=2
    )
    assert len(processor.order) == 2
    assert coordinator.aborted
    left = [j for a in accounts.list_by_batch(batch_id) for j in jobs.list_by_account(a.id)
            if j.status is UrlJobStatus.PENDING]
    assert len(left) == 2
