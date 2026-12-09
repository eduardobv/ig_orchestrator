"""Explicit state of the Telegram bot during a run (v4.30.1).

``UP``       the bot answers (any message counts, even an error reply).
``SUSPECT``  one URL went unanswered; the next URL decides.
``DOWN``     two different URLs and the test URL went unanswered: nothing else is
             sent to the bot, except the periodic check made by the coordinator.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from enum import StrEnum
from typing import Iterator

from ig_orchestrator.logging_config import get_logger

logger = get_logger()


class BotState(StrEnum):
    UP = "UP"
    SUSPECT = "SUSPECT"
    DOWN = "DOWN"


class BotHealth:
    def __init__(self, on_change: Callable[[BotState, BotState, str], None] | None = None) -> None:
        self._state = BotState.UP
        self._checking = False
        self._on_change = on_change

    @property
    def state(self) -> BotState:
        return self._state

    @property
    def is_down(self) -> bool:
        return self._state is BotState.DOWN

    @property
    def sending_blocked(self) -> bool:
        """True when nothing may be sent to the bot (down and not in a check)."""

        return self._state is BotState.DOWN and not self._checking

    @contextmanager
    def checking(self) -> Iterator[None]:
        """Allow the coordinator's own check messages while the bot is down."""

        previous, self._checking = self._checking, True
        try:
            yield
        finally:
            self._checking = previous

    def set(self, state: BotState, reason: str = "") -> None:
        if state is self._state:
            return
        previous, self._state = self._state, state
        logger.warning("Bot state: {} -> {} {}", previous.value, state.value, reason)
        if self._on_change is not None:
            try:
                self._on_change(previous, state, reason)
            except Exception:
                logger.warning("Bot state callback failed", exc_info=True)


__all__ = ["BotHealth", "BotState"]
