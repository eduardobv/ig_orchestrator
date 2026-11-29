"""Estimated time of the accounts in the current batch (feat-gui-40)."""

from __future__ import annotations

from dataclasses import fields

from ig_orchestrator.gui.batch_accounts.estimate import estimate_batch_seconds
from ig_orchestrator.gui.batches.resume import AccountRuntimeProgress
from ig_orchestrator.gui.draft.models import AccountDraft
from ig_orchestrator.orchestration.run_settings import RunSettings

AVERAGES = {"STORY": 20.0, "REEL": 8.0, "POST": 12.0}


def _run() -> RunSettings:
    values = {field.name: 0 for field in fields(RunSettings)}
    values.update(between_urls_seconds=2, accountcheck_interval_seconds=30)
    run = object.__new__(RunSettings)
    for name, value in values.items():
        object.__setattr__(run, name, value)
    return run


def _account(name: str, *, reels: int = 0, stories: bool = False) -> AccountDraft:
    return AccountDraft(
        username=name,
        download_stories=stories,
        urls=[f"https://www.instagram.com/reel/{name}{n}/" for n in range(reels)],
        start_now_date="2026-01-01",
    )


def _progress(name: str, total: int, pending: int, renamed: bool = False) -> AccountRuntimeProgress:
    return AccountRuntimeProgress(1, name, "PENDING", total, total - pending, 0, pending, 0, renamed)


def test_empty_batch_has_no_estimate() -> None:
    assert estimate_batch_seconds([], {}, _run(), AVERAGES) is None


def test_estimate_grows_with_each_account_added() -> None:
    first = _account("a", reels=3)
    second = _account("b", reels=1, stories=True)

    one = estimate_batch_seconds([first], {}, _run(), AVERAGES)
    two = estimate_batch_seconds([first, second], {}, _run(), AVERAGES)

    assert one == 3 * (8 + 2)
    assert two == one + (8 + 2) + (20 + 2) + 30  # reel, generated story and the wait between accounts


def test_only_what_is_left_of_a_loaded_batch_counts() -> None:
    accounts = [_account("done", reels=4), _account("half", reels=4)]
    progress = {"done": _progress("done", 4, 0), "half": _progress("half", 4, 2)}

    assert estimate_batch_seconds(accounts, progress, _run(), AVERAGES) == 2 * (8 + 2)


def test_urls_added_to_a_finished_account_count_and_renamed_ones_do_not() -> None:
    accounts = [_account("a", reels=5), _account("b", reels=2)]
    progress = {"a": _progress("a", 4, 0), "b": _progress("b", 2, 2, renamed=True)}

    assert estimate_batch_seconds(accounts, progress, _run(), AVERAGES) == 8 + 2
