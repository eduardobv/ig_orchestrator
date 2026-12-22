from __future__ import annotations

from datetime import date
from pathlib import Path
from sqlite3 import Connection, IntegrityError
import tkinter as tk
from tkinter import font as tkfont
from tkinter import colorchooser, filedialog, messagebox, ttk

from ig_orchestrator.gui.account_catalog_service import (
    AccountCatalogEntry,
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
from ig_orchestrator.gui.process_runner import (
    MANUAL_RENAME_SCRIPT,
    NewAccountRenameParameters,
    ProcessRunner,
    build_manual_rename_command,
    build_run_continue_command,
    format_manual_rename_command_preview,
)
from ig_orchestrator.gui.rename_folder_status import (
    decide_rename_completion,
    list_unmoved_account_folders,
)
from ig_orchestrator.settings import Settings
from ig_orchestrator.orchestration.processing_policy import (
    read_stories_first_enabled,
    write_stories_first_enabled,
)
from ig_orchestrator.input.batch_creation_service import DuplicateBatchNameError
from ig_orchestrator.models import AccountHistoryStatus
from ig_orchestrator import __version__
from ig_orchestrator.db.downloaded_files_cleanup import purge_downloaded_files
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.gui.catalog_colors import (
    load_catalog_colors,
    save_color,
)
from ig_orchestrator.gui.catalog_tree import build_catalog_tree
from ig_orchestrator.gui.i18n import current_language, load_language, t
from ig_orchestrator.gui.icons import IconSet
from ig_orchestrator.gui.log_window import LogWindow
from ig_orchestrator.gui.text_edit import (
    bind_edit_context_menu,
    first_clipboard_line,
    read_clipboard,
)
from ig_orchestrator.gui.theme import (
    Tooltip,
    apply_light_theme,
    compact_icon_button,
    icon_button,
)
from ig_orchestrator.gui.treeview_sort import bind_treeview_sort
from ig_orchestrator.gui.shared.helpers import (
    _ACCOUNT_PROGRESS_RE,
    _BATCH_COLUMNS,
    _CATALOG_COLORS,
    _ITEM_PROGRESS_RE,
    _account_display_status,
    _batch_column_samples,
    _batch_mode_details,
    _catalog_entry_colors,
    _catalog_width_chars,
    _draft_signature,
    _generate_default_batch_name,
    _gui_setting,
    _half_screen_geometry,
    _instagram_profile_url,
    _latest_executed_batch_name,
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
    center_modal_on_parent,
    filter_batch_accounts,
    stories_cell_text,
)


from ig_orchestrator.gui.batch_accounts.account_actions import AccountActionsMixin
from ig_orchestrator.gui.batch_accounts.bot_complete_actions import BotCompleteMixin
from ig_orchestrator.gui.batch_accounts.panel import BatchAccountsPanelMixin
from ig_orchestrator.gui.batch_accounts.problem_urls import ProblemUrlsMixin
from ig_orchestrator.gui.batch_accounts.progress import BatchProgressMixin
from ig_orchestrator.gui.batches.dialog import BatchesDialogMixin
from ig_orchestrator.gui.catalog.panel import CatalogPanelMixin
from ig_orchestrator.gui.chrome_scan.mixin import ChromeScanMixin
from ig_orchestrator.gui.chrome_scan.scan_mode import ScanModeMixin
from ig_orchestrator.gui.chrome.menubar import MenubarMixin
from ig_orchestrator.gui.chrome_scan.schedule_dialog import ScanScheduleMixin
from ig_orchestrator.gui.library.media_viewer_actions import MediaViewerMixin
from ig_orchestrator.gui.chrome.statusbar import StatusBarMixin
from ig_orchestrator.gui.chrome.toolbar import ToolbarMixin
from ig_orchestrator.gui.editor.panel import EditorPanelMixin
from ig_orchestrator.gui.run.controller import RunControllerMixin
from ig_orchestrator.gui.library.catalog_advanced import CatalogAdvancedMixin
from ig_orchestrator.gui.library.media_preview import MediaPreviewMixin
from ig_orchestrator.gui.library.index_actions import IndexActionsMixin
from ig_orchestrator.gui.shared.window_position import install_auto_centering
from ig_orchestrator.gui.shared.easy_mode import (
    EASY_SETTING_KEY,
    install_easy_mode_hover,
    parse_easy_keys,
)
from ig_orchestrator.gui.library.staging_panel import StagingPanelMixin
from ig_orchestrator.gui.run.integrated_rename import IntegratedRenameMixin
from ig_orchestrator.gui.quarantine.mixin import QuarantineMixin
from ig_orchestrator.gui.run.rename import RenameMixin
from ig_orchestrator.gui.settings.dialog import SettingsDialogMixin
from ig_orchestrator.gui.exchange.discards_dialog import DiscardsDialogMixin
from ig_orchestrator.gui.exchange.scan_state_dialog import ScanStateDialogMixin
from ig_orchestrator.gui.exchange.publish_dialog import PublishDialogMixin
from ig_orchestrator.gui.exchange.pull_dialog import PullDialogMixin
from ig_orchestrator.gui.library.account_status_dialog import AccountStatusMixin
from ig_orchestrator.gui.library.audit_dialog import LibraryAuditMixin
from ig_orchestrator.gui.library.fsops_actions import FsOpsActionsMixin
from ig_orchestrator.gui.library.lifecycle_actions import AccountLifecycleActionsMixin
from ig_orchestrator.gui.library.rename_actions import AccountRenameActionsMixin
from ig_orchestrator.gui.library.scan_actions import LibraryScanActionsMixin
from ig_orchestrator.gui.library.import_dialog import LibraryImportMixin
from ig_orchestrator.gui.stories.dialog import StoriesInboxMixin

def launch_gui(
    *,
    connection: Connection,
    settings: Settings,
    batch_json_path: Path = Path("config/batch.json"),
) -> None:
    language = "es"
    if is_gui_schema(connection):
        row = connection.execute(
            "SELECT value FROM app_settings WHERE key = 'ui.language'"
        ).fetchone()
        if row is not None and str(row["value"]).strip():
            language = str(row["value"]).strip()
    load_language(language)
    root = tk.Tk()
    apply_light_theme(root)
    InstagramOrchestratorApp(
        root,
        connection=connection,
        settings=settings,
        batch_json_path=batch_json_path,
    )
    root.mainloop()


class InstagramOrchestratorApp(
    CatalogPanelMixin,
    ChromeScanMixin,
    ScanScheduleMixin,
    ScanModeMixin,
    EditorPanelMixin,
    BatchAccountsPanelMixin,
    BatchProgressMixin,
    AccountActionsMixin,
    BotCompleteMixin,
    ProblemUrlsMixin,
    MenubarMixin,
    MediaViewerMixin,
    ToolbarMixin,
    StatusBarMixin,
    SettingsDialogMixin,
    BatchesDialogMixin,
    RunControllerMixin,
    RenameMixin,
    IntegratedRenameMixin,
    IndexActionsMixin,
    CatalogAdvancedMixin,
    MediaPreviewMixin,
    StagingPanelMixin,
    StoriesInboxMixin,
    LibraryAuditMixin,
    AccountStatusMixin,
    LibraryImportMixin,
    FsOpsActionsMixin,
    AccountLifecycleActionsMixin,
    AccountRenameActionsMixin,
    LibraryScanActionsMixin,
    PullDialogMixin,
    PublishDialogMixin,
    DiscardsDialogMixin,
    ScanStateDialogMixin,
    QuarantineMixin,
):
    def __init__(
        self,
        root: tk.Tk,
        *,
        connection: Connection,
        settings: Settings,
        batch_json_path: Path,
    ) -> None:
        self.root = root
        install_auto_centering()  # every window opens centred on the monitor of the main window
        self.connection = connection
        self.settings = settings
        self.catalog_service = AccountCatalogService(
            connection,
            batch_json_path=batch_json_path,
        )
        self.catalog_service.include_archived = (
            _gui_setting(connection, "ui.catalog_show_archived", "1") == "1"
        )
        self.catalog_entries = self.catalog_service.list_entries()
        self.today_catalog_usernames = list_usernames_active_on_date(
            connection, date.today()
        )
        self.destination_paths = self.catalog_service.list_destination_paths()
        self.accounts: list[AccountDraft] = []
        self.selected_index: int | None = None
        self.saved_batch_id: int | None = None
        self.saved_draft_signature: tuple[object, ...] | None = None
        self.process_runner = ProcessRunner()
        self.batch_ready_for_rename = False
        self.rename_new_accounts: tuple[NewAccountRenameParameters, ...] = ()
        self.last_run_was_dry_run = False
        self.dry_run_var = tk.BooleanVar(value=False)
        # Easy mode: session-only (never persisted), always off at startup.
        self.easy_mode_var = tk.BooleanVar(value=False)
        self.easy_keys = parse_easy_keys(_gui_setting(connection, EASY_SETTING_KEY, ""))
        self._scan_mode_init()  # feat-gui-52: «Scan mode», session-only too
        self.active_batch_id: int | None = None
        self.paused_batch_id: int | None = None
        self.cancel_requested = False
        self.active_process_kind: str | None = None
        self._batches_dialog: tk.Toplevel | None = None
        self.runtime_progress: dict[str, AccountRuntimeProgress] = {}
        self.progress_poll_id: str | None = None
        self._username_sort_ascending: bool | None = None
        self._catalog_silent_token = 0
        self.history_readonly = False
        self.catalog_view_mode = "list"
        self.catalog_colors = dict(_CATALOG_COLORS)
        if is_gui_schema(connection):
            row = connection.execute(
                "SELECT value FROM app_settings WHERE key = 'ui.catalog_view'"
            ).fetchone()
            if row is not None and str(row["value"]) in {"list", "tree"}:
                self.catalog_view_mode = str(row["value"])
            self.catalog_colors = load_catalog_colors(connection)
        if self.catalog_view_mode == "tree":
            self.catalog_service.include_deleted = True
            self.catalog_entries = self.catalog_service.list_entries()

        today = date.today().isoformat()
        self.batch_name_var = tk.StringVar(
            value=_generate_default_batch_name()
        )
        self.default_date_var = tk.StringVar(value=today)
        self.catalog_filter_var = tk.StringVar()
        # One mode instead of two checkboxes: normal | deleted | inactive | both | only_deleted | only_inactive
        # (older installs keep their choice through the legacy show_deleted / show_inactive settings).
        legacy_deleted = _gui_setting(connection, "ui.catalog_show_deleted", "0") == "1"
        legacy_inactive = _gui_setting(connection, "ui.catalog_show_inactive", "0") == "1"
        legacy_mode = (
            "both" if legacy_deleted and legacy_inactive
            else "deleted" if legacy_deleted
            else "inactive" if legacy_inactive
            else "normal"
        )
        self.catalog_suffix_mode_var = tk.StringVar(
            value=_gui_setting(connection, "ui.catalog_suffix_mode", legacy_mode)
        )
        self.batch_filter_var = tk.StringVar()
        self.batch_count_var = tk.StringVar(value=t("label.batch_count", count=0))
        self.batch_urls_var = tk.StringVar(value=t("label.batch_urls", count=0))
        self.batch_eta_var = tk.StringVar(value=t("label.batch_eta", time="--"))
        self.username_var = tk.StringVar()
        self._editor_bound_username = ""
        self.account_date_var = tk.StringVar(value=today)
        self.stories_var = tk.BooleanVar(value=False)
        self.new_account_var = tk.BooleanVar(value=False)
        self.catalog_update_var = tk.BooleanVar(value=False)
        self.renew_var = tk.BooleanVar(value=False)
        self.priority_var = tk.BooleanVar(value=False)
        self.owner_id_var = tk.StringVar()
        self.start_init_date_var = tk.StringVar()
        self.destination_path_var = tk.StringVar()
        self.batch_context_var = tk.StringVar()
        self.status_var = tk.StringVar(value=t("status.ready"))
        self.account_progress_var = tk.StringVar(value="Cuentas: -")
        self.item_progress_var = tk.StringVar(value="Items: -")
        self.status_bar_var = tk.StringVar(value=t("status.ready"))
        self.indicators_var = tk.StringVar(value="URLs: 0")
        self.icons = IconSet(self.root)
        self.log_window = LogWindow(self.root)

        self.root.title(t("app.name"))
        window_pos = _gui_setting(self.connection, "ui.window_position", "left")
        self.root.geometry(
            _half_screen_geometry(
                self.root.winfo_screenwidth(),
                self.root.winfo_screenheight(),
                window_pos,
            )
        )
        self.root.minsize(860, 680)
        self._build_widgets()
        install_easy_mode_hover(self.root, self._easy_mode_on, lambda: self.easy_keys)
        self.batch_name_var.trace_add("write", lambda *_: self._update_batch_context())
        self._refresh_catalog()
        self._refresh_table()
        self._update_pending_button_label()
        self._update_batch_context()
        self.root.after(600, self._fsops_startup)
        self.root.after(1500, self._auto_discards)
        self.root.after(5000, self._schedule_tick)  # feat-gui-77


    def _easy_mode_on(self) -> bool:
        try:
            return bool(self.easy_mode_var.get())
        except tk.TclError:
            return False


    def _build_widgets(self) -> None:
        self._build_menubar()
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        top = ttk.Frame(self.root, padding=(8, 6))
        self.top_region = top
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(11, weight=1)

        self.new_batch_button = icon_button(
            top,
            image=self.icons.get("new"),
            command=self._start_new_batch,
            tooltip=t("tooltip.new"),
        )
        self.new_batch_button.grid(row=0, column=0, padx=(0, 2))
        self.register_button = icon_button(
            top,
            image=self.icons.get("save"),
            command=self._save_batch,
            tooltip=t("tooltip.save"),
        )
        self.register_button.grid(row=0, column=1, padx=(0, 2))
        self.pending_button = icon_button(
            top,
            image=self.icons.get("folder-open"),
            command=self._open_pending_batches,
            tooltip=t("tooltip.open_batches"),
        )
        self.pending_button.grid(row=0, column=2, padx=(0, 8))
        self.execute_button = icon_button(
            top,
            image=self.icons.get("play"),
            command=self._execute,
            tooltip=t("tooltip.execute"),
        )
        self.execute_button.grid(row=0, column=3, padx=(0, 2))
        # Pause/resume shares the Run cell: only one of the two is visible
        # (see RunControllerMixin._sync_run_pause_buttons).
        self.pause_button = icon_button(
            top,
            image=self.icons.get("pause"),
            command=self._toggle_pause_resume,
            tooltip=t("tooltip.pause"),
        )
        self.pause_button.grid(row=0, column=3, padx=(0, 2))
        self.pause_button.grid_remove()
        self.pause_button.state(["disabled"])
        self.cancel_button = icon_button(
            top,
            image=self.icons.get("stop"),
            command=self._cancel_process,
            tooltip=t("tooltip.stop"),
        )
        self.cancel_button.grid(row=0, column=4, padx=(0, 8))
        self.cancel_button.state(["disabled"])
        self.rename_button = icon_button(
            top,
            image=self.icons.get("rename"),
            command=self._rename_manual_files,
            tooltip=t("tooltip.rename"),
        )
        self.rename_button.grid(row=0, column=5, padx=(0, 2))
        self.rename_button.state(["disabled"])
        # Kept (state logic still configures it) but hidden: the manual
        # rename command lives in the Lote menu only.
        self.rename_manual_button = icon_button(
            top,
            image=self.icons.get("terminal"),
            command=self._show_manual_rename_command,
            tooltip=t("tooltip.rename_manual"),
        )
        self.rename_manual_button.grid(row=0, column=8, padx=(0, 2))
        self.rename_manual_button.grid_remove()
        self.stories_button = icon_button(
            top,
            image=self.icons.get("stories"),
            command=self._open_stories_inbox,
            tooltip=t("tooltip.stories"),
        )
        self.stories_button.grid(row=0, column=6, padx=(0, 2))
        self.pull_button = icon_button(
            top,
            image=self.icons.get("pull"),
            command=self._open_pull_dialog,
            tooltip=t("tooltip.pull"),
        )
        self.pull_button.grid(row=0, column=7, padx=(0, 2))
        self.media_viewer_button = icon_button(
            top,
            image=self.icons.get("viewer"),
            command=self._open_media_viewer,
            tooltip=t("tooltip.media_viewer"),
        )
        # Shares the column of the hidden manual-rename button.
        self.media_viewer_button.grid(row=0, column=8, padx=(0, 12))
        ttk.Label(top, text=t("label.batch_name")).grid(row=0, column=9, sticky="w")
        self.batch_name_entry = ttk.Entry(
            top, textvariable=self.batch_name_var, width=38
        )
        self.batch_name_entry.grid(row=0, column=10, sticky="ew", padx=(6, 12))
        bind_edit_context_menu(self.batch_name_entry)
        ttk.Label(top, text=t("label.date")).grid(row=0, column=11, sticky="e")
        ttk.Label(top, textvariable=self.default_date_var).grid(
            row=0, column=12, sticky="w", padx=(6, 0)
        )

        self.easy_mode_check = ttk.Checkbutton(
            top, text=t("label.easy_mode"), variable=self.easy_mode_var
        )
        self.easy_mode_check.grid(row=0, column=13, sticky="e", padx=(12, 0))
        Tooltip(self.easy_mode_check, t("tooltip.easy_mode"))
        self.scan_mode_check = ttk.Checkbutton(
            top,
            textvariable=self.scan_mode_text_var,
            variable=self.scan_mode_var,
            command=self._on_scan_mode_toggled,
        )
        self.scan_mode_check.grid(row=1, column=13, sticky="e", padx=(12, 0))
        Tooltip(self.scan_mode_check, t("tooltip.scan_mode"))

        body = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.body_region = body
        body.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))

        catalog_width = _catalog_width_chars(
            entry.username for entry in self.catalog_entries
        )
        catalog = ttk.Frame(body, padding=6)
        body.add(catalog, weight=1)
        self._build_catalog(catalog, width_chars=catalog_width)

        workspace = ttk.PanedWindow(body, orient=tk.VERTICAL)
        editor = ttk.Frame(workspace, padding=6)
        batch = ttk.Frame(workspace, padding=6)
        workspace.add(editor, weight=1)
        workspace.add(batch, weight=1)
        body.add(workspace, weight=4)

        self._build_editor(editor)
        self._build_batch_table(batch)

        bottom = ttk.Frame(self.root, padding=(8, 0, 8, 8))
        bottom.grid(row=2, column=0, sticky="ew")
        bottom.columnconfigure(0, weight=1)
        self.status_button = tk.Button(
            bottom,
            textvariable=self.status_bar_var,
            command=self.log_window.toggle,
            anchor="w",
            padx=8,
            pady=4,
            width=1,
            relief="groove",
            bd=1,
        )
        self.progress_canvas = tk.Canvas(bottom, height=5, highlightthickness=0, bd=0)
        self.progress_canvas.grid(row=0, column=0, sticky="ew", pady=(0, 2))
        self.progress_canvas.bind("<Configure>", lambda _e: self._paint_progress())
        self.run_monitor = None
        self.status_button.grid(row=1, column=0, sticky="ew")
        self._status_idle_bg = str(self.status_button.cget("bg"))
        self._status_idle_fg = str(self.status_button.cget("fg"))
        self.status_tone = "idle"
        self.console = tk.Text(bottom, height=1)
        self.clean_console_button = ttk.Button(bottom, command=self._clear_console)



__all__ = ["InstagramOrchestratorApp", "launch_gui"]
