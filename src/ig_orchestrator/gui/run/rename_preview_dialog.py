"""Dialog: where are the files, preview of the rename, run (integrated renamer)."""

from __future__ import annotations

import os
import random
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from sqlite3 import Connection
from tkinter import filedialog, messagebox, ttk

from ig_orchestrator.db.instances_repository import InstanceRepository
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import bind_escape_close
from ig_orchestrator.gui.run.pending_folders_dialog import resolve_pending
from ig_orchestrator.gui.theme import Tooltip
from ig_orchestrator.library.audit_cli import native_path_text
from ig_orchestrator.renaming import NewAccountSpec, RenameJob, RenamePreview, RenameService
from ig_orchestrator.renaming.service import NEW_ACCOUNT, RENEW, SKIPPED
from ig_orchestrator.renaming.settings import staging_after_rename, staging_root_setting

MAX_FILES_SHOWN = 400


def source_choices(connection: Connection, working_folder: str) -> list[tuple[str, str]]:
    """``(label, path)`` options for "where are the files": own working folder + registered instances."""

    choices = [(t("rename.src.working"), working_folder)]
    for instance in InstanceRepository(connection).list():
        for label, path in (
            (t("rename.src.instance_working", name=instance.name), instance.working_path),
            (t("rename.src.instance_exchange", name=instance.name), instance.exchange_path),
        ):
            if path and path != working_folder and (label, path) not in choices:
                choices.append((label, path))
    return choices


def plan_has_warning(plan) -> bool:
    """True when the account has something the user should look at (informational notices do not count)."""

    if plan.status == SKIPPED or plan.blockers or plan.pending or plan.tree.errors:
        return True
    if plan.move is not None and plan.move.status != "MOVED":
        return True
    return any("intercalados" not in w for w in plan.tree.warnings)


def account_status_text(plan) -> str:
    if plan.status == SKIPPED:
        return t("rename.status.skipped")
    if plan.status == RENEW:
        return t("rename.status.renew")
    return t("rename.status.new") if plan.status == NEW_ACCOUNT else t("rename.status.rename")


def move_text(plan) -> str:
    if plan.pending_move:
        return t("rename.move.pending")
    if plan.move is None:
        return "-"
    if plan.move.status == "MOVED" and plan.staging_rel:
        return t("rename.move.staging")
    if plan.move.status == "MOVED":
        return os.path.dirname(plan.move.destination) or plan.move.destination
    return t("rename.move.conflict")


def confirm_blocked(parent: tk.Misc, preview: RenamePreview) -> bool:
    """Ask the user what to do with accounts that would NOT be renamed. True = go on (blocked ones only move).

    On acceptance the blocked usernames are stored in ``preview.job.move_only_usernames``.
    """

    blocked = preview.blocked
    if not blocked:
        return True
    lines = "\n".join(f"  @{p.username}: {'; '.join(p.blockers)}" for p in blocked[:12])
    if len(blocked) > 12:
        lines += "\n  " +t("rename.blocked.more", count=len(blocked) - 12)
    if not messagebox.askyesno(
        t("rename.blocked.title"), t("rename.blocked.body", lines=lines), icon="warning", default="no", parent=parent
    ):
        return False
    preview.job.move_only_usernames = tuple(p.username for p in blocked)
    return True


def show_rename_dialog(
    parent: tk.Misc,
    connection: Connection,
    *,
    working_folder: str,
    start_now_date: str,
    new_accounts: tuple,
    on_execute: Callable[[RenamePreview], None],
    root: str | None = None,
    only_usernames: tuple[str, ...] | None = None,
    skip_usernames: tuple[str, ...] = (),
    force_new: bool = False,
    lock_source: bool = False,
) -> None:
    """Interactive preview. ``on_execute(preview)`` is called when the user confirms."""

    service = RenameService(connection, root=root)
    specs = tuple(NewAccountSpec(a.username, a.owner_id, a.start_init_date, a.destination_path, a.renew) for a in new_accounts)
    window = tk.Toplevel(parent)
    window.title(t("rename.dialog.title"))
    window.geometry("1180x740")
    window.minsize(980, 600)
    window.transient(parent)
    state: dict[str, object] = {"preview": None, "seed": None, "dates": {}, "skip": (), "asked": False}
    choices = (
        [(t("rename.src.quarantine"), working_folder)] if lock_source else source_choices(connection, working_folder)
    )
    source_var = tk.StringVar(value=working_folder)
    choice_var = tk.StringVar(value=choices[0][0])
    dedupe_var = tk.BooleanVar(value=True)
    move_var = tk.BooleanVar(value=True)
    index_var = tk.BooleanVar(value=False)
    force_var = tk.BooleanVar(value=force_new)
    staging_configured = bool(staging_root_setting(connection))
    default_dest = staging_after_rename(connection)
    dest_labels = {"library": t("rename.dest.library"), "staging": t("rename.dest.staging")}
    dest_var = tk.StringVar(
        value=dest_labels["staging" if (default_dest == "STAGING" and staging_configured) else "library"]
    )
    info = tk.StringVar()

    frame = ttk.Frame(window, padding=10)
    frame.pack(fill=tk.BOTH, expand=True)
    frame.columnconfigure(1, weight=1)
    frame.rowconfigure(5, weight=1)
    ttk.Label(frame, text=t("rename.dialog.where")).grid(row=0, column=0, sticky="w")
    box = ttk.Combobox(frame, textvariable=choice_var, values=[c[0] for c in choices], state="readonly", width=34)
    box.grid(row=0, column=1, sticky="w", padx=8)
    ttk.Label(frame, text=t("rename.dialog.date", date=start_now_date)).grid(row=0, column=2, sticky="e")
    ttk.Entry(frame, textvariable=source_var, state="readonly" if lock_source else "normal").grid(
        row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
    ttk.Button(frame, text=t("audit.browse"), command=lambda: browse(), state="disabled" if lock_source else "normal").grid(
        row=1, column=2, sticky="e", pady=(6, 0))
    options = ttk.Frame(frame)
    options.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
    options2 = ttk.Frame(frame)
    options2.grid(row=3, column=0, columnspan=3, sticky="w", pady=(4, 0))
    ttk.Checkbutton(options, text=t("rename.dialog.dedupe"), variable=dedupe_var).pack(side=tk.LEFT)
    ttk.Checkbutton(options, text=t("rename.dialog.move"), variable=move_var).pack(side=tk.LEFT, padx=12)
    ttk.Checkbutton(options, text=t("rename.dialog.use_index"), variable=index_var).pack(side=tk.LEFT)
    force_check = ttk.Checkbutton(options, text=t("rename.dialog.force_new"), variable=force_var)
    force_check.pack(side=tk.LEFT, padx=12)
    Tooltip(force_check, t("rename.dialog.force_new.tip"))
    ttk.Label(options2, text=t("rename.dest.label")).pack(side=tk.LEFT, padx=(0, 4))
    ttk.Combobox(options2, textvariable=dest_var, values=list(dest_labels.values()), state="readonly",
                 width=18 if staging_configured else 10).pack(side=tk.LEFT)
    ttk.Button(options2, text=t("rename.dialog.compute"), command=lambda: compute(None)).pack(side=tk.LEFT, padx=12)
    ttk.Button(options2, text=t("rename.dialog.reseed"), command=lambda: compute(random.SystemRandom().randrange(1, 2**31))).pack(side=tk.LEFT)
    resolve_btn = ttk.Button(options2, text=t("rename.dialog.resolve"), state="disabled", command=lambda: resolve_now())
    resolve_btn.pack(side=tk.LEFT, padx=12)
    ttk.Label(frame, textvariable=info, wraplength=1100, justify="left").grid(row=4, column=0, columnspan=3, sticky="w", pady=(6, 4))

    tree = ttk.Treeview(frame, columns=("status", "old", "new", "date"), show="tree headings")
    tree.heading("#0", text=t("rename.col.account"))
    tree.column("#0", width=250)
    for column, width in zip(("status", "old", "new", "date"), (130, 230, 300, 140), strict=True):
        tree.heading(column, text=t(f"rename.col.{column}"))
        tree.column(column, width=width, anchor="w")
    tree.grid(row=5, column=0, columnspan=3, sticky="nsew")
    scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
    scroll.grid(row=5, column=3, sticky="ns")
    tree.configure(yscrollcommand=scroll.set)
    detail = tk.Text(frame, height=5, wrap="word", relief="solid", borderwidth=1)
    detail.grid(row=6, column=0, columnspan=4, sticky="ew", pady=(6, 0))
    buttons = ttk.Frame(window, padding=(10, 6, 10, 10))
    buttons.pack(side=tk.BOTTOM, fill=tk.X, before=frame)  # always visible, whatever the window size
    run = ttk.Button(buttons, text=t("plan.execute"), state="disabled")

    def browse() -> None:
        chosen = filedialog.askdirectory(parent=window, initialdir=source_var.get() or None)
        if chosen:
            source_var.set(native_path_text(chosen))
            compute(None)

    def on_choice(_event=None) -> None:
        for label, path in choices:
            if label == choice_var.get():
                source_var.set(path)
        compute(None)

    box.bind("<<ComboboxSelected>>", on_choice)

    def compute(seed: int | None) -> None:
        tree.delete(*tree.get_children())
        run.configure(state="disabled")
        source = native_path_text(source_var.get())
        job = RenameJob(source, start_now_date, specs, dedupe_var.get(), move_var.get(), "index" if index_var.get() else "auto",
                        "staging" if staging_configured and dest_var.get() == dest_labels["staging"] else "library")
        job.only_usernames, job.skip_usernames = only_usernames, skip_usernames
        job.force_new = force_var.get()
        job.folder_start_dates = {u: dict(f) for u, f in state["dates"].items()}  # type: ignore[union-attr]
        job.skip_usernames = tuple({*skip_usernames, *state["skip"]})  # type: ignore[misc]
        try:
            preview = service.preview(job, seed=seed or state["seed"])
        except ValueError as exc:
            info.set(str(exc))
            return
        state["preview"], state["seed"] = preview, preview.seed
        total_renamed = total_dups = skipped = 0
        for plan in preview.accounts:
            warned = plan_has_warning(plan)
            node = tree.insert("", tk.END, text=("⚠️ " if warned else "✅ ") + plan.username,
                               values=(account_status_text(plan), plan.reason or (t("rename.ref.index") + " · " if plan.reference == "INDEX" else "") + move_text(plan), "", ""), open=warned)
            skipped += plan.status == SKIPPED
            total_renamed += plan.renamed
            total_dups += plan.duplicated
            for action in plan.actions[:MAX_FILES_SHOWN]:
                kind = t("rename.kind.dup") if action.kind == "DUPLICATE" else t("rename.kind.rename")
                tree.insert(node, tk.END, text="", values=(kind, os.path.basename(action.old), os.path.basename(action.new), action.date))
            if len(plan.actions) > MAX_FILES_SHOWN:
                tree.insert(node, tk.END, text="", values=("...", t("rename.more", count=len(plan.actions) - MAX_FILES_SHOWN), "", ""))
            for folder in plan.pending:
                tree.insert(node, tk.END, text="", values=("⏳", t("rename.pend.row", reason=folder.reason, date=folder.suggested), "", ""))
            for blocker in plan.blockers if plan.status != SKIPPED else []:
                tree.insert(node, tk.END, text="", values=("⚠", t("rename.blocked.row", reason=blocker), "", ""))
            for note in [*plan.tree.warnings, *plan.tree.errors][:5]:
                tree.insert(node, tk.END, text="", values=("!", note, "", ""))
            if plan.move is not None and plan.move.status != "MOVED":
                tree.insert(node, tk.END, text="", values=("✖", plan.move.detail or t("rename.move.conflict"), "", ""))
        info.set(t("rename.dialog.summary", accounts=len(preview.accounts), renamed=total_renamed, dups=total_dups,
                   skipped=skipped, seed=preview.seed))
        run.configure(state="normal" if preview.runnable else "disabled")
        resolve_btn.configure(state="normal" if preview.pending else "disabled")
        if preview.pending and not state["asked"]:
            state["asked"] = True
            window.after(250, resolve_now)

    def resolve_now() -> None:
        current = state["preview"]
        if current is None or not current.pending:  # type: ignore[union-attr]
            return
        if resolve_pending(window, current):  # type: ignore[arg-type]
            state["dates"] = {u: dict(f) for u, f in current.job.folder_start_dates.items()}  # type: ignore[union-attr]
            state["skip"] = tuple(current.job.skip_usernames)  # type: ignore[union-attr]
            state["asked"] = False
            compute(state["seed"])  # type: ignore[arg-type]

    def show_detail(_event=None) -> None:
        chosen = tree.selection()
        if not chosen:
            return
        text = "\n".join(str(v) for v in tree.item(chosen[0], "values") if v not in ("", None))
        detail.delete("1.0", tk.END)
        detail.insert("1.0", (tree.item(chosen[0], "text") + "\n" if tree.item(chosen[0], "text") else "") + text)

    def copy_text(everything: bool) -> None:
        if everything:
            lines = []
            for node in tree.get_children():
                lines.append(tree.item(node, "text"))
                lines += ["    " + " | ".join(str(v) for v in tree.item(child, "values") if v) for child in tree.get_children(node)]
            text = "\n".join(lines)
        else:
            text = detail.get("1.0", tk.END).strip()
        window.clipboard_clear()
        window.clipboard_append(text)

    def block_edit(event):  # the detail box is read-only but selectable / copyable
        return None if (event.state & 0x4 and event.keysym.lower() in ("c", "a")) else "break"

    detail.bind("<Key>", block_edit)
    tree.bind("<<TreeviewSelect>>", show_detail)
    menu = tk.Menu(window, tearoff=False)
    menu.add_command(label=t("rename.copy.message"), command=lambda: (show_detail(), copy_text(False)))
    menu.add_command(label=t("rename.copy.all"), command=lambda: copy_text(True))
    tree.bind("<Button-3>", lambda e: (tree.selection_set(tree.identify_row(e.y)) if tree.identify_row(e.y) else None, menu.tk_popup(e.x_root, e.y_root)))
    tree.bind("<Control-c>", lambda _e: (show_detail(), copy_text(False)))

    def invalidate(*_args) -> None:
        """An option changed: the shown preview no longer matches what would run."""

        if state["preview"] is not None:
            state["preview"] = None
            run.configure(state="disabled")
            info.set(t("rename.dialog.recompute"))

    for var in (dedupe_var, move_var, index_var, dest_var, force_var):
        var.trace_add("write", invalidate)

    def execute() -> None:
        preview = state["preview"]
        if preview is None:
            return
        if preview.pending:
            resolve_now()  # choose the start dates first; the preview is recomputed and Execute pressed again
            return
        if not messagebox.askyesno(t("rename.dialog.title"), t("rename.dialog.confirm", seed=preview.seed), parent=window):
            return
        if not confirm_blocked(window, preview):
            return
        window.destroy()
        on_execute(preview)  # type: ignore[arg-type]

    ttk.Button(buttons, text=t("plan.cancel"), command=window.destroy).pack(side=tk.RIGHT, padx=(6, 0))
    run.configure(command=execute)
    run.pack(side=tk.RIGHT)
    bind_escape_close(window, on_close=window.destroy)
    if not Path(source_var.get()).is_dir():
        info.set(t("rename.dialog.no_source"))
    else:
        compute(None)
