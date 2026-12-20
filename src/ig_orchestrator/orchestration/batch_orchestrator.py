from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from collections.abc import Awaitable, Callable
from typing import Protocol
from pathlib import Path

from ig_orchestrator.db import (
    AccountRepository,
    AccountHistoryRepository,
    BatchRepository,
    DownloadRepository,
    RunRecord,
    RunRepository,
    UrlJobRepository,
)
from ig_orchestrator.models import (
    Account,
    AccountStatus,
    InputBatch,
    InputBatchStatus,
    RunStatus,
    RunSummary,
    UrlJob,
    UrlJobStatus,
)
from ig_orchestrator.logging_config import configure_app_logging, get_logger
from ig_orchestrator.filesystem import cleanup_batch_artifacts
from ig_orchestrator.orchestration.account_orchestrator import (
    AccountOrchestratorResult,
)
from ig_orchestrator.orchestration.processing_policy import (
    AccountJobScope,
    PROCESSABLE_ACCOUNT_STATUSES,
    RETRYABLE_URL_STATUSES,
    account_status_from_jobs,
    is_open_job,
    load_account_order_info,
    non_story_sweep_accounts,
    read_stories_first_enabled,
    stories_sweep_accounts,
)


logger = get_logger()


class BatchAccountOrchestrator(Protocol):
    async def process_account(
        self,
        account_id: int,
        *,
        scope: AccountJobScope = AccountJobScope.ALL,
        only_job_id: int | None = None,
    ) -> AccountOrchestratorResult:
        """Process one account by id, optionally limited to a job scope or one retry."""


@dataclass(frozen=True, slots=True)
class BatchOrchestratorResult:
    batch: InputBatch
    run: RunRecord
    summary: RunSummary
    account_results: tuple[AccountOrchestratorResult, ...] = ()
    error: str | None = None


@dataclass(frozen=True, slots=True)
class BatchOrchestratorConfig:
    dry_run: bool = False
    progress_callback: Callable[[int, int, Account], None] | None = None
    telegram_download_folder: Path | None = None
    default_working_folder: Path | None = None
    telegram_client: object | None = None
    stories_first: bool | None = None
    # Global retry queue: after every account finished its main pass, retry the
    # failed URLs of the whole batch ordered by next_retry_at.
    global_retry_queue: bool = False
    wait_between_retries: bool = False
    retry_delay_handler: Callable[[float], Awaitable[None]] | None = None
    # feat-run-40: when set, only these account ids are processed (right-click
    # "Ejecutar" on accounts). The rest of the batch is left untouched.
    only_account_ids: frozenset[int] | None = None


class BatchOrchestrator:
    """Coordinate all pending accounts for one imported batch."""

    def __init__(
        self,
        *,
        batch_repository: BatchRepository,
        account_repository: AccountRepository,
        url_job_repository: UrlJobRepository,
        download_repository: DownloadRepository,
        run_repository: RunRepository,
        account_orchestrator: BatchAccountOrchestrator,
        account_history_repository: AccountHistoryRepository | None = None,
        config: BatchOrchestratorConfig | None = None,
        fallback: object | None = None,
    ) -> None:
        # ``fallback`` is the http_fallback coordinator (duck-typed: no import cycle).
        self._fallback = fallback
        self._batch_repository = batch_repository
        self._account_repository = account_repository
        self._account_history_repository = (
            account_history_repository
            or AccountHistoryRepository(account_repository.connection)
        )
        self._url_job_repository = url_job_repository
        self._download_repository = download_repository
        self._run_repository = run_repository
        self._account_orchestrator = account_orchestrator
        self._config = config or BatchOrchestratorConfig()

    async def process_batch(self, batch_id: int) -> BatchOrchestratorResult:
        if batch_id <= 0:
            raise ValueError("batch_id must be positive")

        batch = self._batch_repository.get_by_id(batch_id)
        if batch is None:
            raise ValueError(f"Input batch not found: {batch_id}")

        accounts = self._account_repository.list_by_batch(batch_id)
        run = self._run_repository.create(
            RunSummary(
                status=RunStatus.PROCESSING,
                total_urls=_count_batch_urls(
                    self._url_job_repository,
                    [account.id for account in accounts if account.id is not None],
                ),
                summary=f"Processing batch {batch.batch_name}",
            ),
            batch_id=batch_id,
        )
        for account in accounts:
            if account.id is not None:
                self._url_job_repository.assign_unassigned_to_run_by_account(
                    account_id=account.id,
                    run_id=run.id,
                )
        account_results: list[AccountOrchestratorResult] = []

        try:
            configure_app_logging()
            logger.info(
                "Batch processing started: batch_id={} batch_name={} accounts={} total_urls={}",
                batch_id,
                batch.batch_name,
                len(accounts),
                run.total_urls,
            )
            if self._config.dry_run:
                return await self._process_batch_dry_run(
                    batch=batch,
                    batch_id=batch_id,
                    accounts=accounts,
                    run=run,
                )

            batch = self._batch_repository.update_status(
                batch_id,
                InputBatchStatus.PROCESSING,
            )
            processable_accounts = [
                account
                for account in accounts
                if account.id is not None
                and account.status in PROCESSABLE_ACCOUNT_STATUSES
                and self._in_scope(account)
            ]
            account_results.extend(
                await self._process_accounts(
                    batch_id=batch_id,
                    accounts=processable_accounts,
                )
            )
            if (
                self._fallback is not None
                and not self._http_only()
                and not self._stopped_by_failures()
            ):
                account_results.extend(await self._process_http_phase(batch_id))
            if (
                self._config.global_retry_queue
                and not self._fallback_aborted()
                and not self._stopped_by_failures()
            ):
                account_results.extend(
                    await self._process_retry_round(batch_id=batch_id)
                )

            summary = self._build_batch_summary(batch_id)
            batch = self._batch_repository.update_status(
                batch_id,
                self._final_batch_status(batch_id, summary),
            )
            run = self._run_repository.update_summary(
                run.id,
                summary,
                finished_at=datetime.now(timezone.utc),
            )
            logger.info(
                "Batch processing finished: batch_id={} status={} completed_urls={} failed_urls={} downloaded_files={}",
                batch_id,
                summary.status.value,
                summary.completed_urls,
                summary.failed_urls,
                summary.downloaded_files,
            )
            self._cleanup_batch(accounts)
            result = BatchOrchestratorResult(
                batch=batch,
                run=run,
                summary=summary,
                account_results=tuple(account_results),
            )
            await self._notify_complete(result)
            return result
        except Exception as exc:
            logger.exception(
                "Infrastructure failure while processing batch {}: {}",
                batch.batch_name,
                exc,
            )
            failed_summary = RunSummary(
                status=RunStatus.FAILED,
                total_urls=run.total_urls,
                summary=f"Infrastructure failure while processing batch {batch.batch_name}: {exc}",
            )
            batch = self._batch_repository.update_status(
                batch_id,
                InputBatchStatus.FAILED,
            )
            run = self._run_repository.update_summary(
                run.id,
                failed_summary,
                finished_at=datetime.now(timezone.utc),
            )
            self._cleanup_batch(accounts)
            return BatchOrchestratorResult(
                batch=batch,
                run=run,
                summary=failed_summary,
                account_results=tuple(account_results),
                error=str(exc),
            )

    async def _notify_complete(self, result: BatchOrchestratorResult) -> None:
        if self._config.dry_run or self._config.telegram_client is None:
            return
        try:
            from ig_orchestrator.telegram.notify_service import notify_batch_complete
            from ig_orchestrator.telegram.telegram_client import TelethonTelegramClient

            client = self._config.telegram_client
            if not isinstance(client, TelethonTelegramClient):
                return
            await notify_batch_complete(
                self._batch_repository.connection,
                client,
                result,
            )
        except Exception:
            logger.warning("Batch completion notify failed", exc_info=True)

    def _cleanup_batch(self, accounts: list[Account]) -> None:
        account_folders = [
            folder
            for account in accounts
            if (folder := _account_folder(account, self._config.default_working_folder))
            is not None
        ]
        result = cleanup_batch_artifacts(
            telegram_download_folder=self._config.telegram_download_folder,
            account_folders=account_folders,
        )
        logger.info(
            "Batch cleanup finished: temporary_files={} reel_duplicates={} errors={}",
            len(result.deleted_temporary_files),
            len(result.deleted_reel_duplicates),
            len(result.errors),
        )
        for error in result.errors:
            logger.warning("Batch cleanup warning: {}", error)

    async def process_batch_by_name(self, batch_name: str) -> BatchOrchestratorResult:
        if not batch_name.strip():
            raise ValueError("batch_name must not be blank")
        batch = self._batch_repository.get_by_name(batch_name)
        if batch is None or batch.id is None:
            raise ValueError(f"Input batch not found: {batch_name}")
        return await self.process_batch(batch.id)

    async def _process_batch_dry_run(
        self,
        *,
        batch: InputBatch,
        batch_id: int,
        accounts: list[Account],
        run: RunRecord,
    ) -> BatchOrchestratorResult:
        account_results: list[AccountOrchestratorResult] = []
        pending_accounts = [
            account
            for account in accounts
            if account.id is not None
            and account.status in PROCESSABLE_ACCOUNT_STATUSES
            and self._in_scope(account)
        ]
        account_results.extend(
            await self._process_accounts(
                batch_id=batch_id,
                accounts=pending_accounts,
            )
        )

        total_urls = _count_batch_urls(
            self._url_job_repository,
            [account.id for account in accounts if account.id is not None],
        )
        summary = RunSummary(
            status=RunStatus.COMPLETED,
            total_urls=total_urls,
            completed_urls=0,
            failed_urls=0,
            downloaded_files=0,
            summary=(
                f"Dry-run batch {batch.batch_name}: would process "
                f"{len(pending_accounts)} pending account(s) and {total_urls} URL(s); "
                "no Telegram messages sent and no files moved."
            ),
        )
        run = self._run_repository.update_summary(
            run.id,
            summary,
            finished_at=datetime.now(timezone.utc),
        )
        logger.info(
            "Dry-run batch processing finished: batch_id={} accounts={} total_urls={}",
            batch_id,
            len(pending_accounts),
            total_urls,
        )
        return BatchOrchestratorResult(
            batch=batch,
            run=run,
            summary=summary,
            account_results=tuple(account_results),
        )

    def _in_scope(self, account: Account) -> bool:
        only = self._config.only_account_ids
        return only is None or account.id in only

    def _http_only(self) -> bool:
        """feat-run-45: the whole run goes over HTTP (no bot, no stories pass)."""

        return bool(
            self._fallback is not None
            and getattr(self._fallback, "http_only", False) is True
        )

    def _fallback_aborted(self) -> bool:
        return bool(self._fallback is not None and self._fallback.aborted)

    def _stopped_by_failures(self) -> bool:
        """feat-gui-37: the account orchestrator hit its consecutive-failures limit."""

        return bool(getattr(self._account_orchestrator, "stopped_by_failures", False) is True)

    async def _process_http_phase(self, batch_id: int) -> list[AccountOrchestratorResult]:
        """Finish the accounts parked by the HTTP fallback (HTTP-only final mode).

        When the bot answers again, the leftovers go through the normal flow.
        """

        results: list[AccountOrchestratorResult] = []
        fallback = self._fallback
        for _ in range(5):
            if fallback is None or fallback.aborted:
                break
            await fallback.run_final_mode(batch_id)
            if fallback.aborted:
                break
            leftovers = self._http_leftover_accounts(batch_id)
            if not leftovers:
                break
            for account in leftovers:
                if fallback.aborted:
                    break
                results.append(
                    await self._account_orchestrator.process_account(
                        account.id,
                        scope=AccountJobScope.NON_STORIES,
                    )
                )
        return results

    def _http_leftover_accounts(self, batch_id: int) -> list[Account]:
        """Accounts with posts/reels still PENDING (never sent) after the sweeps."""

        leftovers: list[Account] = []
        for account in self._account_repository.list_by_batch(batch_id):
            if account.id is None or account.status not in PROCESSABLE_ACCOUNT_STATUSES:
                continue
            if not self._in_scope(account):
                continue
            if self._fallback.is_parked(account.id):
                continue
            jobs = self._url_job_repository.list_by_account(account.id)
            if any(
                job.status is UrlJobStatus.PENDING
                and job.publication_type.value in ("POST", "REEL")
                for job in jobs
            ):
                leftovers.append(account)
        return leftovers

    async def _process_retry_round(
        self,
        *,
        batch_id: int,
    ) -> list[AccountOrchestratorResult]:
        """Retry the failed URLs of the whole batch, earliest ``next_retry_at`` first.

        Sleeps only what is missing until the earliest retry is due (nothing if it
        already is). Every attempt either completes the URL, fails it for good
        or reschedules it, so the loop always ends.
        """

        results: list[AccountOrchestratorResult] = []
        skipped: set[int] = set()
        rounds = 0
        while True:
            if self._stopped_by_failures():
                logger.warning("Retry round stopped: too many consecutive failures")
                break
            if self._fallback_aborted() or (
                self._fallback is not None and self._fallback.bot_blocked
            ):
                logger.warning("Retry round stopped: the bot is down or the run was stopped")
                break
            candidates = self._retry_candidates(batch_id, skipped)
            if not candidates:
                break
            next_retry_at, job, account = candidates[0]
            now = datetime.now(timezone.utc)
            wait_seconds = (_aware(next_retry_at) - now).total_seconds()
            if (
                wait_seconds > 0
                and self._config.wait_between_retries
                and not self._stall_pending()
            ):
                logger.info(
                    "Retry round waiting for the earliest retry: job_id={} wait_seconds={:.0f} pending={}",
                    job.id,
                    wait_seconds,
                    len(candidates),
                )
                await self._wait_retry_delay(wait_seconds)
            rounds += 1
            logger.info(
                "Retry round: job_id={} account={} retries={} pending={}",
                job.id,
                account.username,
                job.retries,
                len(candidates),
            )
            if self._config.progress_callback is not None:
                self._config.progress_callback(rounds, rounds + len(candidates) - 1, account)
            result = await self._account_orchestrator.process_account(
                account.id,
                scope=AccountJobScope.ALL,
                only_job_id=job.id,
            )
            results.append(result)
            if result.error is not None:
                skipped.add(job.id)  # infrastructure failure: do not loop on it
        return results

    def _retry_candidates(
        self,
        batch_id: int,
        skipped: set[int],
    ) -> list[tuple[datetime | None, UrlJob, Account]]:
        candidates: list[tuple[datetime | None, UrlJob, Account]] = []
        for account in self._account_repository.list_by_batch(batch_id):
            if account.id is None or account.status not in PROCESSABLE_ACCOUNT_STATUSES:
                continue
            if not self._in_scope(account):
                continue
            for job in self._url_job_repository.list_by_account(account.id):
                if (
                    job.id is None
                    or job.id in skipped
                    or job.status not in RETRYABLE_URL_STATUSES
                    or job.non_retryable
                ):
                    continue
                candidates.append((job.next_retry_at, job, account))
        candidates.sort(key=lambda item: (_aware(item[0]), item[1].id or 0))
        return candidates

    def _stall_pending(self) -> bool:
        """The bot is being probed: send the next URL after the probe delay only."""

        check = getattr(self._account_orchestrator, "stall_pending", None)
        return bool(check()) if callable(check) else False

    async def _wait_retry_delay(self, seconds: float) -> None:
        if self._config.retry_delay_handler is not None:
            await self._config.retry_delay_handler(seconds)
            return
        import asyncio

        await asyncio.sleep(seconds)

    def _stories_first_enabled(self) -> bool:
        if self._config.stories_first is not None:
            return self._config.stories_first
        return read_stories_first_enabled(self._batch_repository.connection)

    def _jobs_by_account(self, accounts: list[Account]) -> dict[int, list]:
        return {
            account.id: self._url_job_repository.list_by_account(account.id)
            for account in accounts
            if account.id is not None
        }

    async def _process_accounts(
        self,
        *,
        batch_id: int,
        accounts: list[Account],
    ) -> list[AccountOrchestratorResult]:
        if self._stories_first_enabled():
            return await self._process_accounts_stories_first(
                batch_id=batch_id,
                accounts=accounts,
            )
        return await self._process_account_passes(
            batch_id=batch_id,
            planned=[
                (account, AccountJobScope.ALL) for account in accounts
            ],
        )

    async def _process_accounts_stories_first(
        self,
        *,
        batch_id: int,
        accounts: list[Account],
    ) -> list[AccountOrchestratorResult]:
        jobs_by_account = self._jobs_by_account(accounts)
        order_info = load_account_order_info(
            self._batch_repository.connection,
            [account.id for account in accounts if account.id is not None],
        )
        stories_pass = (
            []
            if self._http_only()
            else stories_sweep_accounts(accounts, jobs_by_account, order_info)
        )
        non_story_pass = non_story_sweep_accounts(
            accounts, jobs_by_account, order_info
        )
        planned: list[tuple[Account, AccountJobScope]] = [
            *[(account, AccountJobScope.STORIES) for account in stories_pass],
            *[(account, AccountJobScope.NON_STORIES) for account in non_story_pass],
        ]
        visited_ids = {
            account.id
            for account, _scope in planned
            if account.id is not None
        }
        leftovers = [
            account
            for account in accounts
            if account.id is not None and account.id not in visited_ids
        ]
        logger.info(
            "Stories-first batch plan: batch_id={} story_accounts={} "
            "non_story_accounts={} leftover_accounts={}",
            batch_id,
            len(stories_pass),
            len(non_story_pass),
            len(leftovers),
        )
        results = await self._process_account_passes(
            batch_id=batch_id,
            planned=planned,
        )
        self._finalize_idle_accounts(leftovers)
        return results

    async def _process_account_passes(
        self,
        *,
        batch_id: int,
        planned: list[tuple[Account, AccountJobScope]],
    ) -> list[AccountOrchestratorResult]:
        results: list[AccountOrchestratorResult] = []
        total = len(planned)
        for account_index, (account, scope) in enumerate(planned, start=1):
            if self._fallback_aborted():
                logger.warning("Batch stopped by the bot-down guard")
                break
            if self._stopped_by_failures():
                break
            current_account = self._account_repository.get_by_id(account.id)
            if (
                current_account is None
                or current_account.status not in PROCESSABLE_ACCOUNT_STATUSES
                or (
                    current_account.batch_id is not None
                    and current_account.batch_id != batch_id
                )
            ):
                # Also covers accounts paused (moved to another batch) from the GUI.
                logger.info(
                    "Skipping batch account after external status change: "
                    "batch_id={} account_id={} previous_status={} current_status={} scope={}",
                    batch_id,
                    account.id,
                    account.status.value,
                    current_account.status.value if current_account else "MISSING",
                    scope.value,
                )
                continue
            if self._config.progress_callback is not None:
                self._config.progress_callback(
                    account_index,
                    total,
                    current_account,
                )
            logger.info(
                "Processing batch account: batch_id={} account_id={} username={} scope={}",
                batch_id,
                account.id,
                current_account.username,
                scope.value,
            )
            if not self._config.dry_run:
                self._account_history_repository.reactivate_if_inactive(
                    current_account.username
                )
            results.append(
                await self._account_orchestrator.process_account(
                    current_account.id,
                    scope=scope,
                )
            )
        return results

    def _finalize_idle_accounts(self, accounts: list[Account]) -> None:
        for account in accounts:
            if account.id is None:
                continue
            current = self._account_repository.get_by_id(account.id)
            if current is None or current.status not in PROCESSABLE_ACCOUNT_STATUSES:
                continue
            if current.batch_id is not None and current.batch_id != account.batch_id:
                continue
            jobs = self._url_job_repository.list_by_account(account.id)
            if any(is_open_job(job) for job in jobs):
                continue
            status = account_status_from_jobs(jobs)
            if current.status is not status:
                logger.info(
                    "Finalizing idle account after stories-first sweeps: "
                    "account_id={} username={} status={}",
                    account.id,
                    current.username,
                    status.value,
                )
                self._account_repository.update_status(account.id, status)

    def _final_batch_status(self, batch_id: int, summary: RunSummary) -> InputBatchStatus:
        """Quarantined accounts are resolved: they never keep the batch from being renamed."""

        accounts = self._account_repository.list_by_batch(batch_id)
        if not any(account.status is AccountStatus.QUARANTINED for account in accounts):
            return _batch_status_from_summary(summary)
        jobs = [
            job
            for account in accounts
            if account.id is not None and account.status is not AccountStatus.QUARANTINED
            for job in self._url_job_repository.list_by_account(account.id)
        ]
        completed = sum(1 for job in jobs if job.status is UrlJobStatus.COMPLETED)
        if completed == len(jobs):
            return InputBatchStatus.AWAITING_RENAME
        return InputBatchStatus.PARTIAL if completed else InputBatchStatus.FAILED

    def _build_batch_summary(self, batch_id: int) -> RunSummary:
        accounts = self._account_repository.list_by_batch(batch_id)
        account_ids = [account.id for account in accounts if account.id is not None]
        jobs = [
            job
            for account_id in account_ids
            for job in self._url_job_repository.list_by_account(account_id)
        ]
        completed = sum(1 for job in jobs if job.status is UrlJobStatus.COMPLETED)
        failed = sum(1 for job in jobs if job.status is UrlJobStatus.FAILED_FINAL)
        downloaded_files = sum(
            len(self._download_repository.list_by_url_job(job.id))
            for job in jobs
            if job.id is not None
        )
        return RunSummary(
            status=_run_status_from_counts(
                total=len(jobs),
                completed=completed,
                failed=failed,
            ),
            total_urls=len(jobs),
            completed_urls=completed,
            failed_urls=failed,
            downloaded_files=downloaded_files,
            summary=(
                f"Completed {completed}/{len(jobs)} URLs; "
                f"failed final {failed}; files {downloaded_files}."
            ),
        )


def _count_batch_urls(
    url_job_repository: UrlJobRepository,
    account_ids: list[int],
) -> int:
    return sum(
        len(url_job_repository.list_by_account(account_id)) for account_id in account_ids
    )


def _account_folder(account: Account, default_working_folder: Path | None) -> Path | None:
    if account.working_folder is not None:
        if account.working_folder.name.lower() == account.username.lower():
            return account.working_folder
        return account.working_folder / account.username
    if default_working_folder is not None:
        return default_working_folder / account.username
    return None


def _batch_status_from_summary(summary: RunSummary) -> InputBatchStatus:
    if summary.status is RunStatus.COMPLETED:
        # Keep the batch visible for rename / explicit finalize.
        return InputBatchStatus.AWAITING_RENAME
    if summary.status is RunStatus.PARTIAL:
        return InputBatchStatus.PARTIAL
    return InputBatchStatus.FAILED


def _run_status_from_counts(*, total: int, completed: int, failed: int) -> RunStatus:
    if total == 0 or completed == total:
        return RunStatus.COMPLETED
    if failed == total:
        return RunStatus.FAILED
    return RunStatus.PARTIAL


def _aware(value: datetime | None) -> datetime:
    if value is None:
        return datetime.min.replace(tzinfo=timezone.utc)
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


__all__ = [
    "BatchOrchestratorConfig",
    "BatchOrchestrator",
    "BatchOrchestratorResult",
]
