from __future__ import annotations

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
    catalog_focus_username,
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


class MenubarMixin:
    """Mixin: application menubar."""

    def _build_menubar(self) -> None:
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label=t("menu.file.new"), command=self._start_new_batch)
        file_menu.add_command(label=t("menu.file.save"), command=self._save_batch)
        file_menu.add_command(
            label=t("menu.file.open_batches"), command=self._open_pending_batches
        )
        file_menu.add_separator()
        file_menu.add_command(label=t("chrome.import_menu"), command=self._chrome_scan_import)
        file_menu.add_separator()
        file_menu.add_command(label=t("menu.file.exit"), command=self.root.destroy)
        menubar.add_cascade(label=t("menu.file"), menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=False)
        edit_menu.add_command(label=t("menu.edit.paste_add"), command=self._paste_and_upsert)
        edit_menu.add_command(label=t("menu.edit.add_update"), command=self._upsert_account)
        edit_menu.add_command(label=t("menu.edit.paste"), command=self._paste_urls)
        edit_menu.add_command(label=t("menu.edit.normalize"), command=self._normalize_urls)
        edit_menu.add_command(label=t("menu.edit.clear_editor"), command=self._clear_editor)
        edit_menu.add_separator()
        edit_menu.add_command(label=t("menu.edit.delete"), command=self._delete_selected)
        edit_menu.add_command(label=t("menu.edit.delete_all"), command=self._delete_all_accounts)
        menubar.add_cascade(label=t("menu.edit"), menu=edit_menu)

        view_menu = tk.Menu(menubar, tearoff=False)
        view_menu.add_command(label=t("menu.view.log"), command=self.log_window.toggle)
        view_menu.add_command(
            label=t("menu.view.media_viewer"), command=self._open_media_viewer
        )
        view_menu.add_separator()
        view_menu.add_command(
            label=t("menu.view.catalog_list"),
            command=lambda: self._set_catalog_view("list"),
        )
        view_menu.add_command(
            label=t("menu.view.catalog_tree"),
            command=lambda: self._set_catalog_view("tree"),
        )
        view_menu.add_separator()
        self.show_library_var = tk.BooleanVar(value=self.catalog_service.include_archived)
        view_menu.add_checkbutton(
            label=t("menu.view.full_library"),
            variable=self.show_library_var,
            command=self._toggle_full_library,
        )
        menubar.add_cascade(label=t("menu.view"), menu=view_menu)

        batch_menu = tk.Menu(menubar, tearoff=False)
        # Run / follow up / sub-menus (rename, exchange): see docs/manual-usuario.md.
        batch_menu.add_command(label=t("menu.batch.execute"), command=self._execute)
        batch_menu.add_command(label=t("menu.batch.http"), command=self._run_batch_by_http)
        batch_menu.add_command(label=t("menu.batch.stop"), command=self._cancel_process)
        batch_menu.add_command(label=t("menu.batch.pause"), command=self._toggle_pause_resume)
        batch_menu.add_command(label=t("menu.batch.restart"), command=self._restart_batch)
        batch_menu.add_separator()
        batch_menu.add_command(label=t("menu.batch.stories"), command=self._open_stories_inbox)
        batch_menu.add_command(
            label=t("menu.batch.report"), command=self._open_current_execution_report
        )
        batch_menu.add_separator()
        rename_menu = tk.Menu(batch_menu, tearoff=False)
        rename_menu.add_command(label=t("menu.batch.rename"), command=self._rename_manual_files)
        rename_menu.add_command(
            label=t("menu.batch.rename_selective"), command=self._open_selective_rename
        )
        rename_menu.add_command(label=t("pending.menu"), command=self._move_pending_renamed)
        rename_menu.add_separator()
        rename_menu.add_command(
            label=t("menu.batch.rename_manual"), command=self._show_manual_rename_command
        )
        batch_menu.add_cascade(label=t("menu.batch.sub.rename"), menu=rename_menu)
        exchange_menu = tk.Menu(batch_menu, tearoff=False)
        exchange_menu.add_command(label=t("menu.batch.pull"), command=self._open_pull_dialog)
        exchange_menu.add_command(label=t("menu.batch.publish"), command=self._open_publish_dialog)
        exchange_menu.add_command(label=t("menu.batch.discards"), command=self._open_discards_dialog)
        exchange_menu.add_command(label=t("menu.batch.scan_state"), command=self._open_scan_state_dialog)
        exchange_menu.add_separator()
        exchange_menu.add_command(label=t("staging.menu"), command=self._open_staging_panel)
        batch_menu.add_cascade(label=t("menu.batch.sub.exchange"), menu=exchange_menu)
        menubar.add_cascade(label=t("menu.batch"), menu=batch_menu)

        catalog_menu = tk.Menu(menubar, tearoff=False)
        # Selected account: look / marks / state; then the deleted-on-Instagram family.
        catalog_menu.add_command(label=t("menu.catalog.open"), command=self._open_catalog_account)
        catalog_menu.add_command(label=t("card.menu"), command=self._catalog_edit_card)
        catalog_menu.add_separator()
        catalog_menu.add_command(
            label=t("menu.catalog.favorite"),
            command=lambda: self._set_catalog_account_favorite(True),
        )
        catalog_menu.add_command(
            label=t("menu.catalog.unfavorite"),
            command=lambda: self._set_catalog_account_favorite(False),
        )
        catalog_menu.add_separator()
        catalog_menu.add_command(
            label=t("menu.catalog.enable"), command=self._enable_catalog_account
        )
        catalog_menu.add_command(
            label=t("menu.catalog.inactive"), command=self._set_catalog_account_inactive
        )
        catalog_menu.add_command(
            label=t("menu.catalog.delete"), command=self._disable_catalog_account
        )
        catalog_menu.add_separator()
        deleted_menu = tk.Menu(catalog_menu, tearoff=False)
        deleted_menu.add_command(label=t("life.mark_deleted"), command=self._catalog_mark_deleted)
        deleted_menu.add_command(label=t("life.mark_many"), command=self._catalog_mark_many_deleted)
        deleted_menu.add_command(label=t("life.restore"), command=self._catalog_restore_deleted)
        deleted_menu.add_separator()
        deleted_menu.add_command(label=t("life.suggest"), command=self._catalog_suggest_deleted)
        deleted_menu.add_command(label=t("life.align"), command=self._catalog_align_statuses)
        catalog_menu.add_cascade(label=t("menu.catalog.sub.deleted"), menu=deleted_menu)
        catalog_menu.add_command(label=t("rename.menu"), command=self._catalog_username_changed)
        menubar.add_cascade(label=t("menu.catalog"), menu=catalog_menu)

        scan_menu = tk.Menu(menubar, tearoff=False)
        sync_menu = tk.Menu(scan_menu, tearoff=False)
        sync_menu.add_command(label=t("scan.quick"), command=self._sync_quick)
        sync_menu.add_command(label=t("scan.category"), command=self._sync_category)
        sync_menu.add_command(label=t("scan.account"), command=self._sync_account)
        sync_menu.add_command(label=t("scan.deep"), command=self._sync_deep)
        sync_menu.add_separator()
        sync_menu.add_command(label=t("scan.findings_menu"), command=self._open_scan_findings)
        scan_menu.add_cascade(label=t("scan.menu"), menu=sync_menu)
        scan_menu.add_separator()
        scan_menu.add_command(label=t("chrome.menu"), command=self._chrome_scan_prepare)
        scan_menu.add_command(
            label=t("chrome.menu_favorites"), command=lambda: self._chrome_scan_prepare(favorites=True)
        )
        scan_menu.add_command(label=t("chrome.saved_menu"), command=self._chrome_scan_saved)
        scan_menu.add_command(label=t("sch.menu"), command=self._schedule_open)
        scan_menu.add_separator()
        scan_menu.add_command(label=t("feed.menu"), command=self._chrome_feed_open)
        scan_menu.add_command(label=t("fr.menu"), command=self._chrome_feed_report_open)
        scan_menu.add_command(label=t("cand.menu"), command=self._chrome_candidates_open)
        menubar.add_cascade(label=t("menu.scan"), menu=scan_menu)

        library_menu = tk.Menu(menubar, tearoff=False)
        library_menu.add_command(label=t("menu.catalog.audit"), command=self._open_library_audit)
        library_menu.add_command(label=t("acs.review"), command=self._review_account_status)
        library_menu.add_command(label=t("index.menu"), command=self._verify_account_index)
        library_menu.add_separator()
        library_menu.add_command(label=t("owners.menu"), command=self._open_owner_groups)
        library_menu.add_command(label=t("leftover.menu"), command=self._catalog_remove_leftover)
        library_menu.add_separator()
        library_menu.add_command(label=t("menu.catalog.import"), command=self._open_library_import)
        library_menu.add_command(label=t("menu.catalog.ops"), command=self._open_fsops_history)
        library_menu.add_command(label=t("trash.open"), command=self._open_trash_dialog)
        menubar.add_cascade(label=t("menu.library"), menu=library_menu)

        settings_menu = tk.Menu(menubar, tearoff=False)
        settings_menu.add_command(
            label=t("menu.settings.open"), command=self._open_settings
        )
        menubar.add_cascade(label=t("menu.settings"), menu=settings_menu)

        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(
            label=t("menu.help.about"),
            command=lambda: messagebox.showinfo(
                t("menu.help.about"), t("app.about", version=__version__)
            ),
        )
        menubar.add_cascade(label=t("menu.help"), menu=help_menu)
        self.root.config(menu=menubar)

