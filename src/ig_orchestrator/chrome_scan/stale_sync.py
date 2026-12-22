"""«Sincronizar con disco» from the Chrome scan dialog: only the stale accounts (feat-gui-49).

No Tk here. The dialog runs :func:`sync_stale_accounts` in a worker thread (own connection),
re-plans with :func:`refresh_plan` and shows the :class:`SyncOutcome` text built by the mixin.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from sqlite3 import Connection

from ig_orchestrator.chrome_scan.job import JobPlan, plan_job
from ig_orchestrator.library.scanner import ACCOUNTS, LibraryScanner, ScanError, ScanReport

# Outcome codes (the mixin turns them into texts and hints)
OK = "ok"  # every stale account re-indexed and fresh
PARTIAL = "partial"  # the scan ran, but some accounts are still stale / had read errors
FAILED = "failed"  # the scan could not run or crashed
CANCELLED = "cancelled"  # the user stopped it

# Failure reasons (hints differ)
REASON_OFFLINE = "offline"
REASON_BUSY = "busy"
REASON_PROCESS = "process"  # a batch run is going on
REASON_OTHER = "other"


def stale_account_ids(plan: JobPlan) -> list[int]:
    """The accounts the stale warning talks about: only those are synchronised."""

    return [c.account_id for c in plan.stale]


def sync_stale_accounts(
    connection: Connection,
    account_ids: list[int],
    *,
    cancel_event: threading.Event | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> ScanReport:
    """Re-list the disk folders of *account_ids* (never the whole library). Raises ``ScanError``."""

    def _progress(_stage: str, done: int, total: int) -> None:
        if progress is not None:
            progress(done, total)

    return LibraryScanner(connection).scan(
        ACCOUNTS, account_ids=list(account_ids), cancel_event=cancel_event, progress=_progress
    )


def refresh_plan(
    connection: Connection,
    plan: JobPlan,
    *,
    folder_ids: list[int],
    account_ids: list[int],
    favorites: bool,
) -> None:
    """Re-read the candidates after a sync and update *plan* in place (keeps job id and options)."""

    fresh = plan_job(
        connection,
        folder_ids=folder_ids,
        account_ids=account_ids,
        favorites=favorites,
        options=plan.options,
    )
    plan.candidates = fresh.candidates
    plan.skipped_no_files = fresh.skipped_no_files
    plan.not_in_main = fresh.not_in_main
    if favorites:
        plan.options = fresh.options


@dataclass(slots=True)
class SyncOutcome:
    status: str
    requested: int = 0  # stale accounts sent to the scan
    checked: int = 0
    still_stale: list[str] = field(default_factory=list)
    errors: int = 0  # folders that could not be read
    missing: int = 0  # account folders not found on disk
    findings: int = 0
    seconds: float = 0.0
    reason: str = ""  # FAILED: REASON_*
    message: str = ""  # FAILED: the error text


def outcome_from_report(report: ScanReport, requested: int, plan_after: JobPlan) -> SyncOutcome:
    """Classify a finished scan, looking at what is still stale in the re-planned job."""

    still = [c.username for c in plan_after.stale]
    outcome = SyncOutcome(
        status=OK,
        requested=requested,
        checked=report.accounts_checked,
        still_stale=still,
        errors=report.errors,
        missing=report.accounts_missing,
        findings=len(report.findings),
        seconds=report.seconds,
    )
    if report.cancelled:
        outcome.status = CANCELLED
    elif still or report.errors or report.accounts_missing:
        outcome.status = PARTIAL
    return outcome


def outcome_from_error(exc: BaseException, requested: int) -> SyncOutcome:
    text = str(exc)
    reason = REASON_OTHER
    if isinstance(exc, ScanError):
        lowered = text.casefold()
        if "no esta disponible" in lowered or "no está disponible" in lowered:
            reason = REASON_OFFLINE
        elif "en curso" in lowered:
            reason = REASON_BUSY
    return SyncOutcome(status=FAILED, requested=requested, reason=reason, message=text or type(exc).__name__)
