"""Owner id entries: digits only, and a visible warning when something else is typed or pasted."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ig_orchestrator.gui.i18n import t
from ig_orchestrator.renaming.owner_id import OWNER_ID_RULE, owner_id_problem


def warn_invalid_owner_id(parent: tk.Misc, value: str) -> None:
    """Tell the user that *value* is not an owner id (the owner id goes into every renamed file)."""

    problem = owner_id_problem(value) or OWNER_ID_RULE
    messagebox.showwarning(t("owner_id.invalid.title"), t("owner_id.invalid.body", problem=problem), parent=parent)


def attach_owner_id_validation(entry: ttk.Entry) -> None:
    """Reject any edit that would leave non-digits in *entry* and warn the user about it.

    Applies to typing and to paste (Ctrl+V, context menu); programmatic ``var.set`` is not intercepted,
    callers validate with :func:`owner_id_problem` before saving.
    """

    def on_edit(proposed: str) -> bool:
        text = proposed.strip()
        if text == "" or text.isascii() and text.isdigit() and text == proposed:
            return True
        entry.after_idle(lambda: warn_invalid_owner_id(entry.winfo_toplevel(), proposed))
        return False

    entry.configure(validate="key", validatecommand=(entry.register(on_edit), "%P"))
