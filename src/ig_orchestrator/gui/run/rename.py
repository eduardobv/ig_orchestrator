from __future__ import annotations

from datetime import date
from pathlib import Path
from sqlite3 import IntegrityError
import tkinter as tk
from tkinter import font as tkfont
from tkinter import colorchooser, filedialog, messagebox, ttk

from ig_orchestrator import __version__
from ig_orchestrator.renaming.settings import INTEGRATED, read_engine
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
from ig_orchestrator.gui.batch_resume_service import (
    AccountRuntimeProgress,
    ProblemUrlKind,
    activate_draft_batch,
    complete_account_manually,
    delete_draft_batch,
    fail_account_manually,
    finish_batch,
    get_account_runtime_progress,
    is_batch_ready_for_rename,
    list_account_problem_urls,
    list_renamed_usernames,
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
from ig_orchestrator.gui.process_runner import (
    MANUAL_RENAME_SCRIPT,
    NewAccountRenameParameters,
    build_manual_rename_command,
    build_run_continue_command,
    format_manual_rename_command_preview,
)
from ig_orchestrator.gui.rename_folder_status import (
    decide_rename_completion,
    list_unmoved_account_folders,
    rename_status_tone,
)
from ig_orchestrator.gui.theme import (
    STATUS_TONE_BUSY,
    STATUS_TONE_ERROR,
)
from ig_orchestrator.gui.shared.helpers import (
    _ACCOUNT_PROGRESS_RE,
    _BATCH_COLUMNS,
    _CATALOG_COLORS,
    _ITEM_PROGRESS_RE,
    _account_display_status,
    _batch_column_samples,
    _batch_mode_details,
    _catalog_entry_colors,
    _draft_signature,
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
    bind_escape_close,
    catalog_focus_username,
    center_modal_on_parent,
    filter_batch_accounts,
    stories_cell_text,
)
from ig_orchestrator.gui.text_edit import (
    bind_edit_context_menu,
    first_clipboard_line,
    read_clipboard,
)
from ig_orchestrator.gui.theme import Tooltip, compact_icon_button, icon_button
from ig_orchestrator.gui.treeview_sort import bind_treeview_sort
from ig_orchestrator.input.batch_creation_service import DuplicateBatchNameError
from ig_orchestrator.models import AccountHistoryStatus
from ig_orchestrator.orchestration.processing_policy import (
    read_stories_first_enabled,
    write_stories_first_enabled,
)


class RenameMixin:
    """Mixin: manual rename command and leftover folders."""

    def _resolve_manual_rename_context(
        self,
    ) -> tuple[str, tuple[NewAccountRenameParameters, ...], list[str]]:
        """Return start date, new-account args and optional warning notes."""

        notes: list[str] = []
        start_now_date = self.default_date_var.get().strip()
        accounts = self.accounts
        batch_id = self.active_batch_id or self.saved_batch_id
        if batch_id is not None:
            try:
                persisted_draft = load_batch_draft(self.connection, batch_id)
            except ValueError as exc:
                notes.append(f"No se pudo releer el lote {batch_id} desde SQLite: {exc}")
            else:
                if persisted_draft.default_start_now_date.strip():
                    start_now_date = persisted_draft.default_start_now_date.strip()
                accounts = persisted_draft.accounts
                notes.append(f"Parámetros tomados del lote id={batch_id} en SQLite.")
        else:
            notes.append(
                "Sin lote persistido: se usan la fecha global y las cuentas "
                "del borrador en pantalla."
            )

        try:
            parsed_date = date.fromisoformat(start_now_date)
        except ValueError:
            parsed_date = None
        if parsed_date is None or parsed_date.isoformat() != start_now_date:
            notes.append(
                f"Aviso: Start date «{start_now_date or '(vacío)'}» no es YYYY-MM-DD."
            )
        if not MANUAL_RENAME_SCRIPT.is_file():
            notes.append(
                f"Aviso: no se encontró el script en {MANUAL_RENAME_SCRIPT}."
            )

        new_accounts = _new_account_rename_parameters(accounts)
        return start_now_date, new_accounts, notes


    def _show_manual_rename_command(self) -> None:
        """Show the exact rename script invocation without executing it."""

        start_now_date, new_accounts, notes = self._resolve_manual_rename_context()
        preview = format_manual_rename_command_preview(
            start_now_date,
            new_accounts=new_accounts,
        )
        if notes:
            preview = "Notas:\n" + "\n".join(f"- {note}" for note in notes) + "\n\n" + preview

        dialog = tk.Toplevel(self.root)
        dialog.title("Comando de renombrado manual")
        dialog.geometry("820x480")
        dialog.minsize(560, 320)
        dialog.transient(self.root)
        dialog.columnconfigure(0, weight=1)
        dialog.rowconfigure(1, weight=1)

        ttk.Label(
            dialog,
            text=(
                "Este diálogo no ejecuta el renombrador: solo muestra el comando "
                "con todos sus parámetros para copiarlo y lanzarlo a mano."
            ),
            wraplength=780,
            padding=(12, 10, 12, 4),
        ).grid(row=0, column=0, sticky="ew")

        text = tk.Text(dialog, wrap="word", height=18)
        text.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 6))
        scroll = ttk.Scrollbar(
            dialog,
            orient=tk.VERTICAL,
            command=text.yview,
            style="Visible.Vertical.TScrollbar",
        )
        scroll.grid(row=1, column=1, sticky="ns", pady=(0, 6))
        text.configure(yscrollcommand=scroll.set)
        text.insert("1.0", preview)
        text.configure(state="disabled")

        def copy_command() -> None:
            # Prefer the shell-ready first command line when present.
            body = preview
            marker = "Comando listo para pegar (PowerShell / cmd):\n"
            if marker in body:
                after = body.split(marker, 1)[1]
                shell_line = after.splitlines()[0] if after else body
            else:
                shell_line = body
            dialog.clipboard_clear()
            dialog.clipboard_append(shell_line)
            dialog.update_idletasks()
            self._set_status("Comando de renombrado copiado al portapapeles")

        actions = ttk.Frame(dialog, padding=10)
        actions.grid(row=2, column=0, columnspan=2, sticky="ew")
        ttk.Button(actions, text="Cerrar", command=dialog.destroy).pack(side=tk.LEFT)
        ttk.Button(actions, text="Copiar comando", command=copy_command).pack(
            side=tk.RIGHT
        )
        center_modal_on_parent(dialog, self.root, self.root.state() == "zoomed")
        bind_escape_close(dialog, on_close=dialog.destroy)
        dialog.focus_set()


    def _rename_manual_files(self) -> None:
        if self._history_guard("renombrar"):
            return
        if self.process_runner.is_running() or not self.batch_ready_for_rename:
            return
        if self._offer_pull_before_rename():
            return

        if self.active_batch_id is None:
            messagebox.showerror("Renombrar", "No hay un batch activo para renombrar.")
            self._set_status_tone(STATUS_TONE_ERROR)
            return
        try:
            persisted_draft = load_batch_draft(
                self.connection,
                self.active_batch_id,
            )
        except ValueError as exc:
            messagebox.showerror("Renombrar", str(exc))
            self._set_status_tone(STATUS_TONE_ERROR)
            return
        self.default_date_var.set(persisted_draft.default_start_now_date)
        # feat-run-40: accounts already renamed on their own do not count again.
        already_renamed = list_renamed_usernames(self.connection, self.active_batch_id)
        self.rename_new_accounts = _new_account_rename_parameters(
            [a for a in persisted_draft.accounts if a.username.casefold() not in already_renamed]
        )

        start_now_date = self.default_date_var.get().strip()
        try:
            parsed_date = date.fromisoformat(start_now_date)
        except ValueError:
            parsed_date = None
        if parsed_date is None or parsed_date.isoformat() != start_now_date:
            messagebox.showerror(
                "Renombrar",
                "Start date debe tener formato YYYY-MM-DD antes de renombrar.",
            )
            self._set_status_tone(STATUS_TONE_ERROR)
            return
        batch_id = self.active_batch_id
        draft_names = {a.username.casefold() for a in persisted_draft.accounts}

        def proceed(plan) -> None:
            self._run_batch_rename(start_now_date, draft_names, already_renamed, plan)

        # feat-uc2-33: quarantined folders leave the Telegram folder before anything is renamed.
        self._prepare_quarantine_rename(batch_id, proceed)


    def _run_batch_rename(self, start_now_date: str, draft_names: set, already_renamed: set, plan) -> None:
        skipped = set(already_renamed) | set(plan.skip_usernames)
        self.rename_new_accounts = tuple(
            a for a in self.rename_new_accounts if a.username.casefold() not in skipped
        )
        if plan.skip_usernames and draft_names <= skipped and not list_unmoved_account_folders(
            self.settings.working_folder
        ):
            self._release_after_rename(plan)
            self._handle_rename_complete(0)  # everything left was quarantined: nothing to rename
            return
        if read_engine(self.connection) == INTEGRATED:
            self._start_integrated_rename(
                start_now_date,
                self.rename_new_accounts,
                skip_usernames=tuple(sorted(skipped)),
                quarantine_plan=plan,
            )
            return
        self._legacy_quarantine_plan = plan
        if not MANUAL_RENAME_SCRIPT.is_file():
            error = f"No se encontro el script de renombrado: {MANUAL_RENAME_SCRIPT}"
            self._write_console(error + "\n")
            self._set_status("No se pudo iniciar el renombrado")
            self._set_status_tone(STATUS_TONE_ERROR)
            messagebox.showerror("Renombrar", error)
            return

        command = build_manual_rename_command(
            start_now_date,
            new_accounts=self.rename_new_accounts,
        )
        self._write_console(
            f"Iniciando renombrado con Start date {start_now_date}: "
            f"{' '.join(command)}\n"
        )
        self.active_process_kind = "rename"
        self._set_process_running(True)
        self._set_status("Renombrando archivos...")
        self._set_status_tone(STATUS_TONE_BUSY)
        try:
            self.process_runner.start(
                command,
                on_output=lambda line: self.root.after(0, self._write_console, line),
                on_complete=lambda exit_code: self.root.after(
                    0, self._handle_rename_complete, exit_code
                ),
            )
        except (OSError, RuntimeError) as exc:
            self._set_process_running(False)
            self._set_status("No se pudo iniciar el renombrado")
            self._set_status_tone(STATUS_TONE_ERROR)
            self._write_console(f"No se pudo iniciar el renombrado: {exc}\n")
            messagebox.showerror("Renombrar", str(exc))


    def _handle_rename_complete(self, exit_code: int) -> None:
        leftovers = list_unmoved_account_folders(self.settings.working_folder)
        decision = decide_rename_completion(
            exit_code=exit_code,
            leftover_folders=leftovers,
        )
        self.active_process_kind = None
        legacy_plan, self._legacy_quarantine_plan = getattr(self, "_legacy_quarantine_plan", None), None
        if legacy_plan is not None and exit_code == 0:
            self._release_after_rename(legacy_plan)
        if decision.mark_completed:
                try:
                    finish_batch(self.connection, self.active_batch_id)
                    self._write_console(
                        f"Batch {self.active_batch_id} marcado COMPLETED "
                        "tras renombrar.\n"
                    )
                except ValueError as exc:
                    self._write_console(
                        f"No se pudo marcar COMPLETED tras renombrar: {exc}\n"
                    )
        self.batch_ready_for_rename = decision.keep_rename_enabled
        self._set_process_running(False)
        if leftovers:
            names = ", ".join(path.name for path in leftovers)
            self._write_console(
                "Quedan carpetas sin mover en "
                f"{self.settings.working_folder}: {names}. "
                "Renombrar permanece activo (la llamada usa --move-renamed).\n"
            )
        if exit_code == 0 and not leftovers:
            self._update_pending_button_label()
            self._set_status("Renombrado finalizado correctamente")
            self._write_console("Renombrado finalizado correctamente.\n")
        elif leftovers:
            self._update_pending_button_label()
            self._set_status(
                f"Renombrado incompleto: {len(leftovers)} carpeta(s) pendiente(s)"
            )
        else:
            self._set_status(f"Renombrado finalizado con codigo {exit_code}")
            self._write_console(
                f"Renombrado finalizado con codigo de salida {exit_code}.\n"
            )
        self._set_status_tone(rename_status_tone(decision, exit_code=exit_code))

