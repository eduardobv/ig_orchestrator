"""Settings tab «Ejecución»: every ``run.*`` key of the download process.

Values are validated before saving (``RunSettingSpec.parse``) and stored in
``app_settings``; the run child process reads them at start, so changes apply
to the next execution. Precedence: this tab > ``.env`` > built-in default.
"""

from __future__ import annotations

import dataclasses
import tkinter as tk
from sqlite3 import Connection
from tkinter import colorchooser, filedialog, messagebox, ttk

from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.run.run_monitor import (
    DEFAULT_COLORS,
    load_progress_colors,
    save_progress_colors,
)
from ig_orchestrator.gui.shared.theme import Tooltip
from ig_orchestrator.orchestration.run_settings import (
    GROUPS,
    KIND_BOOL,
    KIND_CHOICE,
    KIND_INT,
    KIND_LIST,
    KIND_PATH,
    KIND_SECRET,
    KIND_TEXT,
    KIND_TIME,
    RUN_SETTING_SPECS,
    RunSettingSpec,
    load_run_settings,
    reset_run_settings,
    save_run_settings,
)
from ig_orchestrator.settings import Settings
from ig_orchestrator.telemetry.housekeeping import purge_telemetry


class RunSettingsTab(ttk.Frame):
    def __init__(self, parent: tk.Misc, connection: Connection, env_settings: Settings):
        super().__init__(parent, padding=8)
        self.connection = connection
        self.env_settings = env_settings
        self.variables: dict[str, tk.Variable] = {}

        canvas = tk.Canvas(self, highlightthickness=0, height=380)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        self.body = ttk.Frame(canvas)
        self.body.bind(
            "<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=self.body, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._wheel(canvas)

        self._build_rows()
        footer = ttk.Frame(self)
        ttk.Button(
            footer, text=t("run.reset"), command=self._on_reset
        ).pack(side=tk.LEFT)
        ttk.Button(
            footer, text=t("run.purge_telemetry"), command=self._on_purge_telemetry
        ).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(footer, text=t("run.apply_note"), wraplength=420).pack(
            side=tk.LEFT, padx=8
        )
        footer.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0), before=canvas)

    # -- construction ----------------------------------------------------
    def _wheel(self, canvas: tk.Canvas) -> None:
        def on_wheel(event: tk.Event) -> None:
            canvas.yview_scroll(int(-event.delta / 120), "units")

        self.body.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", on_wheel))
        self.body.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

    def _build_rows(self) -> None:
        current = load_run_settings(self.connection, self.env_settings)
        row = 0
        row = self._build_color_rows(row)
        for group in GROUPS:
            specs = [spec for spec in RUN_SETTING_SPECS if spec.group == group]
            frame = ttk.LabelFrame(self.body, text=t(f"run.group.{group}"), padding=8)
            frame.grid(row=row, column=0, sticky="ew", pady=(0, 8), padx=(0, 8))
            row += 1
            for index, spec in enumerate(specs):
                self._build_spec_row(frame, index, spec, getattr(current, spec.field))
            if group == "httpsession":
                self.session_status = tk.StringVar(value="")
                button_row = ttk.Frame(frame)
                button_row.grid(row=len(specs), column=0, columnspan=2, sticky="w", pady=(6, 0))
                self.test_session_button = ttk.Button(
                    button_row, text=t("run.test_session"), command=self._on_test_session
                )
                self.test_session_button.pack(side=tk.LEFT)
                ttk.Label(button_row, textvariable=self.session_status).pack(
                    side=tk.LEFT, padx=8
                )
        self.body.columnconfigure(0, weight=1)

    def _build_color_rows(self, row: int) -> int:
        """Highlight colour (light green) of the progress line and the account being downloaded."""

        frame = ttk.LabelFrame(self.body, text=t("run.colors.title"), padding=8)
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 8), padx=(0, 8))
        colors = load_progress_colors(self.connection)
        self.color_vars: dict[str, tk.StringVar] = {}
        self.color_swatches: dict[str, tk.Label] = {}
        for index, name in enumerate(DEFAULT_COLORS):
            var = tk.StringVar(value=colors[name])
            self.color_vars[name] = var
            ttk.Label(frame, text=t(f"run.colors.{name}")).grid(row=index, column=0, sticky="w", pady=2)
            swatch = tk.Label(frame, width=4, bg=colors[name], relief="sunken")
            swatch.grid(row=index, column=1, padx=8)
            self.color_swatches[name] = swatch
            ttk.Button(
                frame, text=t("run.colors.pick"), command=lambda n=name: self._pick_color(n)
            ).grid(row=index, column=2)
        ttk.Label(frame, text=t("run.colors.help"), wraplength=420).grid(
            row=len(DEFAULT_COLORS), column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        return row + 1

    def _pick_color(self, name: str) -> None:
        chosen = colorchooser.askcolor(color=self.color_vars[name].get(), parent=self)[1]
        if chosen:
            self.color_vars[name].set(chosen)
            self.color_swatches[name].configure(bg=chosen)

    def _build_spec_row(
        self, frame: ttk.Frame, index: int, spec: RunSettingSpec, value: object
    ) -> None:
        label = ttk.Label(frame, text=t(f"run.{spec.field}"))
        label.grid(row=index, column=0, sticky="w", pady=2)
        text = spec.format(value)
        if spec.kind == KIND_BOOL:
            variable: tk.Variable = tk.BooleanVar(value=bool(value))
            widget: tk.Widget = ttk.Checkbutton(frame, variable=variable)
        elif spec.kind == KIND_CHOICE:
            variable = tk.StringVar(value=text)
            widget = ttk.Combobox(
                frame, textvariable=variable, values=spec.choices, state="readonly", width=12
            )
        elif spec.kind == KIND_PATH:
            variable = tk.StringVar(value=text)
            widget = ttk.Frame(frame)
            ttk.Entry(widget, textvariable=variable, width=30).pack(side=tk.LEFT)
            ttk.Button(
                widget,
                text="…",
                width=3,
                command=lambda v=variable: self._browse(v),
            ).pack(side=tk.LEFT, padx=(2, 0))
        elif spec.kind in (KIND_TEXT, KIND_SECRET, KIND_LIST, KIND_TIME):
            variable = tk.StringVar(value=text)
            widget = ttk.Entry(
                frame,
                textvariable=variable,
                width=8 if spec.kind == KIND_TIME else 52,
                show="•" if spec.kind == KIND_SECRET else "",
            )
        else:
            variable = tk.StringVar(value=text)
            widget = ttk.Spinbox(
                frame,
                textvariable=variable,
                from_=spec.minimum if spec.minimum is not None else 0,
                to=spec.maximum if spec.maximum is not None else 100000,
                width=8,
            )
        widget.grid(row=index, column=1, sticky="w", padx=(12, 0), pady=2)
        self.variables[spec.key] = variable
        help_text = t(f"run.{spec.field}.help")
        Tooltip(label, help_text)
        Tooltip(widget, help_text)

    def _on_test_session(self) -> None:
        """Ask Instagram for a known post with the typed session (worker thread)."""

        import threading

        from ig_orchestrator.http_fallback import HttpFallbackConfig, HttpFallbackError
        from ig_orchestrator.http_fallback.manual import check_session

        if not str(self.variables["run.httpsession.sessionid"].get()).strip():
            messagebox.showwarning(
                t("settings.title"), t("run.test_session_empty"), parent=self
            )
            return
        problem = self.validate()
        if problem is not None:
            spec, reason = problem
            messagebox.showerror(
                t("settings.title"),
                t("run.invalid", name=t(f"run.{spec.field}"), reason=reason),
                parent=self,
            )
            return
        # Settings are read on the Tk thread; only the network runs in the worker.
        collected = self.collect()
        base = load_run_settings(self.connection, self.env_settings)
        values = {
            spec.field: spec.parse(collected[spec.key]) for spec in RUN_SETTING_SPECS
        }
        config = HttpFallbackConfig.from_run_settings(dataclasses.replace(base, **values))
        self.test_session_button.state(["disabled"])
        self.session_status.set(t("run.test_session_wait"))
        outcome: dict[str, object] = {}

        def work() -> None:
            try:
                outcome["files"] = check_session(config)
            except HttpFallbackError as exc:
                outcome["error"] = str(exc)
            except Exception as exc:  # network down, bad host, ...
                outcome["error"] = f"{type(exc).__name__}: {exc}"

        def poll() -> None:
            if worker.is_alive():
                self.after(300, poll)
                return
            self.test_session_button.state(["!disabled"])
            self.session_status.set("")
            if "error" in outcome:
                messagebox.showerror(
                    t("run.test_session"),
                    t("run.test_session_fail", reason=outcome["error"]),
                    parent=self,
                )
            else:
                messagebox.showinfo(
                    t("run.test_session"),
                    t("run.test_session_ok", files=outcome.get("files", 0)),
                    parent=self,
                )

        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        self.after(300, poll)

    def _browse(self, variable: tk.Variable) -> None:
        folder = filedialog.askdirectory(parent=self)
        if folder:
            variable.set(folder)

    # -- actions ---------------------------------------------------------
    def collect(self) -> dict[str, str]:
        collected: dict[str, str] = {}
        for spec in RUN_SETTING_SPECS:
            variable = self.variables[spec.key]
            if spec.kind == KIND_BOOL:
                collected[spec.key] = "1" if variable.get() else "0"
            else:
                collected[spec.key] = str(variable.get()).strip()
        return collected

    def validate(self) -> tuple[RunSettingSpec, str] | None:
        """Return (spec, reason) of the first invalid value, or None."""

        for key, text in self.collect().items():
            spec = next(s for s in RUN_SETTING_SPECS if s.key == key)
            try:
                spec.parse(text)
            except ValueError as exc:
                return spec, str(exc)
        return None

    def save(self) -> bool:
        """Validate and persist; shows the problem and returns False if invalid."""

        problem = self.validate()
        if problem is not None:
            spec, reason = problem
            messagebox.showerror(
                t("settings.title"),
                t("run.invalid", name=t(f"run.{spec.field}"), reason=reason),
                parent=self,
            )
            return False
        save_run_settings(self.connection, self.collect(), self.env_settings)
        save_progress_colors(self.connection, {n: v.get() for n, v in self.color_vars.items()})
        return True

    def _on_purge_telemetry(self) -> None:
        if not messagebox.askyesno(
            t("run.purge_telemetry"), t("run.purge_telemetry_confirm"), parent=self
        ):
            return
        try:
            removed = purge_telemetry(self.connection, older_than_days=0)
        except Exception as exc:  # telemetry tables may not exist (v1 database)
            messagebox.showerror(t("run.purge_telemetry"), str(exc), parent=self)
            return
        messagebox.showinfo(
            t("run.purge_telemetry"),
            t("run.purge_telemetry_done").format(count=removed),
            parent=self,
        )

    def _on_reset(self) -> None:
        if not messagebox.askyesno(
            t("run.reset"), t("run.reset_confirm"), parent=self
        ):
            return
        reset_run_settings(self.connection)
        save_progress_colors(self.connection, dict(DEFAULT_COLORS))
        for name, value in DEFAULT_COLORS.items():
            self.color_vars[name].set(value)
            self.color_swatches[name].configure(bg=value)
        loaded = load_run_settings(self.connection, self.env_settings)
        for spec in RUN_SETTING_SPECS:
            value = getattr(loaded, spec.field)
            variable = self.variables[spec.key]
            if spec.kind == KIND_BOOL:
                variable.set(bool(value))
            else:
                variable.set(spec.format(value))


__all__ = ["RunSettingsTab"]
