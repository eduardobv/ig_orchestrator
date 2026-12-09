"""Does an Instagram account exist? Anonymous check confirmed against a control account."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ig_orchestrator.account_status.checker import (
    AccountStatus,
    CheckOutcome,
    Fetcher,
    check_account,
    default_fetcher,
)

DEFAULT_CONTROL = "instagram"


class Verdict(StrEnum):
    EXISTS = "EXISTS"
    MISSING = "MISSING"
    DOUBTFUL = "DOUBTFUL"  # nothing can be said: never quarantine on this


@dataclass(frozen=True, slots=True)
class Verification:
    username: str
    verdict: Verdict
    http_status: int | None
    detail: str
    profile_id: str = ""
    rate_limited: bool = False


def verify_account(
    username: str,
    *,
    control: str = DEFAULT_CONTROL,
    timeout: float = 15.0,
    fetcher: Fetcher = default_fetcher,
) -> Verification:
    """Blocking (network). ``MISSING`` only when the control account answers as available.

    A login wall or a block makes every profile look missing, so a "not found" is believed only
    if an account known to exist is still seen at that moment.
    """

    outcome = check_account(username, timeout=timeout, fetcher=fetcher)
    if outcome.status is AccountStatus.AVAILABLE:
        return _result(username, Verdict.EXISTS, outcome, outcome.detail)
    if outcome.status is not AccountStatus.UNAVAILABLE:
        return _result(username, Verdict.DOUBTFUL, outcome, outcome.detail)
    control = control.strip().lstrip("@") or DEFAULT_CONTROL
    if control.casefold() == username.strip().lstrip("@").casefold():
        return _result(username, Verdict.DOUBTFUL, outcome, f"{outcome.detail}; es la cuenta de control")
    reference = check_account(control, timeout=timeout, fetcher=fetcher)
    if reference.status is not AccountStatus.AVAILABLE:
        detail = f"{outcome.detail}; la cuenta de control @{control} tampoco responde bien ({reference.detail})"
        return Verification(
            username, Verdict.DOUBTFUL, outcome.http_status, detail,
            rate_limited=outcome.rate_limited or reference.rate_limited,
        )
    return _result(username, Verdict.MISSING, outcome, f"{outcome.detail} (HTTP {outcome.http_status}); control @{control} OK")


def _result(username: str, verdict: Verdict, outcome: CheckOutcome, detail: str) -> Verification:
    return Verification(
        username, verdict, outcome.http_status, detail,
        profile_id=outcome.profile_id, rate_limited=outcome.rate_limited,
    )


__all__ = ["DEFAULT_CONTROL", "Verdict", "Verification", "verify_account"]
