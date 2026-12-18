"""Settings tab «Chrome» (feat-gui-47): speed modes of the Chrome scan and the save confirmation.

Each mode (Intenso / Medio / Moderado) has an editable range for the wait between accounts (seconds)
and for the pause between steps — page loads, scrolls, likes — (milliseconds). The logic lives in
``ig_orchestrator.chrome_scan.speed``; this file only draws the form.
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import replace
from sqlite3 import Connection
from tkinter import colorchooser, messagebox, ttk

from ig_orchestrator.chrome_scan.feed import (
    DEFAULT_MAX_STEPS,
    DEFAULT_NO_NEWS_PRESSES,
    DEFAULT_WAIT_NEW_S,
    load_feed_settings,
    save_feed_settings,
)
from ig_orchestrator.chrome_scan.newaccounts import DEFAULT_PATH, load_default_path, save_default_path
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
from ig_orchestrator.chrome_scan.store import (
    DEFAULT_SCANNED_COLOR,
    DEFAULT_SCANNED_HOURS,
    ScannedSettings,
    load_scanned_settings,
    save_scanned_settings,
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

        # «Escaneada recientemente» (feat-gui-50): text colour in the catalog and the scan table,
        # and not ticked by default in «Preparar escaneo en Chrome».
        scanned = load_scanned_settings(connection)
        box = ttk.LabelFrame(self, text=t("settings.chrome_scanned_box"), padding=8)
        box.grid(row=9, column=0, columnspan=6, sticky="ew", pady=(14, 0))
        self.scanned_highlight = tk.BooleanVar(value=scanned.highlight)
        ttk.Checkbutton(box, text=t("settings.chrome_scanned_highlight"), variable=self.scanned_highlight).grid(
            row=0, column=0, columnspan=4, sticky="w"
        )
        ttk.Label(box, text=t("settings.chrome_scanned_hours")).grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.scanned_hours = tk.StringVar(value=str(scanned.hours))
        ttk.Entry(box, textvariable=self.scanned_hours, width=6).grid(row=1, column=1, sticky="w", padx=6, pady=(6, 0))
        ttk.Label(box, text=t("settings.chrome_scanned_color")).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.scanned_color = tk.StringVar(value=scanned.color)
        self.scanned_sample = tk.Label(box, text=t("settings.chrome_scanned_sample"), foreground=scanned.color)
        self.scanned_sample.grid(row=2, column=1, sticky="w", padx=6, pady=(6, 0))
        ttk.Button(box, text=t("settings.chrome_scanned_pick"), command=self._pick_scanned_color).grid(
            row=2, column=2, sticky="w", pady=(6, 0)
        )
        ttk.Label(box, text=t("settings.chrome_scanned_hint"), foreground="#555", justify=tk.LEFT,
                  wraplength=520).grid(row=3, column=0, columnspan=4, sticky="w", pady=(6, 0))

        # «Escanear Para ti» (feat-gui-62): end-of-feed rules; the limits themselves are in the feed window.
        feed = load_feed_settings(connection)
        feed_box = ttk.LabelFrame(self, text=t("settings.chrome_feed_box"), padding=8)
        feed_box.grid(row=10, column=0, columnspan=6, sticky="ew", pady=(14, 0))
        self.feed_presses = tk.StringVar(value=str(feed.no_news_presses))
        self.feed_steps = tk.StringVar(value=str(feed.max_steps))
        self.feed_wait = tk.StringVar(value=str(feed.wait_new_s))
        for row, (label, variable) in enumerate(
            (
                (t("settings.chrome_feed_presses"), self.feed_presses),
                (t("settings.chrome_feed_steps"), self.feed_steps),
                (t("settings.chrome_feed_wait"), self.feed_wait),
            )
        ):
            ttk.Label(feed_box, text=label).grid(row=row, column=0, sticky="w", pady=2)
            ttk.Entry(feed_box, textvariable=variable, width=6).grid(row=row, column=1, sticky="w", padx=6, pady=2)

        # «Escanear cuentas nuevas» (feat-gui-66): default folder of the scanned accounts.
        path_box = ttk.LabelFrame(self, text=t("settings.chrome_newscan_path"), padding=8)
        path_box.grid(row=11, column=0, columnspan=6, sticky="ew", pady=(14, 0))
        self.newscan_path = tk.StringVar(value=load_default_path(connection))
        ttk.Entry(path_box, textvariable=self.newscan_path, width=52).grid(row=0, column=0, sticky="w")
        ttk.Label(path_box, text=t("settings.chrome_newscan_hint"), foreground="#555", justify=tk.LEFT,
                  wraplength=520).grid(row=1, column=0, sticky="w", pady=(6, 0))

    def _pick_scanned_color(self) -> None:
        _rgb, chosen = colorchooser.askcolor(color=self.scanned_color.get(), parent=self)
        if chosen:
            self.scanned_color.set(chosen)
            self.scanned_sample.configure(foreground=chosen)

    def _restore(self) -> None:
        for mode, variables in self.fields.items():
            base = DEFAULT_PROFILES[mode]
            variables["accounts_min"].set(str(base.accounts_s[0]))
            variables["accounts_max"].set(str(base.accounts_s[1]))
            variables["steps_min"].set(str(base.steps_ms[0]))
            variables["steps_max"].set(str(base.steps_ms[1]))
        self.default_mode.set("medium")
        self.scanned_highlight.set(True)
        self.scanned_hours.set(str(DEFAULT_SCANNED_HOURS))
        self.scanned_color.set(DEFAULT_SCANNED_COLOR)
        self.scanned_sample.configure(foreground=DEFAULT_SCANNED_COLOR)
        self.feed_presses.set(str(DEFAULT_NO_NEWS_PRESSES))
        self.feed_steps.set(str(DEFAULT_MAX_STEPS))
        self.feed_wait.set(str(DEFAULT_WAIT_NEW_S))
        self.newscan_path.set(DEFAULT_PATH)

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
        hours = self.scanned_hours.get().strip()
        if not hours.isdigit() or int(hours) > 24 * 30:
            messagebox.showerror(t("settings.tabs.chrome"), t("settings.chrome_scanned_bad_hours"), parent=self)
            return False
        try:
            presses, steps, wait = (int(v.get().strip()) for v in (self.feed_presses, self.feed_steps, self.feed_wait))
        except ValueError:
            presses = steps = wait = 0
        if not (1 <= presses <= 50 and 1 <= steps <= 2000 and 1 <= wait <= 30):
            messagebox.showerror(t("settings.tabs.chrome"), t("settings.chrome_feed_bad"), parent=self)
            return False
        save_feed_settings(
            self.connection,
            replace(load_feed_settings(self.connection), no_news_presses=presses, max_steps=steps, wait_new_s=wait),
        )
        save_default_path(self.connection, self.newscan_path.get())
        save_scanned_settings(
            self.connection,
            ScannedSettings(highlight=self.scanned_highlight.get(), hours=int(hours), color=self.scanned_color.get()),
        )
        self.connection.execute(
            "INSERT INTO app_settings (key, value, value_type, updated_at) VALUES (?, ?, 'BOOLEAN', datetime('now'))"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (CONFIRM_SETTING, "1" if self.confirm_before_save.get() else "0"),
        )
        self.connection.commit()
        return True
