from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date
from io import StringIO
from sqlite3 import Connection
from urllib.parse import urlparse

from ig_orchestrator.db import AccountHistoryRepository
from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
from ig_orchestrator.input import (
    BatchCreationAccount,
    BatchCreationRequest,
    BatchCreationResult,
    create_batch,
    update_draft_batch,
)
from ig_orchestrator.models import InputBatchStatus
from ig_orchestrator.renaming.owner_id import owner_id_problem
from ig_orchestrator.input.url_classifier import classify_instagram_url
from ig_orchestrator.settings import Settings


class BatchDraftValidationError(ValueError):
    """Raised when a GUI batch draft cannot be persisted."""


@dataclass(frozen=True, slots=True)
class AccountDraftValidation:
    username: str
    url_count: int
    duplicate_count: int
    invalid_urls: tuple[str, ...]
    publication_types: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class NewAccountDetails:
    owner_id: str
    start_init_date: str
    destination_path: str


def save_batch_draft(
    draft: BatchDraft,
    connection: Connection,
    *,
    settings: Settings | None = None,
    batch_id: int | None = None,
) -> BatchCreationResult:
    request = validate_batch_draft(draft, allow_empty=batch_id is not None)
    if batch_id is None:
        result = create_batch(
            request,
            connection,
            settings=settings,
            status=InputBatchStatus.DRAFT,
        )
    else:
        result = update_draft_batch(
            batch_id,
            request,
            connection,
            settings=settings,
        )
    start_date = draft.default_start_now_date.strip()
    from ig_orchestrator.db.schema_mode import is_gui_schema

    if is_gui_schema(connection):
        connection.execute(
            """
            UPDATE batches
            SET start_date = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (start_date, result.batch.id),
        )
    else:
        connection.execute(
            """
            UPDATE input_batches
            SET default_start_now_date = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (start_date, result.batch.id),
        )
    stored_accounts = {account.username.casefold(): account for account in result.accounts}
    for account in draft.accounts:
        save_catalog_metadata_to_history(account, connection)
        stored = stored_accounts.get(_normalize_username(account.username).casefold())
        if stored is None or stored.id is None:
            continue
        has_catalog_meta = account.is_new_account or account.is_catalog_update
        rename_values = (
            int(account.is_new_account),
            account.owner_id.strip() if has_catalog_meta else None,
            account.start_init_date.strip() if account.is_new_account or account.is_renew else None,
            account.destination_path.strip() if has_catalog_meta else None,
            stored.id,
        )
        if is_gui_schema(connection):
            connection.execute(
                """
                UPDATE batch_accounts
                SET is_new_account = ?,
                    rename_owner_id = ?,
                    rename_start_init_date = ?,
                    rename_destination_path = ?,
                    updated_at = datetime('now')
                WHERE id = ?
                """,
                rename_values,
            )
        else:
            connection.execute(
                """
                UPDATE accounts
                SET is_new_account = ?,
                    rename_owner_id = ?,
                    rename_start_init_date = ?,
                    rename_destination_path = ?,
                    updated_at = datetime('now')
                WHERE id = ?
                """,
                rename_values,
            )
    connection.commit()
    return result


def save_new_account_to_catalog(
    account: AccountDraft,
    connection: Connection,
) -> None:
    """Persist a checked new account in the global catalog immediately."""
    save_catalog_metadata_to_history(account, connection)


def save_catalog_metadata_to_history(
    account: AccountDraft,
    connection: Connection,
) -> None:
    """Persist New account, Update or Renew metadata into account_history."""
    _check_exclusive_flags(account)
    if account.is_renew:
        username = validate_username(account.username)
        AccountHistoryRepository(connection).update_start_init_date(
            username, start_init_date=validate_renew_details(account)
        )
        return
    if account.is_new_account:
        username = validate_username(account.username)
        details = validate_new_account_details(account)
        AccountHistoryRepository(connection).update_rename_metadata(
            username,
            owner_id=details.owner_id,
            destination_path=details.destination_path,
            start_init_date=details.start_init_date,
        )
        return
    if account.is_catalog_update:
        username = validate_username(account.username)
        details = validate_catalog_update_details(account)
        AccountHistoryRepository(connection).update_identity_and_path(
            username,
            owner_id=details.owner_id,
            destination_path=details.destination_path,
        )


def validate_batch_draft(
    draft: BatchDraft,
    *,
    allow_empty: bool = False,
) -> BatchCreationRequest:
    batch_name = draft.batch_name.strip()
    if not batch_name:
        raise BatchDraftValidationError("Batch name must not be blank")

    default_date = _parse_date(draft.default_start_now_date, "default start date")
    if not draft.accounts and not allow_empty:
        raise BatchDraftValidationError("Batch must contain at least one account")

    accounts = []
    for index, account in enumerate(draft.accounts, start=1):
        accounts.append(_validate_account(account, index, default_date))

    return BatchCreationRequest(
        schema_version=draft.schema_version.strip() or "1.0",
        batch_name=batch_name,
        source_file=None,
        accounts=tuple(accounts),
    )


def inspect_account_draft(
    account: AccountDraft,
    *,
    default_start_now_date: str,
) -> AccountDraftValidation:
    default_date = _parse_date(default_start_now_date, "default start date")
    username = _normalize_username(account.username)
    urls, duplicates = _normalized_urls(account.urls)
    invalid_urls: list[str] = []
    publication_types: set[str] = set()
    for url in urls:
        try:
            publication_types.add(classify_instagram_url(url).value)
            _validate_instagram_domain(url)
        except ValueError:
            invalid_urls.append(url)

    return AccountDraftValidation(
        username=username,
        url_count=len(urls),
        duplicate_count=len(duplicates),
        invalid_urls=tuple(invalid_urls),
        publication_types=tuple(sorted(publication_types)),
    )


def _validate_account(
    account: AccountDraft,
    index: int,
    default_date: date,
) -> BatchCreationAccount:
    context = f"account #{index}"
    try:
        username = validate_username(account.username)
    except BatchDraftValidationError as exc:
        raise BatchDraftValidationError(f"{context}: {exc}") from exc

    try:
        _check_exclusive_flags(account)
    except BatchDraftValidationError as exc:
        raise BatchDraftValidationError(f"{context}: {exc}") from exc
    if account.is_renew:
        try:
            validate_renew_details(account)
        except BatchDraftValidationError as exc:
            raise BatchDraftValidationError(f"{context}: {exc}") from exc
    elif account.is_new_account:
        try:
            validate_new_account_details(account)
        except BatchDraftValidationError as exc:
            raise BatchDraftValidationError(f"{context}: {exc}") from exc
    elif account.is_catalog_update:
        try:
            validate_catalog_update_details(account)
        except BatchDraftValidationError as exc:
            raise BatchDraftValidationError(f"{context}: {exc}") from exc

    start_now_date = (
        _parse_date(account.start_now_date, f"{context} start date")
        if account.start_now_date.strip()
        else default_date
    )
    urls, _duplicates = _normalized_urls(account.urls)
    for url in urls:
        try:
            _validate_instagram_domain(url)
            classify_instagram_url(url)
        except ValueError as exc:
            raise BatchDraftValidationError(f"{context}: invalid URL {url}") from exc

    if not account.download_stories and not urls:
        raise BatchDraftValidationError(
            f"{context}: enable stories or add at least one URL"
        )

    return BatchCreationAccount(
        username=username,
        start_now_date=start_now_date,
        download_stories=account.download_stories,
        urls=tuple(urls),
        priority=max(0, int(account.priority or 0)),
    )


def _check_exclusive_flags(account: AccountDraft) -> None:
    if sum((account.is_new_account, account.is_catalog_update, account.is_renew)) > 1:
        raise BatchDraftValidationError(
            "New account, Update and Renew cannot be enabled at the same time"
        )


def validate_renew_details(account: AccountDraft) -> str:
    """Renew only needs the First Post Date; owner id and path stay as they are in the catalog."""

    start_init_date = account.start_init_date.strip()
    if not start_init_date:
        raise BatchDraftValidationError("startInitDate is required for Renew")
    _parse_date(start_init_date, "startInitDate")
    return start_init_date


def validate_new_account_details(account: AccountDraft) -> NewAccountDetails:
    owner_id = account.owner_id.strip()
    if not owner_id:
        raise BatchDraftValidationError("ownerId is required for a new account")
    problem = owner_id_problem(owner_id)
    if problem:
        raise BatchDraftValidationError(problem)

    start_init_date = account.start_init_date.strip()
    if not start_init_date:
        raise BatchDraftValidationError("startInitDate is required for a new account")
    _parse_date(start_init_date, "startInitDate")

    destination_path = account.destination_path.strip()
    if not destination_path:
        raise BatchDraftValidationError("path is required for a new account")

    return NewAccountDetails(
        owner_id=owner_id,
        start_init_date=start_init_date,
        destination_path=destination_path,
    )


@dataclass(frozen=True, slots=True)
class CatalogUpdateDetails:
    owner_id: str
    destination_path: str


def validate_catalog_update_details(account: AccountDraft) -> CatalogUpdateDetails:
    owner_id = account.owner_id.strip()
    if not owner_id:
        raise BatchDraftValidationError("ownerId is required for Update")
    problem = owner_id_problem(owner_id)
    if problem:
        raise BatchDraftValidationError(problem)

    destination_path = account.destination_path.strip()
    if not destination_path:
        raise BatchDraftValidationError("path is required for Update")

    return CatalogUpdateDetails(
        owner_id=owner_id,
        destination_path=destination_path,
    )


def normalize_username(value: str) -> str:
    """Strip surrounding space and a leading ``@``. Comparison should casefold."""

    return value.strip().lstrip("@").strip()


def _normalize_username(value: str) -> str:
    return normalize_username(value)


_VALID_USERNAME = re.compile(r"^[A-Za-z0-9._]{1,30}$")


def is_valid_username(value: str) -> bool:
    """True when *value* (already normalized) is a plain Instagram username."""

    return _VALID_USERNAME.match(value) is not None


def validate_username(value: str) -> str:
    """Return the normalized username or raise if it is not a plain username.

    Only letters, digits, dot and underscore (max 30) are accepted: no links,
    ``www``, slashes or any other character.
    """

    username = normalize_username(value)
    if not username:
        raise BatchDraftValidationError("username must not be blank")
    if not is_valid_username(username):
        raise BatchDraftValidationError(
            f"invalid username '{username}': only letters, digits, '.' and '_' "
            "(max 30); links, www, slashes or other characters are not allowed"
        )
    return username


def _normalized_urls(values: list[str]) -> tuple[list[str], list[str]]:
    urls: list[str] = []
    duplicates: list[str] = []
    seen: set[str] = set()
    for raw_url in _parse_url_lines(values):
        url = raw_url.strip()
        if not url:
            continue
        identity = _url_identity(url)
        if identity in seen:
            duplicates.append(url)
            continue
        urls.append(url)
        seen.add(identity)
    return urls, duplicates


def normalize_url_lines(values: list[str]) -> list[str]:
    parsed_urls: list[str] = []
    seen: set[str] = set()
    for value in _parse_url_lines(values):
        identity = _url_identity(value)
        if identity not in seen:
            parsed_urls.append(value)
            seen.add(identity)
    return parsed_urls


def _url_identity(url: str) -> str:
    """Return a stable identity for equivalent Instagram publication URLs."""
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower().rstrip(".")
    path_parts = [part for part in parsed.path.split("/") if part]
    if (
        (hostname == "instagram.com" or hostname.endswith(".instagram.com"))
        and len(path_parts) >= 2
        and path_parts[0].lower() in {"p", "reel"}
    ):
        return f"instagram-publication:{path_parts[1]}"
    return url


def _parse_url_lines(values: list[str]) -> list[str]:
    text = "\n".join(values)
    parsed_urls: list[str] = []
    for row in csv.reader(StringIO(text), skipinitialspace=True):
        for raw_value in row:
            value = raw_value.strip().strip('"').strip("'").strip()
            if value.endswith(","):
                value = value[:-1].strip()
            if value:
                parsed_urls.append(value)
    return parsed_urls


def _parse_date(value: str, label: str) -> date:
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise BatchDraftValidationError(
            f"{label} must use YYYY-MM-DD format"
        ) from exc


def _validate_instagram_domain(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("URL must use http or https")
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if hostname != "instagram.com" and not hostname.endswith(".instagram.com"):
        raise ValueError("URL must use an Instagram domain")


__all__ = [
    "AccountDraftValidation",
    "BatchDraftValidationError",
    "CatalogUpdateDetails",
    "NewAccountDetails",
    "inspect_account_draft",
    "normalize_url_lines",
    "normalize_username",
    "is_valid_username",
    "validate_username",
    "save_catalog_metadata_to_history",
    "save_new_account_to_catalog",
    "save_batch_draft",
    "validate_catalog_update_details",
    "validate_new_account_details",
    "validate_renew_details",
    "validate_batch_draft",
]
