from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import StrEnum
from typing import Deque, Generic, Iterable, TypeVar

from ig_orchestrator.models import PublicationType, UrlJobStatus

# Bot message "Media not found or unavailable": the post may be gone, so the
# retry budget is small (and skipped when Instagram confirms it was removed).
MEDIA_NOT_FOUND_ERROR_TYPE = "MEDIA_NOT_FOUND_OR_UNAVAILABLE"
MEDIA_NOT_FOUND_MAX_RETRIES = 3
# The bot did not answer in time: usually a temporary glitch, but not forever.
NO_BOT_RESPONSE_ERROR_TYPE = "NO_BOT_RESPONSE"
NO_BOT_RESPONSE_MAX_RETRIES = 3
# Text stored with that error: lets the silence be recognised even when the type
# could not be persisted (databases created before v4.30.1 lack the lookup row).
NO_BOT_RESPONSE_TEXT = "Telegram bot returned no response before timeout."
# Stories expire, so they get at most 2 retries (a lower configured budget wins).
STORY_MAX_RETRIES = 2


class RetryDecisionAction(StrEnum):
    RETRY = "RETRY"
    FAILED_FINAL = "FAILED_FINAL"
    DO_NOT_RETRY = "DO_NOT_RETRY"


@dataclass(frozen=True, slots=True)
class RetryDecision:
    action: RetryDecisionAction
    status: UrlJobStatus | None
    delay_seconds: int | None = None
    reason: str | None = None

    @property
    def should_retry(self) -> bool:
        return self.action == RetryDecisionAction.RETRY

    @property
    def is_final_failure(self) -> bool:
        return self.action == RetryDecisionAction.FAILED_FINAL


T = TypeVar("T")


class RetryQueue(Generic[T]):
    """Small FIFO queue for retry rounds; it never sleeps or schedules time."""

    def __init__(self, items: Iterable[T] | None = None) -> None:
        self._items: Deque[T] = deque(items or ())

    def enqueue(self, item: T) -> None:
        self._items.append(item)

    def requeue(self, item: T) -> None:
        self.enqueue(item)

    def pop_next(self) -> T | None:
        if not self._items:
            return None
        return self._items.popleft()

    def __bool__(self) -> bool:
        return bool(self._items)

    def __len__(self) -> int:
        return len(self._items)

    def snapshot(self) -> tuple[T, ...]:
        return tuple(self._items)


def resolve_max_retries_for_error(
    max_retries: int,
    last_error_type: str | None,
    publication_type: PublicationType | None = None,
    *,
    story_max_retries: int = STORY_MAX_RETRIES,
    media_not_found_max_retries: int = MEDIA_NOT_FOUND_MAX_RETRIES,
    no_response_max_retries: int | None = None,
) -> int:
    """Cap max_retries for known error types that should not use the global budget."""

    if publication_type is PublicationType.STORY:
        max_retries = min(max_retries, story_max_retries)
    if last_error_type == MEDIA_NOT_FOUND_ERROR_TYPE:
        return min(max_retries, media_not_found_max_retries)
    if (
        last_error_type == NO_BOT_RESPONSE_ERROR_TYPE
        and no_response_max_retries is not None
    ):
        return min(max_retries, no_response_max_retries)
    return max_retries


def calculate_retry_decision(
    *,
    retries: int,
    max_retries: int,
    base_seconds: int,
    max_seconds: int,
    non_retryable: bool,
    last_error_type: str | None = None,
    publication_type: PublicationType | None = None,
    story_max_retries: int = STORY_MAX_RETRIES,
    media_not_found_max_retries: int = MEDIA_NOT_FOUND_MAX_RETRIES,
    no_response_max_retries: int | None = None,
) -> RetryDecision:
    """Calculate retry backoff and final-failure decisions without sleeping."""

    _validate_non_negative("retries", retries)
    _validate_non_negative("max_retries", max_retries)
    _validate_positive("base_seconds", base_seconds)
    _validate_positive("max_seconds", max_seconds)

    effective_max_retries = resolve_max_retries_for_error(
        max_retries,
        last_error_type,
        publication_type,
        story_max_retries=story_max_retries,
        media_not_found_max_retries=media_not_found_max_retries,
        no_response_max_retries=no_response_max_retries,
    )

    if non_retryable:
        return RetryDecision(
            action=RetryDecisionAction.FAILED_FINAL,
            status=UrlJobStatus.FAILED_FINAL,
            reason="non_retryable",
        )

    if retries >= effective_max_retries:
        return RetryDecision(
            action=RetryDecisionAction.FAILED_FINAL,
            status=UrlJobStatus.FAILED_FINAL,
            reason="max_retries_reached",
        )

    delay_seconds = min(base_seconds * (2**retries), max_seconds)
    return RetryDecision(
        action=RetryDecisionAction.RETRY,
        status=UrlJobStatus.RETRY_PENDING,
        delay_seconds=delay_seconds,
        reason="retry_pending",
    )


def _validate_non_negative(name: str, value: int) -> None:
    if value < 0:
        raise ValueError(f"{name} must not be negative")


def _validate_positive(name: str, value: int) -> None:
    if value <= 0:
        raise ValueError(f"{name} must be positive")


__all__ = [
    "MEDIA_NOT_FOUND_ERROR_TYPE",
    "MEDIA_NOT_FOUND_MAX_RETRIES",
    "RetryDecision",
    "STORY_MAX_RETRIES",
    "RetryDecisionAction",
    "RetryQueue",
    "calculate_retry_decision",
    "resolve_max_retries_for_error",
]
