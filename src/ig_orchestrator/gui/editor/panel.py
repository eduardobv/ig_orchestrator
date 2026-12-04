from __future__ import annotations

from datetime import date
from pathlib import Path
from sqlite3 import IntegrityError
import tkinter as tk
from tkinter import font as tkfont
from tkinter import colorchooser, filedialog, messagebox, ttk

from ig_orchestrator.gui.shared.owner_id_entry import attach_owner_id_validation, warn_invalid_owner_id
from ig_orchestrator.renaming.owner_id import owner_id_problem
from ig_orchestrator import __version__
from ig_orchestrator.db.downloaded_files_cleanup import purge_downloaded_files
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.gui.account_catalog_service import (
    AccountCatalogService,
    filter_catalog_entries,
    list_usernames_active_on_date,
)
from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
from ig_orchestrator.gui.draft.priority import (
    PRIORITY_HIGHEST,
    PRIORITY_NONE,
    assign_exclusive_priority,
    ordered_accounts_for_display,
)
from ig_orchestrator.gui.batch_draft_service import (
    BatchDraftValidationError,
    inspect_account_draft,
    normalize_url_lines,
    normalize_username,
    validate_username,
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
    batch_username_matches_filter,
    catalog_focus_username,
    filter_batch_accounts,
    stories_cell_text,
)
from ig_orchestrator.gui.editor.path_suggest import PathSuggestEntry
from ig_orchestrator.gui.editor.text_edit import (
    bind_edit_context_menu,
    first_clipboard_line,
    read_clipboard,
    with_trailing_newline,
)
from ig_orchestrator.gui.shared.easy_mode import tag_easy
from ig_orchestrator.gui.theme import Tooltip, compact_icon_button, icon_button
from ig_orchestrator.gui.treeview_sort import bind_treeview_sort
from ig_orchestrator.input.batch_creation_service import DuplicateBatchNameError
from ig_orchestrator.input.url_classifier import find_private_post_urls
from ig_orchestrator.models import AccountHistoryStatus
from ig_orchestrator.orchestration.processing_policy import (
    read_stories_first_enabled,
    write_stories_first_enabled,
)
from ig_orchestrator.gui.draft.merge import (
    find_account_index,
    merge_account_drafts,
    preview_merge,
)
from ig_orchestrator.gui.shared.username_entry import (
    attach_username_validation,
    is_allowed_username_input,
    warn_invalid_username,
)


class EditorPanelMixin:
    """Mixin: username, URLs, paste/normalize, upsert."""

    def _build_editor(self, parent: ttk.Frame) -> None:
        parent.rowconfigure(4, weight=1)
        parent.columnconfigure(2, weight=1)
        header = ttk.Frame(parent)
        header.grid(row=0, column=0, columnspan=4, sticky="ew")
        ttk.Label(header, text=t("label.editor")).pack(side=tk.LEFT)

        self.add_update_button = icon_button(
            parent,
            image=self.icons.get("plus"),
            command=self._upsert_account,
            tooltip=t("tooltip.add_update"),
        )
        tag_easy(self.add_update_button, "add_update")
        self.add_update_button.grid(row=1, column=0, sticky="n", padx=(0, 8), pady=(8, 0))
        ttk.Label(parent, text=t("label.username")).grid(
            row=1, column=1, sticky="w", pady=(8, 0)
        )
        username_row = ttk.Frame(parent)
        username_row.grid(row=1, column=2, columnspan=2, sticky="w", pady=(8, 0))
        self.username_combo = ttk.Combobox(
            username_row,
            textvariable=self.username_var,
            width=28,
            values=[entry.username for entry in self.catalog_entries],
        )
        self.username_combo.grid(row=0, column=0, sticky="w")
        attach_username_validation(self.username_combo, self.username_var)
        self.username_combo.bind(
            "<<ComboboxSelected>>", lambda _event: self._on_username_combo_selected()
        )
        bind_edit_context_menu(
            self.username_combo,
            # after_idle: a paste with extra spaces is cleaned by the validation first.
            after_change=lambda: self.root.after_idle(
                lambda: self._apply_username_identity(self.username_var.get())
            ),
        )
        for sequence in ("<Control-v>", "<Control-V>", "<<Paste>>"):
            self.username_combo.bind(
                sequence,
                lambda _event: self.root.after_idle(
                    lambda: self._apply_username_identity(self.username_var.get())
                ),
                add="+",
            )
        self.paste_username_button = compact_icon_button(
            username_row,
            image=self.icons.get_compact("clipboard-black"),
            command=self._paste_username,
            tooltip=t("tooltip.paste_username"),
        )
        self.paste_username_button.grid(row=0, column=1, sticky="e", padx=(4, 0))
        self.clear_username_button = ttk.Button(
            username_row,
            text="❌",
            width=3,
            command=self._clear_username,
        )
        self.copy_username_button = self._copy_icon_button(
            username_row, self.username_var, t("tooltip.copy_username")
        )
        self.copy_username_button.grid(row=0, column=2, sticky="e", padx=(4, 0))
        self.clear_username_button.grid(row=0, column=3, sticky="e", padx=(4, 0))
        Tooltip(self.clear_username_button, t("tooltip.clear_username"))
        ttk.Label(username_row, text=t("label.owner_id_short")).grid(
            row=0, column=4, sticky="e", padx=(12, 4)
        )
        self.owner_display_var = tk.StringVar(value="")
        # Read-only entry (not a label) so the id can be selected and copied.
        self.owner_display_entry = ttk.Entry(
            username_row,
            textvariable=self.owner_display_var,
            width=16,
            state="readonly",
        )
        self.owner_display_entry.grid(row=0, column=5, sticky="w")
        bind_edit_context_menu(self.owner_display_entry)
        self.username_var.trace_add("write", lambda *_: self._refresh_owner_display())
        self.owner_id_var.trace_add("write", lambda *_: self._refresh_owner_display())

        flags = ttk.Frame(parent)
        flags.grid(row=2, column=2, columnspan=2, sticky="w", pady=(8, 0))
        # tk.Checkbutton (not ttk): the label text toggles reliably on Windows.
        tag_easy(tk.Checkbutton(
            flags,
            text=t("label.stories"),
            variable=self.stories_var,
            command=self._update_indicators,
        ), "stories").pack(side=tk.LEFT)
        tag_easy(tk.Checkbutton(
            flags,
            text=t("label.new_account"),
            variable=self.new_account_var,
            command=self._on_new_account_toggle,
        ), "new_account").pack(side=tk.LEFT, padx=(12, 0))
        tag_easy(tk.Checkbutton(
            flags,
            text=t("label.update"),
            variable=self.catalog_update_var,
            command=self._on_catalog_update_toggle,
        ), "update").pack(side=tk.LEFT, padx=(12, 0))
        tag_easy(tk.Checkbutton(
            flags,
            text=t("label.renew"),
            variable=self.renew_var,
            command=self._on_renew_toggle,
        ), "renew").pack(side=tk.LEFT, padx=(12, 0))
        tag_easy(tk.Checkbutton(
            flags,
            text=t("label.priority"),
            variable=self.priority_var,
            command=self._update_indicators,
        ), "priority").pack(side=tk.LEFT, padx=(12, 0))

        self.new_account_frame = ttk.LabelFrame(
            parent,
            text=t("label.new_account_frame"),
            padding=6,
        )
        # Owner ID row with paste/clear buttons
        ttk.Label(self.new_account_frame, text=f"{t('label.owner_id')} *").grid(
            row=0, column=0, sticky="w"
        )
        owner_id_row = ttk.Frame(self.new_account_frame)
        owner_id_row.grid(row=0, column=1, columnspan=2, sticky="w", padx=(8, 0))
        owner_id_entry = ttk.Entry(owner_id_row, textvariable=self.owner_id_var, width=18)
        owner_id_entry.grid(row=0, column=0, sticky="w")
        bind_edit_context_menu(owner_id_entry)
        attach_owner_id_validation(owner_id_entry)
        paste_owner_id_btn = compact_icon_button(
            owner_id_row,
            image=self.icons.get_compact("clipboard-black"),
            command=self._paste_owner_id,
            tooltip=t("tooltip.paste_owner_id"),
        )
        paste_owner_id_btn.grid(row=0, column=1, sticky="w", padx=(4, 0))
        clear_owner_id_btn = ttk.Button(
            owner_id_row,
            text="❌",
            width=3,
            command=self._clear_owner_id,
        )
        self._copy_icon_button(
            owner_id_row, self.owner_id_var, t("tooltip.copy_owner_id")
        ).grid(row=0, column=2, sticky="w", padx=(4, 0))
        clear_owner_id_btn.grid(row=0, column=3, sticky="w", padx=(4, 0))
        Tooltip(clear_owner_id_btn, t("tooltip.clear_owner_id"))

        # Start Init Date row with paste/clear buttons
        self.start_init_date_label = ttk.Label(
            self.new_account_frame, text=f"{t('label.first_post_date')} *"
        )
        self.start_init_date_label.grid(row=1, column=0, sticky="w", pady=(6, 0))
        start_date_row = ttk.Frame(self.new_account_frame)
        start_date_row.grid(row=1, column=1, columnspan=2, sticky="w", padx=(8, 0), pady=(6, 0))
        self.start_init_date_entry = ttk.Entry(
            start_date_row, textvariable=self.start_init_date_var, width=14
        )
        self.start_init_date_entry.grid(row=0, column=0, sticky="w")
        bind_edit_context_menu(self.start_init_date_entry)
        self.paste_start_date_btn = compact_icon_button(
            start_date_row,
            image=self.icons.get_compact("clipboard-black"),
            command=self._paste_start_init_date,
            tooltip=t("tooltip.paste_first_post_date"),
        )
        self.paste_start_date_btn.grid(row=0, column=1, sticky="w", padx=(4, 0))
        self.clear_start_date_btn = ttk.Button(
            start_date_row,
            text="❌",
            width=3,
            command=self._clear_start_init_date,
        )
        self._copy_icon_button(
            start_date_row, self.start_init_date_var, t("tooltip.copy_first_post_date")
        ).grid(row=0, column=2, sticky="w", padx=(4, 0))
        self.clear_start_date_btn.grid(row=0, column=3, sticky="w", padx=(4, 0))
        Tooltip(self.clear_start_date_btn, t("tooltip.clear_first_post_date"))

        # Path row with paste/clear buttons
        self.path_label = ttk.Label(self.new_account_frame, text=f"{t('label.path')} *")
        self.path_label.grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.path_row = ttk.Frame(self.new_account_frame)
        self.path_row.grid(row=2, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=(6, 0))
        self.path_row.columnconfigure(0, weight=1)
        self.destination_path_combo = PathSuggestEntry(
            self.path_row,
            textvariable=self.destination_path_var,
            values=self.destination_paths,
            containers=self._destination_containers(),
            width=56,
        )
        self.destination_path_combo.grid(row=0, column=0, sticky="ew")
        bind_edit_context_menu(self.destination_path_combo.entry)
        paste_path_btn = compact_icon_button(
            self.path_row,
            image=self.icons.get_compact("clipboard-black"),
            command=self._paste_destination_path,
            tooltip=t("tooltip.paste_path"),
        )
        paste_path_btn.grid(row=0, column=1, sticky="w", padx=(4, 0))
        clear_path_btn = ttk.Button(
            self.path_row,
            text="❌",
            width=3,
            command=self._clear_destination_path,
        )
        self._copy_icon_button(
            self.path_row, self.destination_path_combo.variable, t("tooltip.copy_path")
        ).grid(row=0, column=2, sticky="w", padx=(4, 0))
        clear_path_btn.grid(row=0, column=3, sticky="w", padx=(4, 0))
        Tooltip(clear_path_btn, t("tooltip.clear_path"))
        self.new_account_frame.grid(
            row=3, column=1, columnspan=3, sticky="ew", pady=(8, 0)
        )
        self.new_account_frame.grid_remove()

        self.url_actions = ttk.Frame(parent)
        self.url_actions.grid(row=3, column=0, rowspan=2, sticky="n", padx=(0, 8), pady=(8, 0))
        self.paste_add_button = icon_button(
            self.url_actions,
            image=self.icons.get("clipboard-plus"),
            command=self._paste_and_upsert,
            tooltip=t("tooltip.paste_add"),
        )
        tag_easy(self.paste_add_button, "paste_add")
        self.paste_add_button.pack(side=tk.TOP, pady=1)
        tag_easy(icon_button(
            self.url_actions,
            image=self.icons.get("clipboard"),
            command=self._paste_urls,
            tooltip=t("tooltip.paste"),
        ), "paste").pack(side=tk.TOP, pady=1)
        self.normalize_button = icon_button(
            self.url_actions,
            image=self.icons.get("wand"),
            command=self._normalize_urls,
            tooltip=t("tooltip.normalize"),
        )
        tag_easy(self.normalize_button, "normalize")
        self.normalize_button.pack(side=tk.TOP, pady=1)
        tag_easy(icon_button(
            self.url_actions,
            image=self.icons.get("eraser"),
            command=self._clear_editor,
            tooltip=t("tooltip.clear_editor"),
        ), "clear_editor").pack(side=tk.TOP, pady=1)

        self.urls_text = tk.Text(parent, height=9, wrap="none", undo=True)
        self.urls_text.grid(
            row=4, column=2, sticky="nsew", pady=(8, 0)
        )
        urls_scroll = ttk.Scrollbar(
            parent,
            orient=tk.VERTICAL,
            command=self.urls_text.yview,
            style="Visible.Vertical.TScrollbar",
        )
        urls_scroll.grid(row=4, column=3, sticky="ns", pady=(8, 0))
        self.urls_text.configure(yscrollcommand=urls_scroll.set)
        self.urls_text.bind("<KeyRelease>", lambda _event: self._update_indicators())
        bind_edit_context_menu(
            self.urls_text,
            after_change=self._update_indicators,
            paste_newline=True,
        )
        ttk.Label(parent, textvariable=self.indicators_var).grid(
            row=5, column=2, columnspan=2, sticky="w", pady=(6, 0)
        )


    def _editor_username_identity(self, username: str) -> str:
        return normalize_username(username).casefold()


    def _reset_editor_account_flags(self) -> None:
        """Return Stories / New account / Update / Renew / Priority to the empty-editor state."""
        self.stories_var.set(False)
        self.new_account_var.set(False)
        self.catalog_update_var.set(False)
        self._set_renew(False)
        priority_var = getattr(self, "priority_var", None)
        if priority_var is not None:
            priority_var.set(False)
        self.owner_id_var.set("")
        self.start_init_date_var.set("")
        self.destination_path_var.set("")
        self._toggle_catalog_metadata_fields()


    def _apply_username_identity(self, username: str, *, hydrate: bool = False) -> None:
        """Bind editor flags to *username*. Reset them when the identity changes.

        ``hydrate=True`` is for loading a batch row: the caller sets the flags
        from that account afterwards.
        """
        identity = self._editor_username_identity(username)
        previous = getattr(self, "_editor_bound_username", "")
        self._editor_bound_username = identity
        if hydrate or previous == identity:
            return
        self._reset_editor_account_flags()


    def _on_username_combo_selected(self) -> None:
        self._apply_username_identity(self.username_var.get())
        self._apply_catalog_date()


    def _renew_on(self) -> bool:
        var = getattr(self, "renew_var", None)
        return bool(var.get()) if var is not None else False


    def _set_renew(self, value: bool) -> None:
        var = getattr(self, "renew_var", None)
        if var is not None:
            var.set(value)


    def _on_new_account_toggle(self) -> None:
        if self.new_account_var.get():
            self.catalog_update_var.set(False)
            self._set_renew(False)
        self._toggle_catalog_metadata_fields()


    def _on_catalog_update_toggle(self) -> None:
        if self.catalog_update_var.get():
            self.new_account_var.set(False)
            self._set_renew(False)
        self._toggle_catalog_metadata_fields()


    def _on_renew_toggle(self) -> None:
        if self._renew_on():
            self.new_account_var.set(False)
            self.catalog_update_var.set(False)
        self._toggle_catalog_metadata_fields()


    def _toggle_new_account_fields(self) -> None:
        self._toggle_catalog_metadata_fields()


    def _toggle_catalog_metadata_fields(self) -> None:
        if getattr(self, "new_account_frame", None) is None:
            return
        if self.new_account_var.get():
            self.new_account_frame.configure(text="Datos de cuenta nueva")
            self.start_init_date_label.grid()
            self.start_init_date_entry.grid()
            if hasattr(self, "paste_start_date_btn"):
                self.paste_start_date_btn.grid()
            if hasattr(self, "clear_start_date_btn"):
                self.clear_start_date_btn.grid()
            # Path back to row 2 for new account
            if hasattr(self, "path_label"):
                self.path_label.grid(row=2, column=0, sticky="w", pady=(6, 0))
            if hasattr(self, "path_row"):
                self.path_row.grid(row=2, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=(6, 0))
            self.new_account_frame.grid()
            return
        if self._renew_on():
            # Renew: only the First Post Date; owner id and path stay as the catalog has them.
            self.new_account_frame.configure(text=t("label.renew_frame"))
            self.start_init_date_label.grid()
            self.start_init_date_entry.grid()
            if hasattr(self, "paste_start_date_btn"):
                self.paste_start_date_btn.grid()
            if hasattr(self, "clear_start_date_btn"):
                self.clear_start_date_btn.grid()
            if hasattr(self, "path_label"):
                self.path_label.grid_remove()
            if hasattr(self, "path_row"):
                self.path_row.grid_remove()
            self.new_account_frame.grid()
            return
        if self.catalog_update_var.get():
            self.new_account_frame.configure(text="Datos de catálogo (Update)")
            self.start_init_date_label.grid_remove()
            self.start_init_date_entry.grid_remove()
            if hasattr(self, "paste_start_date_btn"):
                self.paste_start_date_btn.grid_remove()
            if hasattr(self, "clear_start_date_btn"):
                self.clear_start_date_btn.grid_remove()
            # Path moves to row 1 when updating (first_post_date is hidden)
            if hasattr(self, "path_label"):
                self.path_label.grid(row=1, column=0, sticky="w", pady=(6, 0))
            if hasattr(self, "path_row"):
                self.path_row.grid(row=1, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=(6, 0))
            self.new_account_frame.grid()
            return
        self.new_account_frame.grid_remove()


    def _editor_account(self) -> AccountDraft:
        urls = self.urls_text.get("1.0", tk.END).splitlines()
        is_new = self.new_account_var.get()
        is_renew = self._renew_on() and not is_new
        is_update = self.catalog_update_var.get() and not is_new and not is_renew
        priority_var = getattr(self, "priority_var", None)
        return AccountDraft(
            username=self.username_var.get(),
            download_stories=self.stories_var.get(),
            urls=urls,
            start_now_date=self.account_date_var.get(),
            is_new_account=is_new,
            is_catalog_update=is_update,
            is_renew=is_renew,
            owner_id=self.owner_id_var.get(),
            start_init_date=self.start_init_date_var.get(),
            destination_path=self.destination_path_var.get(),
            priority=PRIORITY_HIGHEST
            if priority_var is not None and priority_var.get()
            else PRIORITY_NONE,
        )


    def _upsert_account(self) -> None:
        if self._history_guard("agregar o actualizar cuentas"):
            return
        account = self._editor_account()
        try:
            validate_username(account.username)
        except BatchDraftValidationError as exc:
            messagebox.showerror("Validation", str(exc))
            return
        if self._block_private_urls(account):
            return
        resolved = self._resolve_editor_alias(account.username)
        if resolved is None:
            return
        if resolved != account.username.strip().lstrip("@"):
            self.username_var.set(resolved)
            account = self._editor_account()
        if not self._confirm_if_deleted(account.username):
            return
        if self._editor_quarantine_block(account):  # feat-uc2-33
            return
        try:
            draft = BatchDraft(
                batch_name=self.batch_name_var.get() or "validation",
                default_start_now_date=self.default_date_var.get(),
                accounts=[account],
            )
            from ig_orchestrator.gui.batch_draft_service import validate_batch_draft

            validated = validate_batch_draft(draft).accounts[0]
        except BatchDraftValidationError as exc:
            messagebox.showerror("Validation", str(exc))
            return

        stored = AccountDraft(
            username=validated.username,
            download_stories=validated.download_stories,
            urls=list(validated.urls),
            start_now_date=account.start_now_date.strip(),
            is_new_account=account.is_new_account,
            is_catalog_update=account.is_catalog_update,
            is_renew=account.is_renew,
            owner_id=account.owner_id.strip(),
            start_init_date=account.start_init_date.strip(),
            destination_path=account.destination_path.strip(),
            priority=account.priority,
        )
        # feat-gui-41: one row per account; a repeated username is merged or not added.
        repeated = find_account_index(
            self.accounts, stored.username, exclude=self.selected_index
        )
        if repeated is not None:
            if not self._confirm_account_merge(self.accounts[repeated], stored):
                return
            stored = merge_account_drafts(self.accounts[repeated], stored)
        try:
            save_catalog_metadata_to_history(stored, self.connection)
        except (BatchDraftValidationError, ValueError) as exc:
            messagebox.showerror("Catalogo", str(exc))
            return
        if repeated is not None:
            self.accounts[repeated] = stored
            if self.selected_index is not None:  # the edited row became the other account
                del self.accounts[self.selected_index]
                self.selected_index = None
        elif self.selected_index is None:
            self.accounts.append(stored)
        else:
            self.accounts[self.selected_index] = stored
        if stored.priority > 0:
            self.accounts = assign_exclusive_priority(
                self.accounts, stored.username, stored.priority
            )
        else:
            self.accounts = ordered_accounts_for_display(self.accounts)
        reveal_index = next(
            index
            for index, item in enumerate(self.accounts)
            if item.username.casefold() == stored.username.casefold()
        )
        if stored.is_new_account or stored.is_catalog_update or stored.is_renew:
            self.catalog_entries = self.catalog_service.list_entries()
            self.destination_paths = self.catalog_service.list_destination_paths()
            self.username_combo.configure(
                values=[entry.username for entry in self.catalog_entries]
            )
            self.destination_path_combo.set_values(
                self.destination_paths, self._destination_containers()
            )
        query = self.batch_filter_var.get() if getattr(self, "batch_filter_var", None) else ""
        if not batch_username_matches_filter(stored.username, query):
            self.batch_filter_var.set("")
        self._refresh_table()
        self._refresh_catalog()
        self._update_batch_context()
        self._clear_editor()
        self._reveal_batch_row(reveal_index)


    def _confirm_account_merge(
        self, existing: AccountDraft, incoming: AccountDraft
    ) -> bool:
        """Ask whether the repeated account's URLs / stories go into the existing row."""

        preview = preview_merge(existing, incoming)
        lines = [
            t(
                "acct.merge.exists",
                username=existing.username,
                count=preview.existing_urls,
            ),
            "",
            t(
                "acct.merge.urls",
                added=preview.added_urls,
                repeated=preview.repeated_urls,
            ),
        ]
        if preview.adds_stories:
            lines.append(t("acct.merge.stories"))
        lines.extend(["", t("acct.merge.ask")])
        return bool(messagebox.askyesno(t("acct.merge.title"), "\n".join(lines)))


    def _block_private_urls(self, account: AccountDraft) -> bool:
        """True (after warning) when the URLs include posts of a private account.

        The download bot cannot fetch those links, so the account is not added. The user
        may mark the catalog account as private so it is highlighted in the catalog.
        """

        private_urls = find_private_post_urls(account.urls)
        if not private_urls:
            return False
        shown = chr(10).join(private_urls[:5])
        if len(private_urls) > 5:
            shown += chr(10) + "…"
        username = account.username.strip().lstrip("@")
        text = t("private.urls_warning", count=len(private_urls), urls=shown)
        entry = self.catalog_service.find_entry(username) if username else None
        if entry is not None and not entry.is_private:
            if messagebox.askyesno(
                t("private.title"),
                text + chr(10) * 2 + t("private.ask_mark", username=entry.username),
                icon="warning",
            ):
                self.catalog_service.set_private(entry.username, private=True)
                self._reload_catalog()
            return True
        messagebox.showwarning(t("private.title"), text)
        return True


    def _destination_containers(self) -> list[str]:
        service = getattr(self, "catalog_service", None)
        return service.list_container_paths() if service is not None else []


    def _refresh_owner_display(self) -> None:
        """Show the Instagram owner id of the account in the editor next to its username."""

        var = getattr(self, "owner_display_var", None)
        if var is None:
            return
        owner_id = self.owner_id_var.get().strip()
        username = self.username_var.get().strip().lstrip("@")
        if not owner_id and username:
            entry = next(
                (e for e in self.catalog_entries if e.username.casefold() == username.casefold()),
                None,
            )
            owner_id = (entry.owner_id or "") if entry is not None else ""
        var.set(owner_id)


    def _history_guard(self, action: str) -> bool:
        """Return True and warn when the UI is in historical read-only mode."""
        if not getattr(self, "history_readonly", False):
            return False
        messagebox.showinfo(
            "Lote histórico",
            f"Este lote está en solo lectura.\n"
            f"No se puede {action}.\n\n"
            "Usa «Nuevo lote» para salir del histórico.",
        )
        return True


    def _clear_username(self) -> None:
        self.username_var.set("")
        self._apply_username_identity("")
        try:
            self.username_combo.focus_set()
        except (tk.TclError, AttributeError):
            pass


    def _paste_username(self) -> bool:
        text = read_clipboard(self.root)
        if text is None:
            return False
        pasted = first_clipboard_line(text)
        if not is_allowed_username_input(pasted):
            warn_invalid_username(self.root, pasted)  # never let a link into the field
            return False
        self.username_var.set(pasted)
        self._apply_username_identity(pasted)
        try:
            self.username_combo.icursor(tk.END)
            self.username_combo.focus_set()
        except (tk.TclError, AttributeError):
            pass
        return True


    def _clear_owner_id(self) -> None:
        self.owner_id_var.set("")

    def _copy_icon_button(self, parent, variable, tooltip: str):
        """Compact copy button next to a paste button: copies the field value."""

        def copy() -> None:
            value = str(variable.get()).strip()
            if not value:
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(value)

        return compact_icon_button(
            parent,
            image=self.icons.get_compact("copy-black"),
            command=copy,
            tooltip=tooltip,
        )

    def _paste_owner_id(self) -> bool:
        text = read_clipboard(self.root)
        if text is None:
            return False
        pasted = first_clipboard_line(text).strip()
        if owner_id_problem(pasted) is not None:
            warn_invalid_owner_id(self.root, pasted)  # never let a non-numeric value in
            return False
        self.owner_id_var.set(pasted)
        return True

    def _clear_start_init_date(self) -> None:
        self.start_init_date_var.set("")

    def _paste_start_init_date(self) -> bool:
        text = read_clipboard(self.root)
        if text is None:
            return False
        pasted = first_clipboard_line(text)
        self.start_init_date_var.set(pasted)
        return True

    def _clear_destination_path(self) -> None:
        self.destination_path_var.set("")

    def _paste_destination_path(self) -> bool:
        text = read_clipboard(self.root)
        if text is None:
            return False
        pasted = first_clipboard_line(text)
        self.destination_path_var.set(pasted)
        return True


    def _clear_editor(self) -> None:
        self.selected_index = None
        selection = self.tree.selection()
        if selection:
            self.tree.selection_remove(*selection)
        self.username_var.set("")
        self._editor_bound_username = ""
        self.account_date_var.set(date.today().isoformat())
        self.stories_var.set(False)
        self.new_account_var.set(False)
        self.catalog_update_var.set(False)
        self._set_renew(False)
        if getattr(self, "priority_var", None) is not None:
            self.priority_var.set(False)
        self.owner_id_var.set("")
        self.start_init_date_var.set("")
        self.destination_path_var.set("")
        self._toggle_catalog_metadata_fields()
        was_disabled = False
        try:
            was_disabled = str(self.urls_text.cget("state")) == "disabled"
        except (tk.TclError, AttributeError):
            was_disabled = False
        if was_disabled:
            self.urls_text.configure(state="normal")
        self.urls_text.delete("1.0", tk.END)
        if was_disabled or getattr(self, "history_readonly", False):
            self.urls_text.configure(state="disabled")
        self._update_indicators()


    def _focus_urls_end(self) -> None:
        """Keep the caret and viewport at the end of the URLs text."""
        self.urls_text.mark_set(tk.INSERT, tk.END)
        self.urls_text.see(tk.END)
        self.urls_text.focus_set()


    def _paste_urls(self) -> bool:
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            return False
        self.urls_text.insert(tk.INSERT, with_trailing_newline(text))
        self._focus_urls_end()
        self._update_indicators()
        return True


    def _paste_and_upsert(self) -> None:
        if self._paste_urls():
            self._upsert_account()


    def _normalize_urls(self) -> None:
        urls = normalize_url_lines(self.urls_text.get("1.0", tk.END).splitlines())
        self.urls_text.delete("1.0", tk.END)
        self.urls_text.insert("1.0", "\n".join(urls))
        self._focus_urls_end()
        self._update_indicators()


    def _update_indicators(self) -> None:
        account = self._editor_account()
        try:
            summary = inspect_account_draft(
                account,
                default_start_now_date=self.default_date_var.get(),
            )
        except BatchDraftValidationError as exc:
            self.indicators_var.set(str(exc))
            return
        types = ", ".join(summary.publication_types) or "-"
        private_count = len(find_private_post_urls(account.urls))
        private_text = f" | {t('private.indicator', count=private_count)}" if private_count else ""
        self.indicators_var.set(
            f"URLs: {summary.url_count} | duplicadas: {summary.duplicate_count} | "
            f"invalidas: {len(summary.invalid_urls)} | tipos: {types}{private_text}"
        )


    def _set_editor_editable(self, editable: bool) -> None:
        state = "normal" if editable else "disabled"
        username_combo = getattr(self, "username_combo", None)
        if username_combo is not None:
            try:
                username_combo.configure(state="normal" if editable else "disabled")
            except tk.TclError:
                pass
        urls_text = getattr(self, "urls_text", None)
        if urls_text is not None:
            try:
                urls_text.configure(state=state)
            except tk.TclError:
                pass

