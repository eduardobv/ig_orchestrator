"""Manual HTTP downloads started from the GUI, and the «Probar sesión» check.

Both run in a worker thread with their own SQLite connection: the Tk thread
never touches the network or the disk.
"""

from __future__ import annotations

import asyncio
import dataclasses
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ig_orchestrator.db import AccountRepository, DownloadRepository, UrlJobRepository
from ig_orchestrator.db.connection import connect
from ig_orchestrator.http_fallback.client import (
    HttpFallbackError,
    InstagramHttpClient,
)
from ig_orchestrator.http_fallback.config import HttpFallbackConfig
from ig_orchestrator.http_fallback.coordinator import HttpFallbackCoordinator
from ig_orchestrator.http_fallback.store import ensure_http_fallback_schema
from ig_orchestrator.media_viewer.arrivals import arrival_filter_for
from ig_orchestrator.logging_config import get_logger
from ig_orchestrator.models import AccountStatus, PublicationType, UrlJobStatus
from ig_orchestrator.orchestration.run_settings import load_run_settings
from ig_orchestrator.orchestration.url_job_processor import (
    UrlJobProcessor,
    UrlJobProcessorConfig,
)
from ig_orchestrator.settings import Settings

logger = get_logger()

DEFAULT_TEST_URL = "https://www.instagram.com/p/DeO6TtQMqY9/"
# A job in flight in a running batch must not be touched from here.
_BUSY_STATUSES = frozenset({UrlJobStatus.SENT_TO_BOT, UrlJobStatus.WAITING_DOWNLOAD})


@dataclass(slots=True)
class ManualProgress:
    done: int = 0
    total: int = 0
    ok: int = 0
    failed: int = 0
    skipped: int = 0
    text: str = ""
    finished: bool = False
    error: str | None = None


def estimate_http_duration(count: int, interval_seconds: float) -> float:
    """Seconds a manual HTTP run waits: ``count`` URLs x pause between URLs.

    Only the pause is counted (the time of each request itself is not known).
    """
    return max(0, int(count)) * max(0.0, float(interval_seconds))


def format_http_duration(seconds: float) -> str:
    """``5 min``, ``1 h 57 min 30 s``, ``45 s`` (rounded to whole seconds)."""
    total = int(round(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    parts = []
    if hours:
        parts.append(f"{hours} h")
    if minutes:
        parts.append(f"{minutes} min")
    if secs or not parts:
        parts.append(f"{secs} s")
    return " ".join(parts)


def list_http_candidate_ids(connection, account_id: int) -> list[int]:
    """Ids of the account's posts/reels that are not COMPLETED, in import order."""

    rows = connection.execute(
        "SELECT id, publication_type FROM url_jobs "
        "WHERE account_id = ? AND status != 'COMPLETED' ORDER BY id",
        (account_id,),
    ).fetchall()
    usable = {PublicationType.POST.value, PublicationType.REEL.value}
    return [int(r["id"]) for r in rows if str(r["publication_type"]) in usable]


@dataclass(frozen=True, slots=True)
class HttpBatchSummary:
    """Numbers shown before running a batch over HTTP (feat-run-45)."""

    accounts_total: int
    urls_total: int
    urls_completed: int
    candidate_urls: int  # posts/reels not completed: what HTTP will download
    candidate_accounts: int
    story_urls: int  # stories/highlights not completed: left for the bot


def http_batch_summary(connection, batch_id: int, account_ids=None) -> HttpBatchSummary:
    rows = connection.execute(
        "SELECT a.id AS account_id, a.status AS account_status, j.status, j.publication_type "
        "FROM accounts a LEFT JOIN url_jobs j ON j.account_id = a.id WHERE a.batch_id = ?",
        (batch_id,),
    ).fetchall()
    usable = {PublicationType.POST.value, PublicationType.REEL.value}
    accounts: set[int] = set()
    done = total = story = candidates = 0
    candidate_accounts: set[int] = set()
    for row in rows:
        account_id = int(row["account_id"])
        if account_ids is not None and account_id not in account_ids:
            continue
        accounts.add(account_id)
        if row["status"] is None:
            continue
        total += 1
        if str(row["status"]) == "COMPLETED":
            done += 1
            continue
        if str(row["account_status"]) == "QUARANTINED":
            continue
        if str(row["publication_type"]) in usable:
            candidates += 1
            candidate_accounts.add(account_id)
        else:
            story += 1
    return HttpBatchSummary(
        accounts_total=len(accounts),
        urls_total=total,
        urls_completed=done,
        candidate_urls=candidates,
        candidate_accounts=len(candidate_accounts),
        story_urls=story,
    )


def accounts_downloaded_since(connection, batch_id: int, since: str) -> list[int]:
    """Ids of the batch accounts with an HTTP download recorded at or after ``since`` (UTC text)."""

    try:
        rows = connection.execute(
            "SELECT DISTINCT j.account_id FROM http_downloads h "
            "JOIN url_jobs j ON j.id = h.url_job_id JOIN accounts a ON a.id = j.account_id "
            "WHERE a.batch_id = ? AND h.downloaded_at >= ? ORDER BY j.account_id",
            (batch_id, since),
        ).fetchall()
    except Exception:  # noqa: BLE001 - http_downloads is created lazily
        return []
    return [int(r[0]) for r in rows]


def close_finished_accounts(connection, account_ids) -> list[int]:
    """Mark COMPLETED the accounts whose URLs are all COMPLETED; returns their ids.

    A batch run closes its accounts by itself; a manual HTTP download does not,
    so without this the batch would never reach «Por renombrar».
    """

    closed: list[int] = []
    accounts = AccountRepository(connection)
    for account_id in sorted(set(account_ids)):
        account = accounts.get_by_id(account_id)
        if account is None or account.status in (
            AccountStatus.COMPLETED,
            AccountStatus.QUARANTINED,
        ):
            continue
        row = connection.execute(
            "SELECT COUNT(*) AS total, "
            "SUM(CASE WHEN status = 'COMPLETED' THEN 1 ELSE 0 END) AS done "
            "FROM url_jobs WHERE account_id = ?",
            (account_id,),
        ).fetchone()
        if row["total"] and int(row["done"] or 0) == int(row["total"]):
            accounts.update_status(account_id, AccountStatus.COMPLETED)
            closed.append(account_id)
    return closed


def check_session(config: HttpFallbackConfig) -> int:
    """Ask Instagram for a known post with the session; returns the file count.

    Raises ``HttpFallbackError`` whose message already says what to do.
    """

    url = config.probe_urls[0] if config.probe_urls else DEFAULT_TEST_URL
    return len(InstagramHttpClient(config).fetch_media_files(url))


class NoConversation:
    async def process_url_job(self, job):  # pragma: no cover - never used
        raise RuntimeError("manual HTTP downloads never talk to the bot")


def run_manual_http_download(
    *,
    settings: Settings,
    job_ids: list[int],
    allow_completed: bool,
    cancel: threading.Event,
    report: Callable[[ManualProgress], None],
    now: Callable[[], datetime] = datetime.now,
    interval_seconds: float | None = None,
    allow_busy: bool = False,
    close_accounts: bool = False,
) -> ManualProgress:
    """Download ``job_ids`` over HTTP one by one, with the configured pauses.

    ``interval_seconds`` overrides the pause for this call only (nothing is
    saved): no jitter and no night window, the user asked for that exact gap.
    ``allow_busy`` also takes jobs left in SENT_TO_BOT/WAITING_DOWNLOAD; only
    valid when no batch run is active. ``close_accounts`` marks COMPLETED the
    accounts left with every URL downloaded (whole-batch HTTP run).
    """

    progress = ManualProgress(total=len(job_ids))
    connection = connect(Path(settings.sqlite_gui_db_path))
    try:
        run_settings = load_run_settings(connection, settings)
        config = dataclasses.replace(
            HttpFallbackConfig.from_run_settings(run_settings),
            enabled=True,
            max_per_run=1_000_000,
            max_429=1,  # manual: stop at the first 429 instead of pausing for minutes
        )
        if interval_seconds is not None:
            config = dataclasses.replace(
                config,
                interval_seconds=max(0.0, float(interval_seconds)),
                jitter_percent=0,
                night_enabled=False,
            )
        ensure_http_fallback_schema(connection)
        jobs = UrlJobRepository(connection)
        accounts = AccountRepository(connection)
        processor = UrlJobProcessor(
            url_job_repository=jobs,
            account_repository=accounts,
            download_repository=DownloadRepository(connection),
            conversation_service=NoConversation(),
            config=UrlJobProcessorConfig(
                default_working_folder=settings.working_folder,
                arrival_filter=arrival_filter_for(connection),
            ),
        )

        def status(text: str) -> None:
            progress.text = text
            report(progress)

        async def cancellable_sleep(seconds: float) -> None:
            remaining = seconds
            while remaining > 0 and not cancel.is_set():
                step = min(0.5, remaining)
                await asyncio.sleep(step)
                remaining -= step

        coordinator = HttpFallbackCoordinator(
            config=config,
            client=InstagramHttpClient(config),
            url_job_repository=jobs,
            account_repository=accounts,
            processor=processor,
            download_folder=settings.telegram_download_target_folder,
            connection=connection,
            status_callback=status,
            now=now,
            sleeper=cancellable_sleep,
        )

        async def main() -> None:
            for job_id in job_ids:
                if cancel.is_set():
                    break
                job = jobs.get_by_id(job_id)
                if (
                    job is None
                    or job.publication_type not in (PublicationType.POST, PublicationType.REEL)
                    or (job.status in _BUSY_STATUSES and not allow_busy)
                    or (job.status is UrlJobStatus.COMPLETED and not allow_completed)
                ):
                    progress.skipped += 1
                    progress.done += 1
                    report(progress)
                    continue
                account = accounts.get_by_id(job.account_id)
                code = await coordinator.download_job(job, account)
                if close_accounts:
                    close_finished_accounts(connection, [job.account_id])
                progress.done += 1
                if code == "OK":
                    progress.ok += 1
                else:
                    progress.failed += 1
                if code == "DISABLED":
                    progress.error = coordinator.disabled_reason
                    break
                report(progress)

        asyncio.run(main())
    except Exception as exc:  # report instead of dying silently in the thread
        logger.exception("Manual HTTP download failed")
        progress.error = progress.error or str(exc)
    finally:
        connection.close()
        progress.finished = True
        report(progress)
    return progress


__all__ = [
    "estimate_http_duration",
    "format_http_duration",
    "DEFAULT_TEST_URL",
    "HttpFallbackError",
    "ManualProgress",
    "list_http_candidate_ids",
    "HttpBatchSummary",
    "http_batch_summary",
    "NoConversation",
    "close_finished_accounts",
    "accounts_downloaded_since",
    "run_manual_http_download",
    "check_session",
]
