"""feat-gui-41: one row per account in the current batch; a repeated username is merged."""

from __future__ import annotations

from dataclasses import dataclass, replace

from ig_orchestrator.gui.draft.models import AccountDraft, BatchDraft
from ig_orchestrator.gui.draft.priority import username_key
from ig_orchestrator.gui.draft.service import normalize_url_lines


@dataclass(frozen=True, slots=True)
class AccountMergePreview:
    existing_urls: int
    added_urls: int
    repeated_urls: int
    adds_stories: bool


def find_account_index(
    accounts: list[AccountDraft],
    username: str,
    *,
    exclude: int | None = None,
) -> int | None:
    """Index of the row that already holds *username* (``@`` and case ignored)."""

    target = username_key(username)
    for index, account in enumerate(accounts):
        if index != exclude and username_key(account.username) == target:
            return index
    return None


def merge_account_drafts(existing: AccountDraft, incoming: AccountDraft) -> AccountDraft:
    """Add the URLs and stories of *incoming* to *existing*.

    URLs keep the existing order and repeated publications appear once. The existing row
    keeps its date and its New account / Update / Renew data; those are taken from
    *incoming* only when the existing row has none.
    """

    merged = replace(
        existing,
        urls=normalize_url_lines([*existing.urls, *incoming.urls]),
        download_stories=existing.download_stories or incoming.download_stories,
        priority=existing.priority or incoming.priority,
        start_now_date=existing.start_now_date or incoming.start_now_date,
    )
    if existing.is_new_account or existing.is_catalog_update or existing.is_renew:
        return merged
    if not (incoming.is_new_account or incoming.is_catalog_update or incoming.is_renew):
        return merged
    return replace(
        merged,
        is_new_account=incoming.is_new_account,
        is_catalog_update=incoming.is_catalog_update,
        is_renew=incoming.is_renew,
        owner_id=incoming.owner_id,
        start_init_date=incoming.start_init_date,
        destination_path=incoming.destination_path,
    )


def preview_merge(existing: AccountDraft, incoming: AccountDraft) -> AccountMergePreview:
    """What merging would change, for the confirmation message."""

    existing_count = len(normalize_url_lines(existing.urls))
    incoming_count = len(normalize_url_lines(incoming.urls))
    added = len(merge_account_drafts(existing, incoming).urls) - existing_count
    return AccountMergePreview(
        existing_urls=existing_count,
        added_urls=added,
        repeated_urls=incoming_count - added,
        adds_stories=incoming.download_stories and not existing.download_stories,
    )


__all__ = [
    "AccountMergePreview",
    "find_account_index",
    "merge_account_drafts",
    "preview_merge",
]


def append_accounts(existing: BatchDraft, incoming: list[AccountDraft]) -> BatchDraft:
    """*existing* plus *incoming* accounts: new usernames go last, repeated ones are merged (feat-gui-57)."""

    accounts = list(existing.accounts)
    for account in incoming:
        index = find_account_index(accounts, account.username)
        if index is None:
            accounts.append(account)
        else:
            accounts[index] = merge_account_drafts(accounts[index], account)
    return replace(existing, accounts=accounts)
