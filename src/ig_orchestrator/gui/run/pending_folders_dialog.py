"""Dialog: folders without a dated reference need a start date (feat-run-43).

Cases 1 and 3 of the rename: the destination folder has no file named ``AAAA-MM-DD HH.MM.SS id_owner.ext``. The user
picks, per folder, the date from which its files are treated as new (a date is suggested from the media ids), or
leaves the account out. Nothing is renamed or moved behind the user's back.
"""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import bind_escape_close
from ig_orchestrator.renaming import RenamePreview


def _valid_date(text: str) -> bool:
    try:
        datetime.strptime(text.strip(), "%Y-%m-%d")
    except ValueError:
        return False
    return True


def apply_decisions(job, dates: dict[str, dict[str, str]], skipped: set[str]) -> None:
    """Store the user's choices in the rename job (merged with earlier ones)."""

    for user, folders in dates.items():
        job.folder_start_dates.setdefault(user, {}).update(folders)
    job.skip_usernames = tuple(sorted({*job.skip_usernames, *skipped}))


def resolve_pending(parent: tk.Misc, preview: RenamePreview) -> bool:
    """Show the pending folders of *preview*; True when the user confirmed (choices are stored in ``preview.job``)."""

    rows = [(plan, pending) for plan in preview.pending for pending in plan.pending]
    if not rows:
        return True
    window = tk.Toplevel(parent)
    window.title(t("rename.pend.title"))
    window.geometry("1000x560")
    window.minsize(820, 460)
    window.transient(parent)
    window.grab_set()
    window.columnconfigure(0, weight=1)
    window.rowconfigure(1, weight=1)
    ttk.Label(window, text=t("rename.pend.intro"), wraplength=940, justify="left", padding=10).grid(
        row=0, column=0, columnspan=2, sticky="w"
    )
    columns = ("folder", "files", "date", "source", "skip")
    tree = ttk.Treeview(window, columns=columns, show="tree headings", selectmode="browse")
    tree.heading("#0", text=t("rename.col.account"))
    tree.column("#0", width=170)
    for column, width in zip(columns, (200, 70, 110, 110, 80), strict=True):
        tree.heading(column, text=t(f"rename.pend.col.{column}"))
        tree.column(column, width=width, anchor="w")
    tree.grid(row=1, column=0, sticky="nsew", padx=(10, 0))
    scroll = ttk.Scrollbar(window, orient=tk.VERTICAL, command=tree.yview)
    scroll.grid(row=1, column=1, sticky="ns")
    tree.configure(yscrollcommand=scroll.set)

    state = {
        str(i): {"date": pending.suggested, "skip": False}
        for i, (_plan, pending) in enumerate(rows)
    }
    box = ttk.LabelFrame(window, text=t("rename.pend.edit"), padding=8)
    box.grid(row=2, column=0, columnspan=2, sticky="ew", padx=10, pady=8)
    box.columnconfigure(1, weight=1)
    date_var, skip_var = tk.StringVar(), tk.BooleanVar()
    ttk.Label(box, text=t("rename.pend.start_date")).grid(row=0, column=0, sticky="w")
    date_entry = ttk.Entry(box, textvariable=date_var, width=14)
    date_entry.grid(row=0, column=1, sticky="w", padx=6)
    ttk.Checkbutton(box, text=t("rename.pend.skip"), variable=skip_var).grid(row=0, column=2, padx=12)
    ttk.Button(box, text=t("rename.pend.apply_all"), command=lambda: apply_all()).grid(row=0, column=3, padx=6)
    reason = tk.Text(box, height=4, wrap="word", relief="flat", background=window.cget("background"))
    reason.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(8, 0))

    def refresh(iid: str) -> None:
        plan, pending = rows[int(iid)]
        item = state[iid]
        tree.item(iid, values=(
            pending.label, pending.count, item["date"], t(f"rename.pend.source.{pending.source}"),
            "✔" if item["skip"] else "",
        ))

    for i, (plan, pending) in enumerate(rows):
        tree.insert("", tk.END, iid=str(i), text=plan.username)
        refresh(str(i))

    loading = {"on": False}

    def show_reason(text: str) -> None:
        reason.configure(state="normal")
        reason.delete("1.0", tk.END)
        reason.insert("1.0", text)

        def block(event):  # read-only but selectable/copyable
            return None if (event.state & 0x4 and event.keysym.lower() in ("c", "a")) else "break"

        reason.bind("<Key>", block)

    def on_select(_event=None) -> None:
        chosen = tree.selection()
        if not chosen:
            return
        item = state[chosen[0]]
        loading["on"] = True
        date_var.set(item["date"])
        skip_var.set(item["skip"])
        loading["on"] = False
        show_reason(rows[int(chosen[0])][1].reason)

    def on_edit(*_args) -> None:
        chosen = tree.selection()
        if loading["on"] or not chosen:
            return
        state[chosen[0]]["date"], state[chosen[0]]["skip"] = date_var.get().strip(), skip_var.get()
        refresh(chosen[0])

    date_var.trace_add("write", on_edit)
    skip_var.trace_add("write", on_edit)
    tree.bind("<<TreeviewSelect>>", on_select)

    def apply_all() -> None:
        value = date_var.get().strip()
        for iid in state:
            state[iid]["date"] = value
            refresh(iid)

    result = {"ok": False}

    def accept() -> None:
        bad = [f"@{rows[int(i)][0].username} · {rows[int(i)][1].label}" for i, s in state.items()
               if not s["skip"] and not _valid_date(s["date"])]
        if bad:
            messagebox.showwarning(t("rename.pend.title"), t("rename.pend.bad_date", lines="\n".join(bad[:12])), parent=window)
            return
        dates: dict[str, dict[str, str]] = {}
        skipped: set[str] = set()
        for iid, item in state.items():
            plan, pending = rows[int(iid)]
            if item["skip"]:
                skipped.add(plan.username)
            else:
                dates.setdefault(plan.username.casefold(), {})[pending.rel] = item["date"]
        apply_decisions(preview.job, dates, skipped)
        result["ok"] = True
        window.destroy()

    buttons = ttk.Frame(window, padding=(10, 0, 10, 10))
    buttons.grid(row=3, column=0, columnspan=2, sticky="e")
    ttk.Button(buttons, text=t("plan.cancel"), command=window.destroy).pack(side=tk.RIGHT, padx=(6, 0))
    ttk.Button(buttons, text=t("rename.pend.accept"), command=accept).pack(side=tk.RIGHT)
    bind_escape_close(window, on_close=window.destroy)
    tree.selection_set("0")
    on_select()
    parent.wait_window(window)
    return result["ok"]
