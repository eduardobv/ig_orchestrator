"""feat-gui-41: username boxes only take the characters of an Instagram username (no links)."""

from __future__ import annotations

import re
import tkinter as tk
from tkinter import messagebox

from ig_orchestrator.gui.i18n import t

# A leading "@" is tolerated because it is stripped everywhere (``normalize_username``).
_USERNAME_INPUT = re.compile(r"@?[A-Za-z0-9._]{0,30}")


def is_allowed_username_input(value: str) -> bool:
    """True when *value* may be in a username box (also while it is still being typed)."""

    return _USERNAME_INPUT.fullmatch(value) is not None


def warn_invalid_username(parent: tk.Misc, value: str) -> None:
    shown = value.strip()
    if len(shown) > 80:
        shown = shown[:80] + "…"
    messagebox.showwarning(
        t("username.invalid.title"),
        t("username.invalid.body", value=shown),
        parent=parent,
    )


def attach_username_validation(widget: tk.Widget, variable: tk.StringVar) -> None:
    """Reject typing or pasting anything that is not a username into *widget*.

    A paste that only brings extra spaces or a line break is cleaned and accepted.
    Programmatic ``variable.set`` is not intercepted.
    """

    def on_edit(action: str, proposed: str, inserted: str) -> bool:
        # Deleting ("0") is always allowed, also in a legacy name with other characters.
        if action == "0" or is_allowed_username_input(proposed):
            return True
        cleaned = proposed.strip()
        if inserted.strip() and is_allowed_username_input(cleaned):
            # after_idle: changing the variable inside the validation would disable it.
            widget.after_idle(lambda: variable.set(cleaned))
        elif len(inserted) > 1:
            widget.after_idle(lambda: warn_invalid_username(widget.winfo_toplevel(), inserted))
        else:
            widget.bell()
        return False

    widget.configure(validate="key", validatecommand=(widget.register(on_edit), "%d", "%P", "%S"))


__all__ = ["attach_username_validation", "is_allowed_username_input", "warn_invalid_username"]
