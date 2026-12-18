"""Scan of new accounts from Chrome (feat-gui-66, no Tk, no network).

Plan side of ``tasks/spikes/spike_new_accounts_scan.md``: the accounts the user ticked in «Posibles cuentas a
seguir» become a ``NewScanPlan`` that serialises to the **``ig-newscan-job/1``** the userscript reads. The
script only *reads* (owner id, first post date, post/reel/highlight URLs); nothing is downloaded from Chrome.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from sqlite3 import Connection

from ig_orchestrator.chrome_scan.feed import (
    CANDIDATE_DISMISSED,
    CANDIDATE_RENAMED,
    ORIGIN_CATALOG,
    CandidateAccount,
)
from ig_orchestrator.chrome_scan.job import _stamp
from ig_orchestrator.chrome_scan.speed import SpeedProfile, _read, _write

NEWSCAN_JOB_SCHEMA = "ig-newscan-job/1"
DEFAULT_PATH = r"G:\4K Stogram\02.NEWS"
PATH_KEY = "chrome.newscan.path"
MAX_ACCOUNTS = 50  # per job; same cap as the normal scan (script side: ``NEWSCAN_MAX_CUENTAS``)
DEFAULT_MAX_PAGES = 400  # scroll steps per tab: a safety cap, not a goal (an account of thousands of posts fits)
MAX_PAGES_LIMIT = 5000
_USERNAME = re.compile(r"^[A-Za-z0-9._]{1,30}$")


class NewScanError(ValueError):
    """The plan is not valid (no accounts, bad username, too many accounts…)."""


@dataclass(frozen=True, slots=True)
class NewScanOptions:
    max_pages: int = DEFAULT_MAX_PAGES
    delay_between_accounts_s: tuple[int, int] = (20, 60)
    delay_between_steps_ms: tuple[int, int] = (2500, 6000)
    speed_mode: str = "medium"

    @classmethod
    def from_profile(cls, profile: SpeedProfile, max_pages: int = DEFAULT_MAX_PAGES) -> "NewScanOptions":
        return cls(
            max_pages=max_pages,
            delay_between_accounts_s=profile.accounts_s,
            delay_between_steps_ms=profile.steps_ms,
            speed_mode=profile.mode,
        )

    def clamped(self) -> "NewScanOptions":
        return NewScanOptions(
            max_pages=max(1, min(MAX_PAGES_LIMIT, int(self.max_pages))),
            delay_between_accounts_s=self.delay_between_accounts_s,
            delay_between_steps_ms=self.delay_between_steps_ms,
            speed_mode=self.speed_mode,
        )


@dataclass(frozen=True, slots=True)
class NewScanAccount:
    username: str
    path: str  # folder that will hold the account (``destination_path``), editable per account


@dataclass(slots=True)
class NewScanPlan:
    accounts: list[NewScanAccount] = field(default_factory=list)
    default_path: str = DEFAULT_PATH
    options: NewScanOptions = field(default_factory=NewScanOptions)
    job_id: str = ""
    created_at: str = ""

    def validate(self) -> None:
        if not self.accounts:
            raise NewScanError("No hay cuentas que escanear.")
        if len(self.accounts) > MAX_ACCOUNTS:
            raise NewScanError(f"Máximo {MAX_ACCOUNTS} cuentas por escaneo (hay {len(self.accounts)}).")
        seen: set[str] = set()
        for account in self.accounts:
            if not _USERNAME.match(account.username):
                raise NewScanError(f"Usuario no válido: {account.username!r}")
            key = account.username.casefold()
            if key in seen:
                raise NewScanError(f"Cuenta repetida: {account.username}")
            seen.add(key)

    def set_path(self, username: str, path: str) -> None:
        """Override the folder of one account (empty = the default path)."""

        self.accounts = [
            NewScanAccount(a.username, path.strip() or self.default_path) if a.username.casefold() == username.casefold() else a
            for a in self.accounts
        ]

    def set_all_paths(self, path: str) -> None:
        self.default_path = path.strip() or DEFAULT_PATH
        self.accounts = [NewScanAccount(a.username, self.default_path) for a in self.accounts]

    def to_dict(self) -> dict:
        self.validate()
        options = self.options.clamped()
        return {
            "schema": NEWSCAN_JOB_SCHEMA,
            "job_id": self.job_id,
            "created_at": self.created_at,
            "options": {
                "max_pages": options.max_pages,
                "delay_between_accounts_s": list(options.delay_between_accounts_s),
                "delay_between_steps_ms": list(options.delay_between_steps_ms),
                "speed_mode": options.speed_mode,
            },
            "accounts": [{"username": a.username, "path": a.path or self.default_path} for a in self.accounts],
        }


# ------------------------------------------------------------------------------ choosing accounts


def can_tick(account: CandidateAccount) -> bool:
    """A candidate can be ticked unless it was dismissed or marked as renamed (not new)."""

    return account.status not in (CANDIDATE_DISMISSED, CANDIDATE_RENAMED)


def tick_by_default(account: CandidateAccount) -> bool:
    """«Marcar visibles» ticks those that may be new; catalog accounts (already in the app) are not ticked."""

    return can_tick(account) and account.origin != ORIGIN_CATALOG


def plan_from_candidates(
    accounts: list[CandidateAccount],
    *,
    default_path: str = DEFAULT_PATH,
    options: NewScanOptions | None = None,
    now: datetime | None = None,
) -> NewScanPlan:
    """Plan for the ticked candidates (order kept, repeated usernames dropped)."""

    path = default_path.strip() or DEFAULT_PATH
    chosen: list[NewScanAccount] = []
    seen: set[str] = set()
    for account in accounts:
        key = account.username.casefold()
        if key in seen or not can_tick(account):
            continue
        seen.add(key)
        chosen.append(NewScanAccount(account.username, path))
    plan = NewScanPlan(
        chosen, path, (options or NewScanOptions()).clamped(), **_stamp(now or datetime.now(timezone.utc), "newscan")
    )
    plan.validate()
    return plan


# ------------------------------------------------------------------------------ settings and job file


def load_default_path(connection: Connection) -> str:
    return _read(connection, PATH_KEY) or DEFAULT_PATH


def save_default_path(connection: Connection, path: str) -> None:
    _write(connection, PATH_KEY, path.strip() or DEFAULT_PATH)
    connection.commit()


def save_newscan_job_file(plan: NewScanPlan, directory: Path) -> tuple[Path, str]:
    """Write ``<job_id>.json`` (as ``save_job_file`` does for a normal scan) and return it with the JSON text."""

    text = json.dumps(plan.to_dict(), ensure_ascii=False, indent=2)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{plan.job_id}.json"
    path.write_text(text, encoding="utf-8")
    return path, text
