from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from sqlite3 import IntegrityError
import tkinter as tk
from tkinter import font as tkfont
from tkinter import colorchooser, filedialog, messagebox, ttk

from ig_orchestrator import __version__
from ig_orchestrator.db.downloaded_files_cleanup import purge_downloaded_files
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.gui.account_catalog_service import (
    AccountCatalogService,
    filter_catalog_entries,
    list_usernames_active_on_date,
)
from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
from ig_orchestrator.gui.batch_draft_service import (
    BatchDraftValidationError,
    inspect_account_draft,
    normalize_url_lines,
    save_catalog_metadata_to_history,
    save_new_account_to_catalog,
    save_batch_draft,
)
from ig_orchestrator.gui.batch_queue_service import (
    BatchQueueError,
    QueueStatus,
    add_batches_to_open_queue,
    collect_queue_rename_parameters,
    collect_rename_parameters,
    finish_queue_after_rename,
    get_open_queue,
    get_queue,
    mark_current_item_completed,
    move_queue_item,
    pause_queue,
    remove_queue_item,
    start_or_resume_queue,
)
from ig_orchestrator.gui.batches.restart import restart_batch
from ig_orchestrator.gui.batch_resume_service import (
    AccountRuntimeProgress,
    ProblemUrlKind,
    activate_draft_batch,
    awaiting_rename_run_message,
    complete_account_manually,
    delete_draft_batch,
    fail_account_manually,
    finish_batch,
    get_account_runtime_progress,
    is_batch_ready_for_rename,
    list_account_problem_urls,
    list_historical_batches,
    list_managed_batches,
    load_batch_draft,
    mark_batch_executed_elsewhere,
    mark_batch_interrupted,
    resolve_account_download_folder,
)
from ig_orchestrator.gui.batch_transfer_service import (
    BatchTransferError,
    export_batch_to_path,
    import_batch_from_path,
)
from ig_orchestrator.gui.catalog_colors import load_catalog_colors, save_color
from ig_orchestrator.gui.catalog_tree import build_catalog_tree
from ig_orchestrator.gui.i18n import current_language, t
from ig_orchestrator.gui.run.run_monitor import RunMonitor, format_duration, run_config_lines
from ig_orchestrator.orchestration.run_settings import load_run_settings
from ig_orchestrator.gui.process_runner import (
    build_manual_rename_command,
    build_run_continue_command,
    format_manual_rename_command_preview,
)
from ig_orchestrator.gui.rename_folder_status import (
    decide_rename_completion,
    list_unmoved_account_folders,
)
from ig_orchestrator.gui.shared.helpers import (
    _ACCOUNT_PROGRESS_RE,
    _BATCH_COLUMNS,
    _BOT_STATUS_RE,
    _HTTP_STATUS_RE,
    _RUN_STOP_RE,
    _URL_RESULT_RE,
    _CATALOG_COLORS,
    _ITEM_PROGRESS_RE,
    _account_display_status,
    _batch_column_samples,
    _batch_mode_details,
    _catalog_entry_colors,
    _draft_signature,
    _generate_default_batch_name,
    _gui_setting,
    _instagram_profile_url,
    _new_account_rename_parameters,
    _open_chrome_tab,
    _open_path_in_explorer,
    _play_completion_sound,
    _send_test_telegram,
    _set_ttk_enabled,
    _sort_accounts_by_username,
    _suggest_batch_name,
    _timestamp_console_text,
    _username_heading_title,
    _window_mode_title,
    catalog_focus_username,
    filter_batch_accounts,
    stories_cell_text,
)
from ig_orchestrator.gui.text_edit import (
    bind_edit_context_menu,
    first_clipboard_line,
    read_clipboard,
)
from ig_orchestrator.gui.theme import (
    STATUS_TONE_BUSY,
    STATUS_TONE_IDLE,
    Tooltip,
    compact_icon_button,
    icon_button,
)
from ig_orchestrator.gui.treeview_sort import bind_treeview_sort
from ig_orchestrator.input.batch_creation_service import DuplicateBatchNameError
from ig_orchestrator.models import AccountHistoryStatus
from ig_orchestrator.orchestration.processing_policy import (
    read_stories_first_enabled,
    write_stories_first_enabled,
)


_RUN_NOISE_RE = re.compile(r"^(SQLite database:|Run continue processed|- .+: \w+ \d+/\d+ URLs)")


def _log_eta_update(app) -> None:
    """Log the refreshed estimate after a wait (bot stalled / HTTP pause)."""

    monitor = getattr(app, "run_monitor", None)
    if monitor is not None:
        app._write_console(f"Tiempo estimado actualizado: {format_duration(monitor.estimate_seconds())}\n")


class RunControllerMixin:
    """Mixin: save/execute/cancel batch."""

    def _start_new_batch(self) -> None:
        """Leave any loaded batch untouched in SQLite and open a clean draft."""

        if self.process_runner.is_running():
            return
        self.history_readonly = False
        self.saved_batch_id = None
        self.saved_draft_signature = None
        self.active_batch_id = None
        self.runtime_progress = {}
        self.batch_ready_for_rename = False
        self.rename_new_accounts = ()
        self.last_run_was_dry_run = False
        self.cancel_requested = False
        self.active_process_kind = None
        if getattr(self, "paused_batch_id", None) is not None:
            self.paused_batch_id = None
            self._set_pause_button_mode(False)
            self.pause_button.configure(state="disabled")
        self.batch_name_var.set(_generate_default_batch_name())
        today = date.today().isoformat()
        self.default_date_var.set(today)
        self.accounts.clear()
        self.selected_index = None
        self.tree.selection_remove(*self.tree.selection())
        self._set_editor_editable(True)
        self._clear_editor()
        self._refresh_table()
        self._refresh_catalog()
        self.account_progress_var.set("Cuentas: -")
        self.item_progress_var.set("Items: -")
        self.rename_button.configure(state="disabled")
        self._update_batch_context()
        self._set_status("Nuevo lote sin registrar")
        self._set_status_tone(STATUS_TONE_IDLE)
        self._write_console(
            "Nuevo lote iniciado. El lote anterior permanece sin cambios en SQLite.\n"
        )


    def _load_persisted_draft(self, batch_id: int, draft: BatchDraft) -> None:
        self._scan_mode_on_batch_loaded(batch_id)  # feat-gui-52
        self.history_readonly = False
        self.batch_name_var.set(draft.batch_name)
        self.default_date_var.set(draft.default_start_now_date)
        self.accounts = list(draft.accounts)
        self.selected_index = None
        self.saved_batch_id = batch_id
        self.saved_draft_signature = _draft_signature(draft)
        self.active_batch_id = batch_id
        self.rename_new_accounts = _new_account_rename_parameters(self.accounts)
        self._set_editor_editable(True)
        self._clear_editor()
        self.tree.selection_remove(*self.tree.selection())
        self._refresh_runtime_progress()
        self._refresh_catalog()
        self._update_batch_context()
        self._write_console(
            f"Lote {batch_id} recuperado desde SQLite: {draft.batch_name}.\n"
        )


    def _load_historical_batch(self, batch_id: int, draft: BatchDraft) -> None:
        """Open a COMPLETED batch for inspection only."""
        self._scan_mode_on_batch_loaded(batch_id)  # feat-gui-52
        self.history_readonly = True
        self.batch_name_var.set(draft.batch_name)
        self.default_date_var.set(draft.default_start_now_date)
        self.accounts = list(draft.accounts)
        self.selected_index = None
        self.saved_batch_id = None
        self.saved_draft_signature = None
        self.active_batch_id = batch_id
        self.batch_ready_for_rename = False
        self.rename_new_accounts = _new_account_rename_parameters(self.accounts)
        self._set_editor_editable(True)
        self._clear_editor()
        self._set_editor_editable(False)
        self.tree.selection_remove(*self.tree.selection())
        self._refresh_runtime_progress()
        self._refresh_catalog()
        self._update_batch_context()
        self._set_status(f"Histórico solo lectura id {batch_id}")
        self._write_console(
            f"Histórico abierto (solo lectura): {draft.batch_name} "
            f"(id={batch_id}, COMPLETED).\n"
            "Puedes inspeccionar cuentas, URLs y carpetas. "
            "Usa «Nuevo lote» para salir.\n"
        )


    def _save_batch(self, *, show_confirmation: bool = True) -> int | None:
        if self._history_guard("registrar o actualizar el lote"):
            return None
        draft = BatchDraft(
            batch_name=self.batch_name_var.get(),
            default_start_now_date=self.default_date_var.get(),
            accounts=list(self.accounts),
        )
        try:
            result = save_batch_draft(
                draft,
                self.connection,
                settings=self.settings,
                batch_id=self.saved_batch_id,
            )
        except BatchDraftValidationError as exc:
            messagebox.showerror("Validation", str(exc))
            return None
        except DuplicateBatchNameError as exc:
            messagebox.showerror("Guardar lote", str(exc))
            return None
        except IntegrityError as exc:
            messagebox.showerror(
                "Guardar lote",
                "No se pudo guardar el lote por una restricción de SQLite. "
                "Revisa que el nombre no esté repetido y que no haya "
                f"cuentas duplicadas.\n\n{exc}",
            )
            return None
        except ValueError as exc:
            messagebox.showerror("SQLite", str(exc))
            return None

        self.saved_batch_id = result.batch.id
        self.active_batch_id = result.batch.id
        self.saved_draft_signature = _draft_signature(draft)
        self._refresh_runtime_progress()
        self._refresh_today_catalog()
        self._refresh_catalog()
        self._update_batch_context()
        self._write_console(
            f"Lote guardado: {result.batch.batch_name} (id={result.batch.id}, estado=DRAFT)\n"
            f"SQLite database: {self.settings.sqlite_db_path}\n"
        )
        self._set_status(f"Lote guardado id {result.batch.id}")
        self._update_pending_button_label()
        if show_confirmation:
            messagebox.showinfo("Lote registrado", f"Lote registrado con id {result.batch.id}")
        return result.batch.id


    def _execute(self) -> None:
        if self._history_guard("ejecutar el lote"):
            return
        if self.process_runner.is_running():
            return
        if self.saved_batch_id is None and self.active_batch_id is not None:
            message = awaiting_rename_run_message(
                self.connection, self.active_batch_id, self.batch_name_var.get()
            )
            if message is not None:
                messagebox.showinfo(t("run.awaiting_rename.title"), message)
                return

        draft = BatchDraft(
            batch_name=self.batch_name_var.get(),
            default_start_now_date=self.default_date_var.get(),
            accounts=list(self.accounts),
        )
        if not draft.accounts:
            messagebox.showerror(
                "Ejecución",
                "No se puede ejecutar un lote vacío. Agrega al menos una cuenta.",
            )
            return
        # A batch already started (stopped/paused -> PARTIAL) lives in SQLite
        # under its name: resume it instead of trying to register it again.
        if (
            self.saved_batch_id is None
            and self.active_batch_id is not None
            and self.saved_draft_signature == _draft_signature(draft)
        ):
            row = self.connection.execute(
                "SELECT status FROM input_batches WHERE id = ?",
                (self.active_batch_id,),
            ).fetchone()
            if row is not None and str(row["status"]) not in {"DRAFT", "COMPLETED"}:
                self.paused_batch_id = None
                self._set_pause_button_mode(False)
                self._set_status_tone(STATUS_TONE_IDLE)
                self._start_batch(self.active_batch_id)
                return
        batch_id = (
            self.saved_batch_id
            if self.saved_batch_id is not None
            and self.saved_draft_signature == _draft_signature(draft)
            else self._save_batch(show_confirmation=False)
        )
        if batch_id is None:
            return

        self._set_status_tone(STATUS_TONE_IDLE)
        self._start_batch(batch_id)


    def _start_batch(
        self,
        batch_id: int,
        *,
        account_ids: frozenset[int] | None = None,
        stop_after_failures: int = 0,
        http_only: bool = False,
        http_interval: float | None = None,
        http_limit: int | None = None,
    ) -> None:
        """Run the batch; with ``account_ids`` only those accounts (right-click Run).

        ``stop_after_failures`` (feat-gui-37, «Completar por bot») stops the run after that many
        failed URLs in a row; 0 = never.
        """
        if self.process_runner.is_running():
            return
        if self._quarantine_busy:  # feat-uc2-33: folders may be moving
            messagebox.showinfo(t("quar.title"), t("quar.busy"), parent=self.root)
            return

        try:
            activate_draft_batch(self.connection, batch_id)
        except ValueError as exc:
            messagebox.showerror("Ejecucion", str(exc))
            return
        if self.saved_batch_id == batch_id:
            self.saved_batch_id = None

        # SQLite already contains the stable processing order and the complete
        # rename metadata. Rehydrate before every start/resume so the GUI never
        # relies on a stale in-memory draft.
        try:
            persisted_draft = load_batch_draft(self.connection, batch_id)
        except ValueError as exc:
            messagebox.showerror("Ejecucion", str(exc))
            return
        self.batch_name_var.set(persisted_draft.batch_name)
        self.default_date_var.set(persisted_draft.default_start_now_date)
        self.accounts = list(persisted_draft.accounts)
        self.saved_draft_signature = _draft_signature(persisted_draft)
        self.selected_index = None
        self.runtime_progress = {}
        self._clear_editor()
        self.tree.selection_remove(*self.tree.selection())
        self._refresh_table()
        self._refresh_catalog()

        self.batch_ready_for_rename = False
        self.rename_new_accounts = _new_account_rename_parameters(self.accounts)
        self.last_run_was_dry_run = False
        self.active_batch_id = batch_id
        self._update_batch_context()
        self.cancel_requested = False
        self.active_process_kind = "batch"
        self.account_run_ids = account_ids
        self.rename_button.configure(state="disabled")
        command = build_run_continue_command(
            batch_id,
            dry_run=self.last_run_was_dry_run,
            account_ids=account_ids,
            stop_after_failures=stop_after_failures,
            http_only=http_only,
            http_interval=http_interval,
            http_limit=http_limit,
        )
        self._begin_run_monitor(batch_id, command, account_ids)
        self.account_progress_var.set("Cuentas: iniciando...")
        self.item_progress_var.set("Items: iniciando...")
        self._set_process_running(True)
        try:
            self.process_runner.start(
                command,
                on_output=lambda line: self.root.after(
                    0, self._handle_process_output, line
                ),
                on_complete=lambda exit_code: self.root.after(
                    0, self._handle_process_complete, batch_id, exit_code
                ),
                extra_env={
                    "SQLITE_DB_PATH": str(self.settings.sqlite_gui_db_path),
                },
            )
            self._schedule_progress_poll()
        except (OSError, RuntimeError) as exc:
            self._set_process_running(False)
            messagebox.showerror("Ejecucion", str(exc))


    def _begin_run_monitor(self, batch_id: int, command: list[str], account_ids) -> None:
        """Log header (what runs, settings, ETA) and start the live status bar."""

        self._last_logged_account = ""
        self._run_notice = ""
        self.run_monitor = None
        names = ""
        if account_ids:
            marks = ",".join("?" for _ in account_ids)
            rows = self.connection.execute(
                f"SELECT username FROM accounts WHERE id IN ({marks}) ORDER BY id", sorted(account_ids)
            ).fetchall()
            names = ", ".join(str(r[0]) for r in rows)
        what = f"Ejecutando {names} del batch {batch_id}" if account_ids else f"Ejecutando batch {batch_id}"
        self._write_console(f"{what}: {' '.join(command)}\n")
        try:
            run_settings = load_run_settings(self.connection, self.settings)
            monitor = RunMonitor(self.connection, batch_id, run_settings, account_ids=account_ids)
        except Exception:  # noqa: BLE001 - the run must start even if the estimate fails
            return
        self._write_console("Configuración:\n")
        self._write_console("".join(f"{line}\n" for line in run_config_lines(run_settings)), stamp=False)
        self._write_console(f"Tiempo estimado: {format_duration(monitor.estimate_seconds())} (orientativo)\n")
        self._progress_colors = None
        self.run_monitor = monitor


    def _log_eta_update(self) -> None:
        monitor = getattr(self, "run_monitor", None)
        if monitor is not None:
            self._write_console(
                f"Tiempo estimado actualizado: {format_duration(monitor.estimate_seconds())}\n"
            )


    def _handle_process_output(self, line: str) -> None:
        result_match = _URL_RESULT_RE.search(line)
        if result_match:
            self._handle_url_result(result_match)  # status bar only; the log does not repeat it
            return
        stop_match = _RUN_STOP_RE.search(line)
        if stop_match:
            self._handle_run_stop(int(stop_match.group("count")))
            return
        bot_match = _BOT_STATUS_RE.search(line)
        if bot_match:
            # The bot stopped answering: the run waits (no more URLs are sent).
            stalled = bot_match.group("state") == "STALLED"
            message = t("run.bot_stalled") if stalled else t("run.bot_resumed")
            self._set_status_tone(STATUS_TONE_BUSY if stalled else STATUS_TONE_IDLE)
            self._run_notice = message if stalled else ""
            self._set_status(message)
            self._write_console(message + "\n")
            _log_eta_update(self)
            return
        http_match = _HTTP_STATUS_RE.search(line)
        if http_match:
            message = t("run.http_status", text=http_match.group("text").strip())
            self._set_status_tone(STATUS_TONE_BUSY)
            self._run_notice = message
            self._set_status(message)
            self._write_console(message + "\n")
            _log_eta_update(self)
            return
        monitor = getattr(self, "run_monitor", None)
        account_match = _ACCOUNT_PROGRESS_RE.search(line)
        if account_match:
            self.account_progress_var.set(
                f"Cuentas: {account_match.group('percentage')}% "
                f"({account_match.group('current')}/{account_match.group('total')})"
            )
            name = line.split("Processing account:", 1)[-1].strip()
            if monitor is not None:
                monitor.set_current(name)
                self._run_notice = ""
            if name != getattr(self, "_last_logged_account", ""):  # the CLI prints it twice
                self._last_logged_account = name
                self._write_console(
                    f"Cuenta {account_match.group('current')}/{account_match.group('total')}: @{name}\n"
                )
            return

        item_match = _ITEM_PROGRESS_RE.search(line)
        if item_match:
            item_status = (
                f"Items {item_match.group('username')}: "
                f"{item_match.group('percentage')}% "
                f"({item_match.group('current')}/{item_match.group('total')})"
            )
            self.item_progress_var.set(item_status)
            if monitor is not None:
                monitor.set_current(item_match.group("username").strip())
                self._apply_run_snapshot()
            else:
                self._set_status(item_status)
            return  # the status bar shows it; the log does not repeat it
        if _RUN_NOISE_RE.match(line):
            return
        self._write_console(line)


    def _handle_process_complete(self, batch_id: int, exit_code: int) -> None:
        self._stop_progress_poll()
        account_run = self.account_run_ids is not None
        self.account_run_ids = None
        monitor = getattr(self, "run_monitor", None)
        if monitor is not None:
            try:
                for summary_line in monitor.final_summary():
                    self._write_console(summary_line + "\n")
            except Exception:  # noqa: BLE001 - summary is informative only
                pass
        self._end_run_monitor()
        if self.cancel_requested:
            mark_batch_interrupted(self.connection, batch_id)
        self._finish_bot_complete()  # feat-gui-37: no-op unless «Completar por bot» ran
        self._finish_http_run()  # feat-run-45: no-op unless an HTTP-only run ran
        self._refresh_runtime_progress()
        self._reload_catalog()
        self.batch_ready_for_rename = (
            not self.last_run_was_dry_run
            and not self.cancel_requested
            and is_batch_ready_for_rename(self.connection, batch_id)
        )
        cancelled = self.cancel_requested
        self.cancel_requested = False
        self.active_process_kind = None
        self._set_process_running(False)
        if not cancelled and exit_code == 0 and not self.last_run_was_dry_run:
            self._auto_publish_after_run([batch_id])
        if account_run:
            text = getattr(self, "_bot_complete_summary", "") or t(
                "acct.run.stopped" if cancelled else "acct.run.done", batch=batch_id
            )
            self._bot_complete_summary = ""
            self._set_status(text)
            self._write_console(text + "\n")
        elif cancelled and self.paused_batch_id == batch_id:
            self.pause_button.configure(state="normal")
            self._set_pause_button_mode(True)
            self._set_status(f"Lote {batch_id} en pausa")
            self._write_console(
                f"Lote {batch_id} en pausa (PARTIAL). Pulsa Reanudar o Run para continuar.\n"
            )
        elif cancelled:
            self.paused_batch_id = None
            self._set_status(f"Lote {batch_id} interrumpido; queda pendiente")
            self._write_console(
                f"Lote {batch_id} detenido. SQLite conserva el trabajo y el batch "
                "queda en estado PARTIAL para poder reanudarlo.\n"
            )
        elif exit_code == 0:
            self.account_progress_var.set("Cuentas: 100%")
            self.item_progress_var.set("Items: 100%")
            if self.batch_ready_for_rename:
                self._set_status(
                    f"Lote {batch_id} listo para renombrar o finalizar"
                )
                self._write_console(
                    f"Lote {batch_id} finalizado correctamente. "
                    "Estado POR RENOMBRAR: usa Renombrar o Finalizar sin renombrar.\n"
                )
            else:
                self._set_status(f"Lote {batch_id} finalizado correctamente")
                self._write_console(f"Lote {batch_id} finalizado correctamente.\n")
        else:
            self._set_status(f"Lote {batch_id} finalizado con codigo {exit_code}")
            self._write_console(
                f"Lote {batch_id} finalizado con codigo de salida {exit_code}.\n"
            )
        self._update_pending_button_label()
        if not account_run and not self.last_run_was_dry_run:
            self._scan_mode_on_run_finished(batch_id, completed=not cancelled)  # feat-gui-52
        _play_completion_sound(self.root)


    def _cancel_process(self) -> None:
        rename_cancel = getattr(self, "_rename_cancel", None)
        if rename_cancel is not None and self.active_process_kind == "rename":
            rename_cancel.set()  # the integrated renamer stops before the next account
            self._set_status("Deteniendo renombrado (termina la cuenta en curso)...")
            self._write_console("Detencion solicitada: el renombrado parara antes de la siguiente cuenta.\n")
            return
        if self.process_runner.cancel():
            self.cancel_requested = self.active_process_kind == "batch"
            self._set_status("Deteniendo proceso...")
            self._write_console("Detencion solicitada.\n")

    def _set_pause_button_mode(self, resume: bool) -> None:
        self.pause_button.configure(image=self.icons.get("play" if resume else "pause"))
        tip = getattr(self.pause_button, "tooltip", None)
        if tip is not None:
            tip.text = t("tooltip.resume" if resume else "tooltip.pause")
        self._sync_run_pause_buttons()

    def _sync_run_pause_buttons(self) -> None:
        """Show one button in the Run cell: Run when idle, Pause/Resume otherwise."""
        runner = getattr(self, "process_runner", None)
        running_batch = bool(
            runner is not None
            and runner.is_running()
            and getattr(self, "active_process_kind", None) == "batch"
        )
        show_pause = running_batch or getattr(self, "paused_batch_id", None) is not None
        if not hasattr(self.pause_button, "grid_remove"):  # fakes in unit tests
            return
        if show_pause:
            self.execute_button.grid_remove()
            self.pause_button.grid()
        else:
            self.pause_button.grid_remove()
            self.execute_button.grid()

    def _pause_single_batch(self) -> None:
        """Pause a batch run: stop the process, keep it resumable."""
        if self.process_runner.cancel():
            self.paused_batch_id = self.active_batch_id
            self.cancel_requested = True
            self._set_status("Pausando lote...")
            self._write_console(
                "Pausa solicitada: el proceso se detiene y el lote queda PARTIAL; "
                "pulsa Reanudar para continuar.\n"
            )

    def _resume_single_batch(self) -> None:
        batch_id = self.paused_batch_id
        self.paused_batch_id = None
        self._set_pause_button_mode(False)
        if batch_id is not None:
            self._start_batch(batch_id)

    def _restart_batch(self) -> None:
        """Reset the current batch to PENDING and run it again from scratch."""

        if self.process_runner.is_running():
            messagebox.showwarning(
                t("warning"), t("batch.restart.running"), parent=self.root
            )
            return
        batch_id = self.paused_batch_id or self.active_batch_id
        row = (
            self.connection.execute(
                "SELECT status FROM input_batches WHERE id = ?", (batch_id,)
            ).fetchone()
            if batch_id is not None
            else None
        )
        if row is None or str(row["status"]) == "DRAFT":
            messagebox.showwarning(
                t("warning"), t("batch.restart.none"), parent=self.root
            )
            return
        if not messagebox.askyesno(
            t("batch.restart.title"), t("batch.restart.confirm"), parent=self.root
        ):
            return
        try:
            result = restart_batch(self.connection, batch_id)
        except ValueError as exc:
            messagebox.showerror(t("batch.restart.title"), str(exc), parent=self.root)
            return
        self.paused_batch_id = None
        self._set_pause_button_mode(False)
        self._set_status_tone(STATUS_TONE_IDLE)
        self._write_console(
            f"Lote {batch_id} reiniciado: {result.urls_reset} URLs y "
            f"{result.accounts_reset} cuentas en PENDING "
            f"({result.download_records_discarded} registros de descarga descartados; "
            "los archivos del disco no se tocan).\n"
        )
        self._start_batch(batch_id)

    def _toggle_pause_resume(self) -> None:
        if self.paused_batch_id is not None and not self.process_runner.is_running():
            self._resume_single_batch()
        elif self.process_runner.is_running() and self.active_process_kind == "batch":
            self._pause_single_batch()
        else:
            messagebox.showwarning(
                t("warning"),
                "No hay lote en ejecución ni pausado",
                parent=self.root,
            )
