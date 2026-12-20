from __future__ import annotations

from datetime import date
from pathlib import Path
from sqlite3 import IntegrityError
import time
import tkinter as tk
from tkinter import font as tkfont
from tkinter import colorchooser, filedialog, messagebox, ttk

from ig_orchestrator import __version__
from ig_orchestrator.db.downloaded_files_cleanup import purge_downloaded_files
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.gui.account_catalog_service import (
    AccountCatalogService,
    filter_catalog_entries,
    parse_owner_id,
    list_usernames_active_on_date,
)
from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
from ig_orchestrator.gui.batch_draft_service import (
    BatchDraftValidationError,
    inspect_account_draft,
    normalize_url_lines,
    normalize_username,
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
from ig_orchestrator.chrome_scan.store import highlighted_usernames
from ig_orchestrator.gui.chrome_scan.scan_mode import SCAN_PREPARED_COLOR
from ig_orchestrator.gui.catalog_colors import load_catalog_colors, save_color
from ig_orchestrator.gui.catalog_tree import build_catalog_tree
from ig_orchestrator.gui.i18n import current_language, t
from ig_orchestrator.gui.quarantine.mixin import ENTRY_PREFIX, FOLDER_IID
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
from ig_orchestrator.gui.shared.username_entry import (
    attach_username_validation,
    is_allowed_username_input,
    warn_invalid_username,
)


class CatalogPanelMixin:
    """Mixin: catalog list/tree, filter, contextual menu."""

    def _build_catalog(self, parent: ttk.Frame, *, width_chars: int) -> None:
        parent.rowconfigure(3, weight=1)
        parent.columnconfigure(0, weight=1)
        parent.columnconfigure(1, weight=0)
        header = ttk.Frame(parent)
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(header, text=t("label.catalog")).pack(side=tk.LEFT)
        self.catalog_view_button = icon_button(
            header,
            image=self.icons.get("tree" if self.catalog_view_mode == "list" else "list"),
            command=self._toggle_catalog_view,
            tooltip=t("tooltip.catalog_view"),
        )
        self.catalog_view_button.pack(side=tk.RIGHT)
        self.catalog_suffix_row = ttk.Frame(parent)
        self.catalog_suffix_row.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        style = ttk.Style(self.root)
        style.configure("CatalogMode.TMenubutton", padding=(6, 1))
        style.configure(
            "CatalogModeActive.TMenubutton",
            padding=(6, 1),
            foreground="#b3261e",
            font=("Segoe UI", 9, "bold"),
        )
        self.catalog_suffix_button = ttk.Menubutton(
            self.catalog_suffix_row, style="CatalogMode.TMenubutton"
        )
        suffix_menu = tk.Menu(self.catalog_suffix_button, tearoff=False)
        self._fill_catalog_suffix_menu(suffix_menu)
        self.catalog_suffix_button.configure(menu=suffix_menu)
        self.catalog_suffix_button.pack(side=tk.LEFT)
        Tooltip(self.catalog_suffix_button, t("catalog.suffix_tooltip"))
        self._update_catalog_suffix_button()
        filter_row = ttk.Frame(parent)
        filter_row.grid(row=2, column=0, sticky="ew", pady=(6, 6))
        filter_row.columnconfigure(0, weight=1)
        self.catalog_filter_entry = ttk.Entry(
            filter_row, textvariable=self.catalog_filter_var
        )
        self.catalog_filter_entry.grid(row=0, column=0, sticky="ew")
        attach_username_validation(self.catalog_filter_entry, self.catalog_filter_var)
        bind_edit_context_menu(
            self.catalog_filter_entry,
            after_change=lambda: self.root.after_idle(self._on_catalog_filter_pasted),
        )
        for sequence in ("<Control-v>", "<Control-V>", "<<Paste>>"):
            self.catalog_filter_entry.bind(
                sequence, self._on_catalog_filter_paste_key, add="+"
            )
        self.paste_catalog_button = compact_icon_button(
            filter_row,
            image=self.icons.get_compact("clipboard-black"),
            command=self._paste_catalog_filter,
            tooltip=t("tooltip.paste_catalog"),
        )
        self.paste_catalog_button.grid(row=0, column=1, sticky="e", padx=(4, 0))
        ttk.Button(
            filter_row,
            text="❌",
            width=3,
            command=self._clear_catalog_filter,
        ).grid(row=0, column=2, sticky="e", padx=(4, 0))
        self.catalog_filter_var.trace_add("write", lambda *_: self._refresh_catalog())
        self.catalog_list = tk.Listbox(
            parent,
            exportselection=False,
            selectmode=tk.EXTENDED,  # Ctrl/Shift: several accounts (e.g. «Preparar escaneo en Chrome», feat-gui-50)
            width=width_chars,
        )
        self.catalog_list.grid(row=3, column=0, sticky="nsew")
        # Permanent scrollbars (one per view) to jump around without the mouse wheel.
        self.catalog_list_scroll = ttk.Scrollbar(
            parent,
            orient=tk.VERTICAL,
            command=self.catalog_list.yview,
            style="Visible.Vertical.TScrollbar",
        )
        self.catalog_list_scroll.grid(row=3, column=1, sticky="ns")
        self.catalog_list.configure(yscrollcommand=self.catalog_list_scroll.set)
        self.catalog_list.bind("<ButtonRelease-1>", self._on_catalog_list_release)
        self.catalog_list.bind("<ButtonRelease-1>", self._scan_mode_capture, add="+")  # feat-gui-52
        self.catalog_list.bind("<KeyRelease>", self._scan_mode_capture, add="+")
        self.catalog_list.bind("<Double-Button-1>", self._on_catalog_double_click)
        self.catalog_list.bind("<Button-3>", self._show_catalog_menu)
        self.catalog_tree = ttk.Treeview(
            parent, show="tree", selectmode="extended"
        )
        self.catalog_tree.grid(row=3, column=0, sticky="nsew")
        self.catalog_tree_scroll = ttk.Scrollbar(
            parent,
            orient=tk.VERTICAL,
            command=self.catalog_tree.yview,
            style="Visible.Vertical.TScrollbar",
        )
        self.catalog_tree_scroll.grid(row=3, column=1, sticky="ns")
        self.catalog_tree.configure(yscrollcommand=self.catalog_tree_scroll.set)
        self.catalog_tree.bind(
            "<<TreeviewSelect>>", lambda _event: self._load_catalog()
        )
        self.catalog_tree.bind("<Double-Button-1>", self._on_catalog_double_click)
        self.catalog_tree.bind("<Button-3>", self._show_catalog_menu)
        self._setup_catalog_drag_and_drop()
        # After the drag-and-drop release handler (it returns "break" while dragging).
        self.catalog_tree.bind("<ButtonRelease-1>", self._on_catalog_tree_release, add="+")
        self.catalog_tree.bind("<ButtonRelease-1>", self._scan_mode_capture, add="+")  # feat-gui-52
        self.catalog_tree.bind("<KeyRelease>", self._scan_mode_capture, add="+")
        self._apply_catalog_view_visibility()
        self.catalog_menu = tk.Menu(self.root, tearoff=False)
        menu = self.catalog_menu
        # 1. Look at the account
        menu.add_command(label="Abrir", command=self._open_catalog_account)
        menu.add_command(label=t("card.menu"), command=self._catalog_edit_card)
        menu.add_separator()
        # 2. Sub-menus by topic: marks, state, folder, scan
        marks_menu = tk.Menu(menu, tearoff=False)
        marks_menu.add_command(
            label="Favorito", command=lambda: self._set_catalog_account_favorite(True)
        )
        marks_menu.add_command(
            label="Quitar favorito",
            command=lambda: self._set_catalog_account_favorite(False),
        )
        marks_menu.add_separator()
        marks_menu.add_command(
            label=t("private.mark"), command=lambda: self._set_catalog_account_private(True)
        )
        marks_menu.add_command(
            label=t("private.unmark"), command=lambda: self._set_catalog_account_private(False)
        )
        menu.add_cascade(label=t("ctx.catalog.marks"), menu=marks_menu)
        state_menu = tk.Menu(menu, tearoff=False)
        state_menu.add_command(label="Activar", command=self._enable_catalog_account)
        state_menu.add_command(label="Inactivo", command=self._set_catalog_account_inactive)
        state_menu.add_command(label=t("menu.catalog.delete"), command=self._disable_catalog_account)
        state_menu.add_separator()
        state_menu.add_command(label=t("life.mark_deleted"), command=self._catalog_mark_deleted)
        state_menu.add_command(label=t("life.restore"), command=self._catalog_restore_deleted)
        state_menu.add_separator()
        state_menu.add_command(label=t("quar.menu.add"), command=self._catalog_quarantine_account)
        menu.add_cascade(label=t("ctx.catalog.state"), menu=state_menu)
        folder_menu = tk.Menu(menu, tearoff=False)
        folder_menu.add_command(label=t("card.open_folder"), command=self._catalog_open_folder)
        folder_menu.add_command(label=t("viewer.menu_library"), command=self._viewer_catalog_library)
        folder_menu.add_command(label=t("viewer.menu_downloads"), command=self._viewer_catalog_downloads)
        folder_menu.add_command(label=t("card.copy_path"), command=self._catalog_copy_path)
        preview_menu = tk.Menu(folder_menu, tearoff=False)
        preview_menu.add_command(label=t("preview.last_post"), command=lambda: self._catalog_preview("post"))
        preview_menu.add_command(label=t("preview.last_reel"), command=lambda: self._catalog_preview("reel"))
        folder_menu.add_cascade(label=t("preview.menu"), menu=preview_menu)
        folder_menu.add_separator()
        folder_menu.add_command(label=t("fsops.move_account"), command=self._catalog_move_selected)
        # (menu, index) of the entry whose label says "all" with several accounts selected.
        self._catalog_move_menu_entry = (folder_menu, folder_menu.index("end"))
        menu.add_cascade(label=t("ctx.catalog.folder"), menu=folder_menu)
        scan_menu = tk.Menu(menu, tearoff=False)
        scan_menu.add_command(label=t("scan.account"), command=self._sync_account)
        scan_menu.add_command(label=t("chrome.menu"), command=self._chrome_scan_prepare)
        scan_menu.add_command(
            label=t("chrome.verify_recent"), command=lambda: self._chrome_scan_prepare(recent_check=48)
        )
        scan_menu.add_separator()
        scan_menu.add_command(label=t("scan_mode.menu_add"), command=self._scan_mode_menu_add)  # feat-gui-55
        scan_menu.add_command(label=t("scan_mode.menu_remove"), command=self._scan_mode_menu_remove)
        menu.add_cascade(label=t("ctx.catalog.scan"), menu=scan_menu)
        menu.add_command(label=t("rename.menu"), command=self._catalog_username_changed)
        menu.add_separator()
        # 3. Destructive, on its own
        menu.add_command(label=t("trash.delete"), command=self._catalog_delete_to_trash)
        menu.add_command(label=t("leftover.menu"), command=self._catalog_remove_leftover)


    def _clear_catalog_filter(self) -> None:
        self.catalog_filter_var.set("")


    def _apply_catalog_pasted_text(self, raw: str) -> None:
        pasted = normalize_username(first_clipboard_line(raw))
        owner_id = parse_owner_id(pasted)
        if owner_id is not None:
            # An Instagram owner id: search by id; if it is a known account, bind the
            # editor to that account instead of to the digits.
            self.catalog_filter_var.set(owner_id)
            found = self.catalog_service.find_entries_by_owner_id(owner_id)
            if len(found) == 1:
                self.username_var.set(found[0].username)
                self._apply_username_identity(found[0].username)
            return
        if not is_allowed_username_input(pasted):
            warn_invalid_username(self.root, pasted)  # neither box takes a link
            return
        self.catalog_filter_var.set(pasted)
        self.username_var.set(pasted)
        self._apply_username_identity(pasted)
        try:
            self.catalog_filter_entry.icursor(tk.END)
            self.catalog_filter_entry.focus_set()
        except (tk.TclError, AttributeError):
            pass


    def _paste_catalog_filter(self) -> bool:
        text = read_clipboard(self.root)
        if text is None:
            return False
        self._apply_catalog_pasted_text(text)
        return True


    def _on_catalog_filter_pasted(self) -> None:
        self._apply_catalog_pasted_text(self.catalog_filter_var.get())


    def _on_catalog_filter_paste_key(self, _event: tk.Event | None = None) -> str:
        self._paste_catalog_filter()
        return "break"


    def _toggle_catalog_view(self) -> None:
        self._set_catalog_view("tree" if self.catalog_view_mode == "list" else "list")


    def _set_catalog_view(self, mode: str) -> None:
        next_mode = "list" if mode == "list" else "tree"
        if next_mode == self.catalog_view_mode:
            return
        self.catalog_view_mode = next_mode
        self._persist_catalog_view()
        # Deleted accounts live in their -Deleted folders: show them in the tree only.
        self.catalog_service.include_deleted = next_mode == "tree"
        self._reload_catalog()


    def _persist_catalog_view(self) -> None:
        if is_gui_schema(self.connection):
            self.connection.execute(
                """
                INSERT INTO app_settings (key, value, value_type, updated_at)
                VALUES ('ui.catalog_view', ?, 'TEXT', datetime('now'))
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (self.catalog_view_mode,),
            )
            self.connection.commit()
        self.catalog_view_button.configure(
            image=self.icons.get("tree" if self.catalog_view_mode == "list" else "list")
        )
        self._apply_catalog_view_visibility()
        self._refresh_catalog()


    def _apply_catalog_view_visibility(self) -> None:
        if self.catalog_view_mode == "tree":
            self.catalog_list.grid_remove()
            self.catalog_list_scroll.grid_remove()
            self.catalog_tree.grid()
            self.catalog_tree_scroll.grid()
            self.catalog_suffix_row.grid()
        else:
            self.catalog_tree.grid_remove()
            self.catalog_tree_scroll.grid_remove()
            self.catalog_list.grid()
            self.catalog_list_scroll.grid()
            self.catalog_suffix_row.grid_remove()


    _CATALOG_SUFFIX_MODES = (
        "normal", "deleted", "inactive", "both",
        None,
        "only_deleted", "only_inactive", "only_both",
    )

    def _fill_catalog_suffix_menu(self, menu: tk.Menu) -> None:
        """Radio entries of the folder-suffix mode (shared by the button and the folder context menu)."""

        for mode in self._CATALOG_SUFFIX_MODES:
            if mode is None:
                menu.add_separator()
                continue
            menu.add_radiobutton(
                label=t(f"catalog.mode.{mode}"),
                variable=self.catalog_suffix_mode_var,
                value=mode,
                command=self._on_catalog_suffix_toggle,
            )

    def _catalog_suffix_filter(self) -> tuple[bool, bool, str | tuple[str, ...] | None]:
        """``(hide_deleted, hide_inactive, only_suffix)`` for the current mode."""

        mode = self.catalog_suffix_mode_var.get()
        if mode == "only_both":
            return False, False, ("deleted", "inactive")
        if mode == "only_deleted":
            return False, False, "deleted"
        if mode == "only_inactive":
            return False, False, "inactive"
        return (
            mode not in ("deleted", "both"),
            mode not in ("inactive", "both"),
            None,
        )

    def _update_catalog_suffix_button(self) -> None:
        mode = self.catalog_suffix_mode_var.get()
        self.catalog_suffix_button.configure(
            text=f"{t('catalog.suffix_button')}: {t(f'catalog.mode.{mode}')}",
            style="CatalogMode.TMenubutton" if mode == "normal" else "CatalogModeActive.TMenubutton",
        )


    def _on_catalog_suffix_toggle(self) -> None:
        """Persist the folder-suffix mode, refresh the button and redraw the tree."""

        if is_gui_schema(self.connection):
            self.connection.execute(
                """
                INSERT INTO app_settings (key, value, value_type, updated_at)
                VALUES ('ui.catalog_suffix_mode', ?, 'TEXT', datetime('now'))
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (self.catalog_suffix_mode_var.get(),),
            )
            self.connection.commit()
        self._update_catalog_suffix_button()
        self._refresh_catalog()


    def _toggle_full_library(self) -> None:
        """Show/hide ARCHIVED accounts (on disk only, never downloaded by the app)."""
        self.catalog_service.include_archived = bool(self.show_library_var.get())
        if is_gui_schema(self.connection):  # remembered for the next start
            self.connection.execute(
                """
                INSERT INTO app_settings (key, value, value_type, updated_at)
                VALUES ('ui.catalog_show_archived', ?, 'BOOLEAN', datetime('now'))
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                ("1" if self.catalog_service.include_archived else "0",),
            )
            self.connection.commit()
        self._reload_catalog()


    def _catalog_scanned_recently(self) -> tuple[set[str], str]:
        """Accounts scanned in Chrome in the last N hours and their text colour (Configuración > Chrome)."""

        if not is_gui_schema(self.connection):
            return set(), ""
        try:
            return highlighted_usernames(self.connection)
        except Exception:  # noqa: BLE001 - a colour must never break the catalog
            return set(), ""


    def _batch_usernames(self) -> set[str]:
        return {account.username.casefold() for account in self.accounts}


    def _refresh_catalog(self) -> None:
        selected_username = self._selected_catalog_username()
        try:
            yview = self.catalog_list.yview()
        except tk.TclError:
            yview = (0.0, 1.0)

        query = self.catalog_filter_var.get()
        in_batch = self._batch_usernames()
        today = self.today_catalog_usernames
        visible: list[str] = []
        filtered = filter_catalog_entries(self.catalog_entries, query)
        focus_username = catalog_focus_username(query, filtered, selected_username)
        owner_id = parse_owner_id(query)
        if owner_id is not None:
            # Owner-id search covers the whole catalog (also archived/deleted).
            by_owner = self.catalog_service.find_entries_by_owner_id(owner_id)
            if by_owner:
                filtered = by_owner
                focus_username = by_owner[0].username
                self._set_status(
                    f"Owner ID {owner_id}: "
                    + ", ".join(f"@{e.username} ({e.status.value})" for e in by_owner)
                )
        self.catalog_list.delete(0, tk.END)
        palette = getattr(self, "catalog_colors", _CATALOG_COLORS)
        scanned, scanned_color = self._catalog_scanned_recently()
        quarantine = self._quarantine_entries()
        quarantined = {e.username.casefold() for e in quarantine}
        prepared = self._scan_mode_keys()  # feat-gui-52
        for entry in filtered:
            self.catalog_list.insert(tk.END, entry.username)
            colors = _catalog_entry_colors(
                entry,
                in_batch=entry.username.casefold() in in_batch,
                today=entry.username.casefold() in today,
                palette=palette,
            )
            if entry.username.casefold() in quarantined:  # feat-uc2-33: its own colour
                colors = {**colors, "background": palette.get("quarantine") or "#f9cb9c"}
            if entry.username.casefold() in scanned and not entry.is_private:  # feat-gui-50: blue text
                colors = {**colors, "foreground": scanned_color}
            if entry.username.casefold() in prepared:  # feat-gui-52: prepared for the next scan
                colors = {**colors, "background": SCAN_PREPARED_COLOR}
            if colors:
                self.catalog_list.itemconfig(tk.END, **colors)
            visible.append(entry.username)
        self._refresh_catalog_tree(
            filtered,
            query=query,
            in_batch=in_batch,
            today=today,
            focus_username=focus_username,
            quarantine=quarantine,
        )

        scrolled_to_match = False
        if focus_username is not None:
            try:
                index = visible.index(focus_username)
            except ValueError:
                index = None
            if index is not None:
                self.catalog_list.selection_clear(0, tk.END)
                self.catalog_list.selection_set(index)
                self.catalog_list.activate(index)
                if query.strip():
                    self.catalog_list.see(index)
                    scrolled_to_match = True
        if yview and not scrolled_to_match:
            self.catalog_list.yview_moveto(yview[0])


    def _refresh_catalog_tree(
        self,
        entries,
        *,
        query: str,
        in_batch: set[str],
        today: set[str],
        focus_username: str | None = None,
        quarantine=(),
    ) -> None:
        tree = getattr(self, "catalog_tree", None)
        if tree is None:
            return
        # Rebuilding collapses everything: remember what was open and where the view was.
        open_folders = self._open_catalog_folders(tree)
        tree_yview = tree.yview()[0]
        quarantine_open = tree.exists(FOLDER_IID) and bool(tree.item(FOLDER_IID, "open"))
        hidden_new = self._quarantine_hidden_usernames(list(quarantine))  # only inside 07.QUARANTINE
        quarantined = {e.username.casefold() for e in quarantine}
        tree.delete(*tree.get_children())
        for key, color in self.catalog_colors.items():
            if color and key != "private_fg":
                tree.tag_configure(key, background=color)
        tree.tag_configure("private", foreground=self.catalog_colors.get("private_fg") or "#7b1fa2")
        scanned, scanned_color = self._catalog_scanned_recently()
        tree.tag_configure("scanned", foreground=scanned_color)
        tree.tag_configure("scan_prepared", background=SCAN_PREPARED_COLOR)
        roots = build_catalog_tree(
            [e for e in entries if e.username.casefold() not in hidden_new],
            unrouted_label=t("label.unrouted"),
            extra_folder_paths=None if query.strip() else self.catalog_service.list_empty_folder_paths(),
            # A search always looks everywhere; the checkboxes only declutter the browsing tree.
            hide_deleted=False if query.strip() else self._catalog_suffix_filter()[0],
            hide_inactive=False if query.strip() else self._catalog_suffix_filter()[1],
            only_suffix=None if query.strip() else self._catalog_suffix_filter()[2],
        )
        match = query.strip().casefold()
        scan_prepared = self._scan_mode_keys()

        def insert_nodes(parent: str, nodes) -> None:
            for node in nodes:
                if node.is_leaf and node.username:
                    tags: list[str] = []
                    entry = node.entry
                    if entry is not None:
                        colors = _catalog_entry_colors(
                            entry,
                            in_batch=entry.username.casefold() in in_batch,
                            today=entry.username.casefold() in today,
                            palette=self.catalog_colors,
                        )
                        if entry.status is AccountHistoryStatus.DELETED:
                            tags.append("deleted")
                        elif colors.get("background") == self.catalog_colors.get("disabled"):
                            tags.append("disabled")
                        elif colors.get("background") == self.catalog_colors.get("in_batch"):
                            tags.append("in_batch")
                        elif colors.get("background") == self.catalog_colors.get("today"):
                            tags.append("today")
                        elif colors.get("background") == self.catalog_colors.get("inactive"):
                            tags.append("inactive")
                        elif colors.get("background") == self.catalog_colors.get("favorite"):
                            tags.append("favorite")
                    label = node.username
                    if node.username.casefold() in quarantined:  # existing account also in quarantine
                        tags = ["quarantine"]
                        label = f"{node.username}  [{t('quar.flag.in_quarantine')}]"
                    if entry is not None and entry.is_private:
                        tags.append("private")
                    elif node.username.casefold() in scanned:  # scanned in Chrome recently (feat-gui-50)
                        tags.append("scanned")
                    if node.username.casefold() in scan_prepared:  # feat-gui-52
                        tags = ["scan_prepared"]
                    tree.insert(
                        parent,
                        tk.END,
                        iid=f"user:{node.username}",
                        text=label,
                        tags=tuple(tags),
                    )
                    continue
                folder_id = f"folder:{node.path or node.name}"
                tree.insert(parent, tk.END, iid=folder_id, text=node.name)
                insert_nodes(folder_id, node.children)
                if match:
                    tree.item(folder_id, open=True)

        insert_nodes("", roots)
        if quarantine:
            self._insert_quarantine_nodes(tree, list(quarantine), query=query, was_open=quarantine_open)
        for folder_id in open_folders:
            if tree.exists(folder_id):
                tree.item(folder_id, open=True)
        self._select_catalog_tree_leaf(focus_username)
        if not focus_username or not tree.exists(f"user:{focus_username}"):
            tree.yview_moveto(tree_yview)

    @staticmethod
    def _open_catalog_folders(tree) -> list[str]:
        """Ids of the expanded folder nodes currently shown in *tree*."""

        found: list[str] = []
        stack = list(tree.get_children())
        while stack:
            iid = str(stack.pop())
            if iid.startswith("folder:") and tree.item(iid, "open"):
                found.append(iid)
            stack.extend(tree.get_children(iid))
        return found


    def _select_catalog_tree_leaf(self, username: str | None) -> None:
        """Select a catalog leaf without loading it into the editor."""
        tree = getattr(self, "catalog_tree", None)
        if tree is None or not username:
            return
        leaf = f"user:{username}"
        if not tree.exists(leaf):
            return
        self._catalog_silent_token = getattr(self, "_catalog_silent_token", 0) + 1
        token = self._catalog_silent_token
        try:
            tree.selection_set(leaf)
            tree.focus(leaf)
            tree.see(leaf)
        finally:
            def _release() -> None:
                if self._catalog_silent_token == token:
                    self._catalog_silent_token = 0

            try:
                self.root.after_idle(_release)
            except tk.TclError:
                _release()


    def _show_catalog_menu(self, event: tk.Event) -> None:
        if self.catalog_view_mode == "tree":
            row = self.catalog_tree.identify_row(event.y)
            if row == FOLDER_IID:
                self._popup_quarantine_folder_menu(event)
                return
            if row.startswith(ENTRY_PREFIX):
                self.catalog_tree.selection_set(row)
                self._popup_quarantine_menu(event, int(row[len(ENTRY_PREFIX):]))
                return
            if row.startswith("folder:"):
                self._popup_folder_menu(event, row)
                return
            if not row.startswith("user:"):
                return
            if row not in self.catalog_tree.selection():
                self.catalog_tree.selection_set(row)  # keep a multi-selection when right-clicking inside it
            self._update_catalog_menu_labels()
            self.catalog_menu.tk_popup(event.x_root, event.y_root)
            return
        index = self.catalog_list.nearest(event.y)
        if index < 0 or index >= self.catalog_list.size():
            return
        if index not in self.catalog_list.curselection():  # keep a multi-selection when right-clicking inside it
            self.catalog_list.selection_clear(0, tk.END)
            self.catalog_list.selection_set(index)
        self.catalog_list.activate(index)
        self._update_catalog_menu_labels()
        self.catalog_menu.tk_popup(event.x_root, event.y_root)


    def _update_catalog_menu_labels(self) -> None:
        """The move entry says "all" when several accounts are selected."""

        count = len(self._selected_catalog_usernames())
        label = t("fsops.move_all", count=count) if count > 1 else t("fsops.move_account")
        move_menu, move_index = self._catalog_move_menu_entry
        move_menu.entryconfigure(move_index, label=label)

    def _selected_catalog_username(self) -> str | None:
        if getattr(self, "catalog_view_mode", "list") == "tree":
            tree = getattr(self, "catalog_tree", None)
            if tree is None:
                return None
            selection = tree.selection()
            if not selection:
                return None
            iid = str(selection[0])
            if iid.startswith("user:"):
                return iid[5:]
            return None
        selection = self.catalog_list.curselection()
        if not selection:
            return None
        return str(self.catalog_list.get(selection[0]))


    def _open_catalog_account(self) -> None:
        username = self._selected_catalog_username()
        if username is not None:
            _open_chrome_tab(_instagram_profile_url(username))


    def _catalog_easy_on(self) -> bool:
        check = getattr(self, "_easy_mode_on", None)
        return bool(check()) if callable(check) else False


    def _catalog_easy_repeat(self, key: str) -> bool:
        """True when ``key`` was handled <350 ms ago (second click of a double click)."""
        now = time.monotonic()
        last = getattr(self, "_catalog_easy_last", ("", 0.0))
        self._catalog_easy_last = (key, now)
        return last[0] == key and now - last[1] < 0.35


    def _on_catalog_double_click(self, _event: tk.Event | None = None) -> str | None:
        entry_id = self._selected_quarantine_entry_id()
        if entry_id is not None:
            self._show_quarantine_info(entry_id)
            return "break"
        if self._catalog_easy_on():
            return "break"  # easy mode already acted on the single click
        self._open_and_load_catalog_account()
        return None


    def _on_catalog_list_release(self, event: tk.Event) -> None:
        self._load_catalog()
        if not self._catalog_easy_on() or event.state & 0x0005:
            return
        index = self.catalog_list.nearest(event.y)
        box = self.catalog_list.bbox(index) if index >= 0 else None
        if box is None or not (box[1] <= event.y <= box[1] + box[3]):
            return  # click on the empty area under the last row
        if self._catalog_easy_repeat(f"list:{index}"):
            return
        self._open_catalog_account()


    def _on_catalog_tree_release(self, event: tk.Event) -> None:
        """Easy mode: one click opens an account or folds/unfolds a container."""
        if not self._catalog_easy_on() or event.state & 0x0005:  # Shift / Ctrl: multi-select
            return
        tree = self.catalog_tree
        row = tree.identify_row(event.y)
        if not row or self._catalog_easy_repeat(f"tree:{row}"):
            return
        if row.startswith(ENTRY_PREFIX):
            return  # double click shows its information
        if row.startswith("user:"):
            self._load_catalog()
            self._open_catalog_account()
            return
        try:
            on_indicator = "indicator" in str(tree.identify("element", event.x, event.y))
        except tk.TclError:
            on_indicator = False
        if on_indicator:
            return  # the +/- arrow already toggled it
        tree.item(row, open=not bool(tree.item(row, "open")))


    def _open_and_load_catalog_account(self) -> None:
        """Load the selected username into the editor and open its profile."""
        self._load_catalog()
        self._open_catalog_account()


    def _disable_catalog_account(self) -> None:
        username = self._selected_catalog_username()
        if username is None:
            return
        if not messagebox.askyesno(
            "Delete del catalogo",
            f"¿Desactivar @{username} en el catalogo?\n\n"
            "La cuenta se conservara en SQLite con estado DISABLED y "
            "aparecera en rojo al final.",
        ):
            return
        try:
            self.catalog_service.disable(username)
        except ValueError as exc:
            messagebox.showerror("Catalogo", str(exc))
            return
        self._reload_catalog()


    def _enable_catalog_account(self) -> None:
        username = self._selected_catalog_username()
        if username is None:
            return
        try:
            self.catalog_service.enable(username)
        except ValueError as exc:
            messagebox.showerror("Catalogo", str(exc))
            return
        self._reload_catalog()


    def _set_catalog_account_inactive(self) -> None:
        username = self._selected_catalog_username()
        if username is None:
            return
        try:
            self.catalog_service.set_inactive(username)
        except ValueError as exc:
            messagebox.showerror("Catalogo", str(exc))
            return
        self._reload_catalog()


    def _set_catalog_account_private(self, private: bool) -> None:
        usernames = self._selected_catalog_usernames()
        if not usernames:
            return
        for username in usernames:
            self.catalog_service.set_private(username, private=private)
        self._reload_catalog()


    def _set_catalog_account_favorite(self, favorite: bool) -> None:
        username = self._selected_catalog_username()
        if username is None:
            return
        try:
            self.catalog_service.set_favorite(username, favorite=favorite)
        except ValueError as exc:
            messagebox.showerror("Catalogo", str(exc))
            return
        self._reload_catalog()


    def _refresh_today_catalog(self) -> None:
        self.today_catalog_usernames = list_usernames_active_on_date(
            self.connection, date.today()
        )


    def _reload_catalog(self) -> None:
        self.catalog_entries = self.catalog_service.list_entries()
        self._refresh_today_catalog()
        self.username_combo.configure(
            values=[entry.username for entry in self.catalog_entries]
        )
        self._refresh_catalog()


    def _load_catalog(self) -> None:
        if getattr(self, "_catalog_silent_token", 0):
            return
        username = self._selected_catalog_username()
        if not username:
            return
        self.username_var.set(username)
        self._apply_username_identity(username)
        self._apply_catalog_date()


    def _apply_catalog_date(self) -> None:
        if not self.account_date_var.get().strip():
            self.account_date_var.set(date.today().isoformat())
        username = self.username_var.get().strip().casefold()
        entry = next(
            (
                item
                for item in self.catalog_entries
                if item.username.casefold() == username
            ),
            None,
        )
        if entry is None:
            entry = self.catalog_service.find_entry(self.username_var.get().strip())
        if entry is None:
            return
        if entry.owner_id:
            self.owner_id_var.set(entry.owner_id)
        if entry.start_init_date:
            self.start_init_date_var.set(entry.start_init_date)
        if entry.destination_path:
            self.destination_path_var.set(entry.destination_path)

