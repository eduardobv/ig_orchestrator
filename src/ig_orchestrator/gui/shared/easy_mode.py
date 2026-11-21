"""Easy mode: hover instead of click (buttons and checkboxes) for the whole GUI.

One global ``<Enter>`` binding (``bind_all``) covers the main window and every modal.
Text boxes are untouched (they only get focus on click) and the catalog tree has its
own one-click behaviour in ``catalog/panel.py``.
"""

from __future__ import annotations

import time
import tkinter as tk
from typing import Callable

# Items that can react to hover: (key, kind, enabled by default). Everything else is out of
# easy mode and not configurable. Label text: locale key ``easy.item.<key>``.
EASY_ITEMS: tuple[tuple[str, str, bool], ...] = (
    ("paste_add", "button", True),
    ("add_update", "button", True),
    ("paste", "button", False),
    ("normalize", "button", False),
    ("clear_editor", "button", False),
    ("stories", "check", True),
    ("new_account", "check", False),
    ("update", "check", False),
    ("renew", "check", False),
    ("priority", "check", False),
)
EASY_SETTING_KEY = "ui.easy_mode_items"
DEFAULT_EASY_KEYS = frozenset(key for key, _kind, on in EASY_ITEMS if on)
_VALID_KEYS = frozenset(key for key, _kind, _on in EASY_ITEMS)

_BUTTON_CLASSES = frozenset({"TButton", "Button"})
_CHECK_CLASSES = frozenset({"TCheckbutton", "Checkbutton"})
# A mouse move must have happened this recently for an <Enter> to count: Tk also sends
# <Enter> when a modal opens or closes under a still cursor, and that must not fire.
_MOTION_WINDOW_S = 0.25
# After a button fires, other buttons that appear under the cursor are ignored briefly
# (e.g. Run <-> Pause share one cell, a modal opens right under the pointer).
_BUTTON_COOLDOWN_S = 0.6


def tag_easy(widget, key: str):
    """Mark ``widget`` as the configurable easy-mode item ``key`` (returns the widget)."""
    widget.easy_key = key
    return widget


def parse_easy_keys(raw: str | None) -> frozenset[str]:
    """Stored value (comma separated keys) -> set of enabled keys; None/blank -> defaults."""
    if raw is None or not str(raw).strip():
        return DEFAULT_EASY_KEYS
    if str(raw).strip() == "-":
        return frozenset()
    return frozenset(k.strip() for k in str(raw).split(",") if k.strip() in _VALID_KEYS)


def serialize_easy_keys(keys) -> str:
    chosen = [key for key, _kind, _on in EASY_ITEMS if key in keys]
    return ",".join(chosen) if chosen else "-"


def _is_disabled(widget: tk.Misc) -> bool:
    try:
        if hasattr(widget, "instate"):
            return bool(widget.instate(["disabled"]))
        return str(widget.cget("state")) == "disabled"
    except tk.TclError:
        return True


class EasyModeHover:
    def __init__(
        self,
        root: tk.Misc,
        is_enabled: Callable[[], bool],
        enabled_keys: Callable[[], "frozenset[str] | set[str]"],
    ) -> None:
        self._is_enabled = is_enabled
        self._enabled_keys = enabled_keys
        self._last_motion = 0.0
        self._last_button_fire = 0.0
        root.bind_all("<Motion>", self._on_motion, add="+")
        root.bind_all("<Enter>", self._on_enter, add="+")

    def _on_motion(self, _event: tk.Event) -> None:
        self._last_motion = time.monotonic()

    def _on_enter(self, event: tk.Event) -> None:
        widget = event.widget
        if not isinstance(widget, tk.Misc) or not self._is_enabled():
            return
        key = getattr(widget, "easy_key", None)
        if key is None or key not in self._enabled_keys():
            return  # only tagged AND enabled items react
        try:
            cls = widget.winfo_class()
        except tk.TclError:
            return
        if cls not in _BUTTON_CLASSES and cls not in _CHECK_CLASSES:
            return
        now = time.monotonic()
        if now - self._last_motion > _MOTION_WINDOW_S or _is_disabled(widget):
            return
        if cls in _BUTTON_CLASSES:
            if now - self._last_button_fire < _BUTTON_COOLDOWN_S:
                return
            self._last_button_fire = now
        try:
            widget.invoke()  # type: ignore[attr-defined]
        except tk.TclError:
            pass


def install_easy_mode_hover(
    root: tk.Misc,
    is_enabled: Callable[[], bool],
    enabled_keys: Callable[[], "frozenset[str] | set[str]"],
) -> EasyModeHover:
    return EasyModeHover(root, is_enabled, enabled_keys)
