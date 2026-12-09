"""Quarantine dialogs: information, continue download and unify."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from datetime import date
from tkinter import ttk

from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import _suggest_batch_name, bind_escape_close, center_modal_on_parent


class InfoWindow:
    """One reusable, non modal window: a click on another account replaces its content."""

    def __init__(self, parent: tk.Tk, on_verify: Callable[[int], None]) -> None:
        self.parent = parent
        self.entry_id = 0
        self.window = tk.Toplevel(parent)
        self.window.geometry("900x560")
        self.window.minsize(640, 360)
        self.window.transient(parent)
        self.window.columnconfigure(0, weight=1)
        self.window.rowconfigure(0, weight=1)
        self.text = tk.Text(self.window, wrap="none")
        self.text.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=(10, 0))
        yscroll = ttk.Scrollbar(self.window, orient=tk.VERTICAL, command=self.text.yview)
        yscroll.grid(row=0, column=1, sticky="ns", pady=(10, 0))
        xscroll = ttk.Scrollbar(self.window, orient=tk.HORIZONTAL, command=self.text.xview)
        xscroll.grid(row=1, column=0, sticky="ew", padx=(10, 0))
        self.text.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        buttons = ttk.Frame(self.window, padding=10)
        buttons.grid(row=2, column=0, columnspan=2, sticky="ew")
        ttk.Button(buttons, text=t("quar.menu.verify"), command=lambda: on_verify(self.entry_id)).pack(side=tk.LEFT)
        ttk.Button(buttons, text=t("quar.copy"), command=self._copy).pack(side=tk.LEFT, padx=6)
        ttk.Button(buttons, text=t("quar.close"), command=self.window.destroy).pack(side=tk.RIGHT)
        center_modal_on_parent(self.window, parent)
        bind_escape_close(self.window, on_close=self.window.destroy)

    def _copy(self) -> None:
        self.window.clipboard_clear()
        self.window.clipboard_append(self.text.get("1.0", "end-1c"))

    def alive(self) -> bool:
        try:
            return bool(self.window.winfo_exists())
        except tk.TclError:
            return False

    def show(self, entry_id: int, title: str, body: str) -> None:
        self.entry_id = entry_id
        self.window.title(title)
        self.text.configure(state="normal")
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", body)
        self.text.configure(state="disabled")
        self.window.deiconify()
        self.window.lift()


def _modal(parent: tk.Misc, title: str) -> tuple[tk.Toplevel, ttk.Frame]:
    window = tk.Toplevel(parent)
    window.title(title)
    window.transient(parent)
    window.resizable(False, False)
    body = ttk.Frame(window, padding=14)
    body.grid(row=0, column=0, sticky="nsew")
    return window, body


def _run_modal(window: tk.Toplevel, parent: tk.Misc) -> None:
    center_modal_on_parent(window, parent)
    bind_escape_close(window, on_close=window.destroy)
    window.grab_set()
    parent.wait_window(window)


def ask_continuation(
    parent: tk.Tk,
    *,
    username: str,
    pending: int,
    download_stories: bool,
    targets: list[tuple[int, str]],
) -> dict | None:
    """Where the pending URLs go: a new saved batch or one that never ran."""

    window, body = _modal(parent, t("quar.continue.title", user=username))
    result: dict = {}
    ttk.Label(body, text=t("quar.continue.info", user=username, pending=pending), wraplength=460).grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
    mode = tk.StringVar(value="new")
    name_var = tk.StringVar(value=_suggest_batch_name())
    date_var = tk.StringVar(value=date.today().isoformat())
    target_var = tk.StringVar(value=targets[0][1] if targets else "")
    stories_var = tk.BooleanVar(value=download_stories)
    ttk.Radiobutton(body, text=t("quar.continue.new"), variable=mode, value="new").grid(
        row=1, column=0, columnspan=2, sticky="w")
    ttk.Label(body, text=t("quar.continue.name")).grid(row=2, column=0, sticky="w", padx=(22, 6))
    ttk.Entry(body, textvariable=name_var, width=42).grid(row=2, column=1, sticky="w")
    ttk.Label(body, text=t("quar.continue.date")).grid(row=3, column=0, sticky="w", padx=(22, 6), pady=4)
    ttk.Entry(body, textvariable=date_var, width=14).grid(row=3, column=1, sticky="w")
    existing = ttk.Radiobutton(body, text=t("quar.continue.existing"), variable=mode, value="existing")
    existing.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
    box = ttk.Combobox(body, textvariable=target_var, values=[n for _i, n in targets], state="readonly", width=40)
    box.grid(row=5, column=1, sticky="w")
    if not targets:
        existing.configure(state="disabled")
        box.configure(state="disabled")
    ttk.Checkbutton(body, text=t("quar.continue.stories"), variable=stories_var).grid(
        row=6, column=0, columnspan=2, sticky="w", pady=(10, 0))

    def accept() -> None:
        target = None
        if mode.get() == "existing":
            target = next((i for i, n in targets if n == target_var.get()), None)
        result.update(
            target_batch_id=target, new_batch_name=name_var.get().strip(),
            start_date=date_var.get().strip(), download_stories=bool(stories_var.get()),
        )
        window.destroy()

    buttons = ttk.Frame(body)
    buttons.grid(row=7, column=0, columnspan=2, sticky="e", pady=(14, 0))
    ttk.Button(buttons, text=t("quar.cancel"), command=window.destroy).pack(side=tk.RIGHT)
    ttk.Button(buttons, text=t("quar.continue.ok"), command=accept).pack(side=tk.RIGHT, padx=6)
    _run_modal(window, parent)
    return result or None


def ask_account(parent: tk.Tk, *, title: str, prompt: str, usernames: list[str]) -> str | None:
    """Pick an existing catalog account (type to filter the list)."""

    window, body = _modal(parent, title)
    chosen: list[str] = []
    ttk.Label(body, text=prompt, wraplength=440).grid(row=0, column=0, sticky="w", pady=(0, 8))
    value = tk.StringVar()
    box = ttk.Combobox(body, textvariable=value, values=usernames[:200], width=42)
    box.grid(row=1, column=0, sticky="ew")

    def narrow(_event=None) -> None:
        text = value.get().strip().lstrip("@").casefold()
        box.configure(values=[name for name in usernames if text in name.casefold()][:200])

    def accept() -> None:
        chosen.append(value.get().strip().lstrip("@"))
        window.destroy()

    box.bind("<KeyRelease>", narrow)
    buttons = ttk.Frame(body)
    buttons.grid(row=2, column=0, sticky="e", pady=(12, 0))
    ttk.Button(buttons, text=t("quar.cancel"), command=window.destroy).pack(side=tk.RIGHT)
    ttk.Button(buttons, text=t("quar.accept"), command=accept).pack(side=tk.RIGHT, padx=6)
    box.focus_set()
    _run_modal(window, parent)
    return chosen[0] if chosen and chosen[0] else None


__all__ = ["InfoWindow", "ask_account", "ask_continuation"]
