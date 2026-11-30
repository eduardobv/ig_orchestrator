"""Quarantine during a run: pre-check of big accounts, error streaks and already quarantined ones.

A doubtful answer (network, rate limit, control account failing too) never quarantines: the
download goes on as usual. After a rate limit no more checks are made in the run.
"""

from __future__ import annotations

import asyncio
import functools
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from sqlite3 import Connection

from ig_orchestrator.logging_config import get_logger
from ig_orchestrator.models import Account, UrlJobStatus
from ig_orchestrator.quarantine.service import (
    TRIGGER_KNOWN,
    TRIGGER_PRECHECK,
    TRIGGER_STREAK,
    QuarantineEntry,
    QuarantineService,
)
from ig_orchestrator.quarantine.verify import DEFAULT_CONTROL, Verdict, Verification, verify_account

logger = get_logger()

DEFAULT_ERRORS = "Media not found or unavailable"

Verifier = Callable[[str], Verification]
Notifier = Callable[[str], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class QuarantinePolicy:
    enabled: bool = True
    precheck_min_urls: int = 30  # check before the first URL when more URLs are open (0 = never)
    error_streak: int = 3
    errors: tuple[str, ...] = (DEFAULT_ERRORS,)
    control: str = DEFAULT_CONTROL
    timeout: float = 15.0

    @staticmethod
    def from_run_settings(run_settings) -> "QuarantinePolicy":
        return QuarantinePolicy(
            enabled=run_settings.quarantine_auto,
            precheck_min_urls=run_settings.quarantine_precheck_min_urls,
            error_streak=run_settings.quarantine_error_streak,
            errors=tuple(e for e in run_settings.quarantine_errors.split(",") if e.strip()),
            control=run_settings.quarantine_control_username,
            timeout=float(run_settings.accountcheck_timeout_seconds),
        )

    def matches(self, error: str | None) -> bool:
        text = (error or "").casefold()
        return bool(text) and any(item.strip().casefold() in text for item in self.errors)


class QuarantineGuard:
    def __init__(
        self,
        connection: Connection,
        policy: QuarantinePolicy,
        *,
        verifier: Verifier | None = None,
        notifier: Notifier | None = None,
        working_folder: Path | None = None,
        echo: Callable[[str], None] = print,
    ) -> None:
        self.conn = connection
        self.policy = policy
        self.service = QuarantineService(connection)
        self._verifier = verifier or functools.partial(
            verify_account, control=policy.control, timeout=policy.timeout
        )
        self._notifier = notifier
        self._working_folder = working_folder
        self._echo = echo
        self._prechecked: set[int] = set()
        self._streaks: dict[int, int] = {}
        self._required: dict[int, int] = {}
        self._checks_blocked = False
        self.quarantined: list[str] = []

    # ------------------------------------------------------------ helpers
    def _account_row(self, account_id: int):
        return self.conn.execute(
            "SELECT id, batch_id, catalog_account_id FROM batch_accounts WHERE id = ?", (account_id,)
        ).fetchone()

    def _open_urls(self, account_id: int) -> int:
        return int(
            self.conn.execute(
                "SELECT COUNT(*) FROM batch_urls bu JOIN batch_url_statuses s ON s.id = bu.status_id"
                " WHERE bu.batch_account_id = ? AND s.code NOT IN ('COMPLETED', 'FAILED_FINAL')",
                (account_id,),
            ).fetchone()[0]
        )

    async def _verify(self, username: str) -> Verification:
        try:
            verification = await asyncio.to_thread(self._verifier, username)
        except Exception as exc:  # noqa: BLE001 - a failed check never stops the download
            logger.warning("Quarantine check failed: username={} error={}", username, exc)
            verification = Verification(username, Verdict.DOUBTFUL, None, f"{type(exc).__name__}: {exc}")
        logger.info(
            "Quarantine check: username={} verdict={} http_status={} detail={}",
            username, verification.verdict.value, verification.http_status, verification.detail,
        )
        if verification.rate_limited and not self._checks_blocked:
            self._checks_blocked = True
            self._echo("[Cuarentena] Instagram limita las consultas: no se comprueban mas cuentas en esta ejecucion")
        return verification

    async def _entered(self, entry: QuarantineEntry, reason: str) -> None:
        self.quarantined.append(entry.username)
        message = f"@{entry.username} en cuarentena: {reason}. No se envian mas URLs suyas."
        logger.warning("Account quarantined: username={} entry_id={} reason={}", entry.username, entry.id, reason)
        self._echo(f"[Cuarentena] {message}")
        if self._notifier is not None:
            try:
                await self._notifier(f"Cuarentena: {message}")
            except Exception as exc:  # noqa: BLE001 - notification is best effort
                logger.warning("Quarantine notification failed: {}", exc)

    def _quarantine(self, account_id: int, trigger: str, detail: str, verification) -> QuarantineEntry:
        return self.service.quarantine_batch_account(
            account_id, trigger=trigger, detail=detail, verification=verification,
            working_folder=self._working_folder,
        )

    # --------------------------------------------------------------- hooks
    async def before_account(self, account: Account) -> bool:
        """True when the account must not be processed (it is, or just became, quarantined)."""

        row = self._account_row(account.id)
        if row is None:
            return False
        entry = self.service.active_for_account(int(row["catalog_account_id"]))
        if entry is not None and entry.continuation_batch_id != int(row["batch_id"]):
            entry = self._quarantine(account.id, TRIGGER_KNOWN, "ya estaba en cuarentena", None)
            await self._entered(entry, "ya estaba en cuarentena (se omite en este lote)")
            return True
        if not self.policy.enabled or self._checks_blocked or account.id in self._prechecked:
            return False
        pending = self._open_urls(account.id)
        if self.policy.precheck_min_urls <= 0 or pending <= self.policy.precheck_min_urls:
            return False
        self._prechecked.add(account.id)
        verification = await self._verify(account.username)
        if verification.verdict is Verdict.MISSING:
            entry = self._quarantine(
                account.id, TRIGGER_PRECHECK, f"{pending} URLs pendientes", verification
            )
            await self._entered(entry, f"no existe en Instagram ({verification.detail})")
            return True
        if entry is not None:
            self.service.record_check(entry.id, verification)
        self._echo(
            f"[Cuarentena] @{account.username} comprobada antes de empezar ({pending} URLs):"
            f" {verification.verdict.value} - {verification.detail}"
        )
        return False

    async def after_attempt(self, result, account: Account) -> bool:
        """True when this attempt put the account in quarantine."""

        if not self.policy.enabled:
            return False
        job = result.job
        if job.status is UrlJobStatus.COMPLETED or not self.policy.matches(job.last_error):
            self._streaks[account.id] = 0
            return False
        streak = self._streaks.get(account.id, 0) + 1
        self._streaks[account.id] = streak
        required = self._required.setdefault(account.id, self.policy.error_streak)
        if streak < required or self._checks_blocked:
            return False
        self._streaks[account.id] = 0
        verification = await self._verify(account.username)
        if verification.verdict is not Verdict.MISSING:
            # the posts are gone but the account is not proven missing: ask less and less often
            self._required[account.id] = required * 2
            self._echo(
                f"[Cuarentena] @{account.username}: {streak} errores seguidos, sigue la descarga"
                f" ({verification.verdict.value} - {verification.detail})"
            )
            return False
        entry = self._quarantine(
            account.id, TRIGGER_STREAK, f"{streak} errores seguidos: {job.last_error}", verification
        )
        await self._entered(entry, f"no existe en Instagram ({verification.detail})")
        return True


__all__ = ["DEFAULT_ERRORS", "QuarantineGuard", "QuarantinePolicy"]
