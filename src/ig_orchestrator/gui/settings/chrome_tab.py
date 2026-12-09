"""Settings tab «Chrome» (feat-gui-47): speed modes of the Chrome scan and the save confirmation.

Each mode (Intenso / Medio / Moderado) has an editable range for the wait between accounts (seconds)
and for the pause between steps — page loads, scrolls, likes — (milliseconds). The logic lives in
``ig_orchestrator.chrome_scan.speed``; this file only draws the form.
"""

from __future__ import annotations

import tkinter as tk
from sqlite3 import Connection
from tkinter import messagebox, ttk

from ig_orchestrator.chrome_scan.speed import (
    ACCOUNTS_FLOOR_S,
    DEFAULT_PROFILES,
    MODES,
    STEPS_FLOOR_MS,
    SpeedProfile,
    SpeedSettingsError,
    load_default_mode,
    load_profiles,
    save_profiles,
)
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import _gui_setting

CONFIRM_SETTING = "chrome.confirm_before_save"


class ChromeSettingsTab(ttk.Frame):
    def __init__(self, parent: tk.Misc, connection: Connection):
        super().__init__(parent, padding=12)
        self.connection = connection
        profiles = load_profiles(connection)
        self.fields: dict[str, dict[str, tk.StringVar]] = {}

        ttk.Label(self, text=t("settings.chrome_intro"), justify=tk.LEFT, wraplength=520).grid(
            row=0, column=0, columnspan=6, sticky="w"
        )
        headers = (
            "",
            t("settings.chrome_accounts_min"),
            t("settings.chrome_accounts_max"),
            t("settings.chrome_steps_min"),
            t("settings.chrome_steps_max"),
        )
        for column, text in enumerate(headers):
            ttk.Label(self, text=text, font=("Segoe UI", 9, "bold")).grid(
                row=1, column=column, sticky="w", padx=(0, 8), pady=(10, 2)
            )
        for row, mode in enumerate(MODES, start=2):
            profile = profiles[mode]
            variables = {
                "accounts_min": tk.StringVar(value=str(profile.accounts_s[0])),
                "accounts_max": tk.StringVar(value=str(profile.accounts_s[1])),
                "steps_min": tk.StringVar(value=str(profile.steps_ms[0])),
                "steps_max": tk.StringVar(value=str(profile.steps_ms[1])),
            }
            self.fields[mode] = variables
            ttk.Label(self, text=t(f"chrome.speed.{mode}")).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=2)
            for column, name in enumerate(("accounts_min", "accounts_max", "steps_min", "steps_max"), start=1):
                ttk.Entry(self, textvariable=variables[name], width=9).grid(row=row, column=column, padx=(0, 8), pady=2)
        ttk.Label(
            self,
            text=t("settings.chrome_limits", accounts=ACCOUNTS_FLOOR_S, steps=STEPS_FLOOR_MS),
            foreground="#555",
            justify=tk.LEFT,
            wraplength=520,
        ).grid(row=5, column=0, columnspan=6, sticky="w", pady=(4, 0))

        self.default_mode = tk.StringVar(value=load_default_mode(connection))
        ttk.Label(self, text=t("settings.chrome_default_mode")).grid(row=6, column=0, sticky="w", pady=(12, 0))
        mode_row = ttk.Frame(self)
        mode_row.grid(row=6, column=1, columnspan=5, sticky="w", pady=(12, 0))
        for mode in MODES:
            ttk.Radiobutton(mode_row, text=t(f"chrome.speed.{mode}"), value=mode, variable=self.default_mode).pack(
                side=tk.LEFT, padx=(0, 10)
            )
        ttk.Button(self, text=t("settings.chrome_restore"), command=self._restore).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=(10, 0)
        )
        self.confirm_before_save = tk.BooleanVar(
            value=_gui_setting(connection, CONFIRM_SETTING, "1") in {"1", "true"}
        )
        ttk.Checkbutton(self, text=t("settings.chrome_confirm"), variable=self.confirm_before_save).grid(
            row=8, column=0, columnspan=6, sticky="w", pady=(16, 0)
        )

    def _restore(self) -> None:
        for mode, variables in self.fields.items():
            base = DEFAULT_PROFILES[mode]
            variables["accounts_min"].set(str(base.accounts_s[0]))
            variables["accounts_max"].set(str(base.accounts_s[1]))
            variables["steps_min"].set(str(base.steps_ms[0]))
            variables["steps_max"].set(str(base.steps_ms[1]))
        self.default_mode.set("medium")

    def _profiles(self) -> dict[str, SpeedProfile]:
        profiles: dict[str, SpeedProfile] = {}
        for mode, variables in self.fields.items():
            try:
                profiles[mode] = SpeedProfile(
                    mode,
                    (int(variables["accounts_min"].get()), int(variables["accounts_max"].get())),
                    (int(variables["steps_min"].get()), int(variables["steps_max"].get())),
                )
            except ValueError as exc:
                raise SpeedSettingsError(t("settings.chrome_not_number", mode=t(f"chrome.speed.{mode}"))) from exc
        return profiles

    def save(self) -> bool:
        """Validate and store; shows the error and returns False when a range is invalid."""

        try:
            save_profiles(self.connection, self._profiles(), self.default_mode.get())
        except SpeedSettingsError as exc:
            messagebox.showerror(t("settings.tabs.chrome"), str(exc), parent=self)
            return False
        self.connection.execute(
            "INSERT INTO app_settings (key, value, value_type, updated_at) VALUES (?, ?, 'BOOLEAN', datetime('now'))"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (CONFIRM_SETTING, "1" if self.confirm_before_save.get() else "0"),
        )
        self.connection.commit()
        return True
