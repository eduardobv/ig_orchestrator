"""Dialog: selective rename (feat-run-42).

Pick folders sitting in the Telegram Desktop folder, say per account whether it is NEW (owner id, first post date and
destination folder are typed here) or EXISTING (renamed with what the app already knows), then hand the result to the
normal rename preview.
"""

from __future__ import annotations

import os
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from sqlite3 import Connection
from tkinter import filedialog, messagebox, ttk

from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import bind_escape_close
from ig_orchestrator.gui.shared.owner_id_entry import attach_owner_id_validation
from ig_orchestrator.gui.text_edit import bind_edit_context_menu
from ig_orchestrator.library.audit_cli import native_path_text
from ig_orchestrator.library.fsops import FsOperationService
from ig_orchestrator.renaming import NewAccountSpec
from ig_orchestrator.renaming.owner_id import owner_id_problem

NEW, EXISTING = "new", "existing"


@dataclass(slots=True)
class SelectiveEntry:
    username: str
    registered: bool
    checked: bool = True
    mode: str = EXISTING
    owner_id: str = ""
    start_init_date: str = ""
    folder: str = ""


def list_candidates(connection: Connection, working_folder: str) -> list[SelectiveEntry]:
    """Sub-folders of the Telegram folder with what the app knows about each one."""

    if not os.path.isdir(working_folder):
        return []
    fs = FsOperationService(connection)
    entries: list[SelectiveEntry] = []
    for name in sorted(os.listdir(working_folder), key=str.casefold):
        if not os.path.isdir(os.path.join(working_folder, name)):
            continue
        row = connection.execute(
            "SELECT instagram_user_id, start_init_date, rel_path FROM catalog_accounts"
            " WHERE username = ? COLLATE NOCASE AND rel_path IS NOT NULL",
            (name,),
        ).fetchone()
        entry = SelectiveEntry(name, row is not None)
        if row is not None:
            entry.owner_id = str(row["instagram_user_id"] or "")
            entry.start_init_date = str(row["start_init_date"] or "")
            entry.folder = fs.abs(str(row["rel_path"]))
        else:
            entry.mode = NEW
        entries.append(entry)
    return entries


def build_selection(entries: list[SelectiveEntry]) -> tuple[list[str], tuple[NewAccountSpec, ...]]:
    """``(problems, specs)`` for the checked entries; ``specs`` only has the ones declared NEW."""

    problems: list[str] = []
    specs: list[NewAccountSpec] = []
    for entry in entries:
        if not entry.checked:
            continue
        if entry.mode == EXISTING:
            if not entry.registered:
                problems.append(t("rename.sel.err.unregistered", name=entry.username))
            continue
        before = len(problems)
        owner = entry.owner_id.strip()
        problem = owner_id_problem(owner)
        if problem:
            problems.append(f"@{entry.username}: {problem}")
        start = entry.start_init_date.strip()
        try:
            datetime.strptime(start, "%Y-%m-%d")
        except ValueError:
            problems.append(t("rename.sel.err.date", name=entry.username))
        if not entry.folder.strip():
            problems.append(t("rename.sel.err.folder", name=entry.username))
        if len(problems) == before:
            specs.append(NewAccountSpec(entry.username, owner, start, native_path_text(entry.folder.strip())))
    return problems, tuple(specs)


def show_selective_rename_dialog(
    parent: tk.Misc,
    connection: Connection,
    *,
    working_folder: str,
    on_continue: Callable[[str, tuple[NewAccountSpec, ...], tuple[str, ...]], None],
) -> None:
    """``on_continue(start_now_date, new_specs, chosen_usernames)`` runs when the user presses Continue."""

    entries = list_candidates(connection, working_folder)
    if not entries:
        messagebox.showinfo(t("rename.sel.title"), t("rename.sel.empty", folder=working_folder), parent=parent)
        return
    window = tk.Toplevel(parent)
    window.title(t("rename.sel.title"))
    window.geometry("980x640")
    window.minsize(820, 520)
    window.transient(parent)
    window.columnconfigure(0, weight=1)
    window.rowconfigure(2, weight=1)

    top = ttk.Frame(window, padding=(10, 10, 10, 0))
    top.grid(row=0, column=0, columnspan=2, sticky="ew")
    ttk.Label(top, text=t("rename.sel.source", folder=working_folder), wraplength=900).pack(anchor="w")
    scope_var = tk.StringVar(value="some")
    row = ttk.Frame(top)
    row.pack(anchor="w", pady=(6, 0))
    ttk.Radiobutton(row, text=t("rename.sel.all"), value="all", variable=scope_var, command=lambda: on_scope()).pack(side=tk.LEFT)
    ttk.Radiobutton(row, text=t("rename.sel.some"), value="some", variable=scope_var, command=lambda: on_scope()).pack(
        side=tk.LEFT, padx=12
    )
    ttk.Label(row, text=t("rename.sel.now_date")).pack(side=tk.LEFT, padx=(18, 4))
    now_date_var = tk.StringVar(value=date.today().isoformat())
    ttk.Entry(row, textvariable=now_date_var, width=12).pack(side=tk.LEFT)
    bulk = ttk.Frame(top)
    bulk.pack(anchor="w", pady=(6, 0))
    ttk.Button(bulk, text=t("rename.sel.check_all"), command=lambda: set_checks(True)).pack(side=tk.LEFT)
    ttk.Button(bulk, text=t("rename.sel.check_none"), command=lambda: set_checks(False)).pack(side=tk.LEFT, padx=6)
    ttk.Button(bulk, text=t("rename.sel.mark_new"), command=lambda: set_mode(NEW)).pack(side=tk.LEFT, padx=(12, 0))
    ttk.Button(bulk, text=t("rename.sel.mark_existing"), command=lambda: set_mode(EXISTING)).pack(side=tk.LEFT, padx=6)

    ttk.Label(window, text=t("rename.sel.hint"), foreground="#666666", wraplength=900, padding=(10, 6)).grid(
        row=1, column=0, columnspan=2, sticky="w"
    )
    columns = ("check", "registered", "mode", "owner", "date", "folder")
    tree = ttk.Treeview(window, columns=columns, show="tree headings", selectmode="browse")
    tree.heading("#0", text=t("rename.col.account"))
    tree.column("#0", width=200)
    for column, width in zip(columns, (50, 90, 100, 150, 100, 280), strict=True):
        tree.heading(column, text=t(f"rename.sel.col.{column}"))
        tree.column(column, width=width, anchor="w")
    tree.grid(row=2, column=0, sticky="nsew", padx=(10, 0))
    scroll = ttk.Scrollbar(window, orient=tk.VERTICAL, command=tree.yview)
    scroll.grid(row=2, column=1, sticky="ns")
    tree.configure(yscrollcommand=scroll.set)

    editor = ttk.LabelFrame(window, text=t("rename.sel.edit"), padding=8)
    editor.grid(row=3, column=0, columnspan=2, sticky="ew", padx=10, pady=8)
    editor.columnconfigure(3, weight=1)
    mode_var, owner_var, date_var, folder_var = tk.StringVar(value=EXISTING), tk.StringVar(), tk.StringVar(), tk.StringVar()
    mode_row = ttk.Frame(editor)
    mode_row.grid(row=0, column=0, columnspan=4, sticky="w")
    ttk.Radiobutton(mode_row, text=t("rename.sel.mode.existing"), value=EXISTING, variable=mode_var).pack(side=tk.LEFT)
    ttk.Radiobutton(mode_row, text=t("rename.sel.mode.new"), value=NEW, variable=mode_var).pack(side=tk.LEFT, padx=12)
    ttk.Label(editor, text=t("label.owner_id")).grid(row=1, column=0, sticky="w", pady=(6, 0))
    owner_entry = ttk.Entry(editor, textvariable=owner_var, width=22)
    owner_entry.grid(row=1, column=1, sticky="w", pady=(6, 0), padx=6)
    bind_edit_context_menu(owner_entry)
    attach_owner_id_validation(owner_entry)
    ttk.Label(editor, text=t("rename.sel.first_post")).grid(row=1, column=2, sticky="e", pady=(6, 0))
    date_entry = ttk.Entry(editor, textvariable=date_var, width=14)
    date_entry.grid(row=1, column=3, sticky="w", pady=(6, 0), padx=6)
    ttk.Label(editor, text=t("rename.sel.folder")).grid(row=2, column=0, sticky="w", pady=(6, 0))
    folder_entry = ttk.Entry(editor, textvariable=folder_var)
    folder_entry.grid(row=2, column=1, columnspan=3, sticky="ew", pady=(6, 0), padx=6)
    browse_btn = ttk.Button(editor, text=t("audit.browse"), command=lambda: browse())
    browse_btn.grid(row=2, column=4, pady=(6, 0))

    buttons = ttk.Frame(window, padding=(10, 0, 10, 10))
    buttons.grid(row=4, column=0, columnspan=2, sticky="e")
    ttk.Button(buttons, text=t("plan.cancel"), command=window.destroy).pack(side=tk.RIGHT, padx=(6, 0))
    ttk.Button(buttons, text=t("rename.sel.continue"), command=lambda: proceed()).pack(side=tk.RIGHT)

    by_iid = {e.username: e for e in entries}
    loading = {"on": False}

    def refresh_row(entry: SelectiveEntry) -> None:
        tree.item(
            entry.username,
            values=(
                "☑" if entry.checked else "☐",
                t("rename.sel.yes") if entry.registered else t("rename.sel.no"),
                t("rename.sel.mode.new") if entry.mode == NEW else t("rename.sel.mode.existing"),
                entry.owner_id,
                entry.start_init_date,
                entry.folder,
            ),
        )

    for entry in entries:
        tree.insert("", tk.END, iid=entry.username, text=entry.username, values=())
        refresh_row(entry)

    def current() -> SelectiveEntry | None:
        chosen = tree.selection()
        return by_iid.get(chosen[0]) if chosen else None

    def sync_editor_state(entry: SelectiveEntry | None) -> None:
        is_new = entry is not None and entry.mode == NEW
        for widget in (owner_entry, date_entry, folder_entry, browse_btn):
            widget.configure(state="normal" if is_new else "disabled")

    def on_select(_event=None) -> None:
        entry = current()
        loading["on"] = True
        if entry is not None:
            mode_var.set(entry.mode)
            owner_var.set(entry.owner_id)
            date_var.set(entry.start_init_date)
            folder_var.set(entry.folder)
        loading["on"] = False
        sync_editor_state(entry)

    def on_edit(*_args) -> None:
        entry = current()
        if loading["on"] or entry is None:
            return
        entry.mode, entry.owner_id = mode_var.get(), owner_var.get().strip()
        entry.start_init_date, entry.folder = date_var.get().strip(), folder_var.get().strip()
        refresh_row(entry)
        sync_editor_state(entry)

    for var in (mode_var, owner_var, date_var, folder_var):
        var.trace_add("write", on_edit)
    tree.bind("<<TreeviewSelect>>", on_select)

    def on_click(event) -> None:
        if scope_var.get() == "all" or tree.identify_region(event.x, event.y) != "cell" or tree.identify_column(event.x) != "#1":
            return
        entry = by_iid.get(tree.identify_row(event.y))
        if entry is not None:
            entry.checked = not entry.checked
            refresh_row(entry)

    tree.bind("<Button-1>", on_click, add="+")

    def set_checks(value: bool) -> None:
        for entry in entries:
            entry.checked = value
            refresh_row(entry)

    def set_mode(mode: str) -> None:
        for entry in entries:
            if entry.checked:
                entry.mode = mode
                refresh_row(entry)
        on_select()

    def on_scope() -> None:
        if scope_var.get() == "all":
            set_checks(True)

    def browse() -> None:
        chosen = filedialog.askdirectory(parent=window, initialdir=folder_var.get() or None)
        if chosen:
            folder_var.set(native_path_text(chosen))

    def proceed() -> None:
        start_now = now_date_var.get().strip()
        try:
            valid = date.fromisoformat(start_now).isoformat() == start_now
        except ValueError:
            valid = False
        if not valid:
            messagebox.showerror(t("rename.sel.title"), t("acct.rename.bad_date"), parent=window)
            return
        chosen = [e.username for e in entries if e.checked]
        if not chosen:
            messagebox.showwarning(t("rename.sel.title"), t("rename.sel.none_checked"), parent=window)
            return
        problems, specs = build_selection(entries)
        if problems:
            messagebox.showwarning(
                t("rename.sel.title"), t("rename.sel.problems", lines="\n".join(problems[:15])), parent=window
            )
            return
        window.destroy()
        on_continue(start_now, specs, tuple(chosen))

    bind_escape_close(window, on_close=window.destroy)
    tree.selection_set(tree.get_children()[0])
    on_select()
