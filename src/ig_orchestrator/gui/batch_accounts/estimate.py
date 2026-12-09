"""Estimated time to run the accounts of the current (possibly unsaved) batch (feat-gui-40)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence

from ig_orchestrator.gui.draft.models import AccountDraft
from ig_orchestrator.gui.batches.resume import AccountRuntimeProgress
from ig_orchestrator.gui.run.run_monitor import estimate_accounts_wait_seconds, estimate_urls_seconds
from ig_orchestrator.input.url_classifier import UrlClassifierError, classify_instagram_url
from ig_orchestrator.models import PublicationType
from ig_orchestrator.orchestration.run_settings import RunSettings


def _urls_by_type(account: AccountDraft) -> Counter[str]:
    kinds: Counter[str] = Counter()
    if account.download_stories:  # the generated stories URL is not in ``urls``
        kinds[PublicationType.STORY.value] += 1
    for url in account.urls:
        if not url.strip():
            continue
        try:
            kinds[classify_instagram_url(url).value] += 1
        except UrlClassifierError:
            kinds[PublicationType.UNKNOWN.value] += 1
    return kinds


def estimate_batch_seconds(
    accounts: Sequence[AccountDraft],
    progress: Mapping[str, AccountRuntimeProgress],
    run: RunSettings,
    averages: dict[str, float],
) -> float | None:
    """Seconds still needed to run ``accounts``; ``None`` for an empty batch.

    ``progress`` is keyed by casefolded username. For an account that already ran, only its
    open URLs (plus any added to the draft since) count, in proportion to its URL mix.
    """

    if not accounts:
        return None
    total = 0.0
    accounts_with_work = 0
    for account in accounts:
        kinds = _urls_by_type(account)
        planned = sum(kinds.values())
        remaining = planned
        done = progress.get(account.username.casefold())
        if done is not None:
            added = max(0, planned - done.total_items)
            left = 0 if done.renamed else done.pending_items + done.retry_items
            remaining = min(planned, left + added)
        if remaining <= 0:
            continue
        share = remaining / planned
        total += estimate_urls_seconds({k: n * share for k, n in kinds.items()}, run, averages)
        accounts_with_work += 1
    return total + estimate_accounts_wait_seconds(accounts_with_work, run)


__all__ = ["estimate_batch_seconds"]
