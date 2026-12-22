"""Mixin: publish finished batches as a package (manual dialog + automatic after a run)."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from ig_orchestrator.exchange import downloaded
from ig_orchestrator.db import connect
from ig_orchestrator.db.instances_repository import InstanceRepository
from ig_orchestrator.exchange.loose_stories import find_loose_stories
from ig_orchestrator.exchange.publish_update import (
    UpdateResult,
    find_published_package,
    update_published_package,
)
from ig_orchestrator.exchange.publish import (
    PublishResult,
    local_exchange_root,
    publish_batches,
    pending_url_counts,
    read_publish_settings,
    split_by_pending,
    unpublished_batches,
)
from ig_orchestrator.gui.batch_queue_service import BatchQueueError, get_queue
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import bind_escape_close


def describe_result(result: PublishResult) -> str:
    if result.ok:
        text = t("publish.done", accounts=result.accounts, files=result.files, path=result.path)
        if result.missing_accounts:
            text += "\n" + t("publish.missing", names=", ".join(result.missing_accounts[:10]))
        if result.loose_accounts:
            text += "\n" + t("publish.loose", accounts=result.loose_accounts)
        return text
    return t("publish.failed", error=result.error)


class PublishDialogMixin:
    # ------------------------------------------------------------ plumbing
    def _publish_context(self) -> tuple[Path, str] | None:
        root = local_exchange_root(self.connection)
        if root is None:
            return None
        local = InstanceRepository(self.connection).get_local()
        return root, (local.name if local is not None else "inst")

    def _run_publish_async(self, batch_ids: list[int], mode: str, on_done) -> None:
        """Publish in a worker thread (own DB connection); ``on_done(result)`` runs on the Tk thread."""

        context = self._publish_context()
        if context is None:
            on_done(PublishResult(error=t("publish.no_exchange")))
            return
        root, instance = context
        results: queue.Queue = queue.Queue()
        gui_db = Path(self.settings.sqlite_gui_db_path)
        working = Path(self.settings.working_folder)

        def work() -> None:
            try:
                connection = connect(gui_db)
                try:
                    results.put(publish_batches(connection, batch_ids, working, root, instance=instance, mode=mode))
                finally:
                    connection.close()
            except Exception as exc:  # noqa: BLE001 - shown to the user
                results.put(PublishResult(error=str(exc)))

        def poll() -> None:
            try:
                result = results.get_nowait()
            except queue.Empty:
                self.root.after(300, poll)
                return
            on_done(result)

        threading.Thread(target=work, name="exchange-publish", daemon=True).start()
        self.root.after(300, poll)

    # ------------------------------------------- update a published package
    def _offer_publish_update(self, batch_id: int | None, username: str) -> None:
        """After completing an account on a WORKER: offer to add its new files to the package already
        published for that batch (feat-gui-38). Silent when there is nothing to offer."""

        if batch_id is None or not username:
            return
        try:
            local = InstanceRepository(self.connection).get_local()
            if local is None or local.role != "WORKER" or self._publish_context() is None:
                return
            package = find_published_package(self.connection, int(batch_id))
            _auto, mode = read_publish_settings(self.connection)
        except Exception:  # noqa: BLE001 - never break the completion flow
            return
        if package is None:
            return
        if not messagebox.askyesno(
            t("publish.update.title"),
            t("publish.update.ask", user=username, package=package.path.name),
            parent=self.root,
        ):
            return
        gui_db = Path(self.settings.sqlite_gui_db_path)
        working = Path(self.settings.working_folder)
        results: queue.Queue = queue.Queue()

        def work() -> None:
            try:
                connection = connect(gui_db)
                try:
                    results.put(update_published_package(connection, package, username, working, mode=mode))
                finally:
                    connection.close()
            except Exception as exc:  # noqa: BLE001 - shown to the user
                results.put(UpdateResult(username=username, package_name=package.path.name, error=str(exc)))

        def poll() -> None:
            try:
                result = results.get_nowait()
            except queue.Empty:
                self.root.after(300, poll)
                return
            text = result.message()
            self._write_console(f"[Publish] {text}\n")
            self._set_status(text)
            if result.ok:
                messagebox.showinfo(t("publish.update.title"), text, parent=self.root)
            elif result.nothing_new:
                messagebox.showinfo(t("publish.update.title"), text, parent=self.root)
            else:
                messagebox.showwarning(t("publish.update.title"), text, parent=self.root)

        self._write_console(t("publish.update.running", user=username, package=package.path.name) + "\n")
        threading.Thread(target=work, name="exchange-publish-update", daemon=True).start()
        self.root.after(300, poll)

    def _loose_stories(self) -> list:
        """Stories of this worker that no batch carries (feat-uc4-14); ``[]`` when they cannot be listed."""

        try:
            return find_loose_stories(self.connection, Path(self.settings.working_folder))
        except Exception:  # noqa: BLE001 - never break the run or scan flow
            return []

    # ----------------------------------------------------------- automatic
    def _auto_publish_after_run(self, batch_ids: list[int]) -> None:
        """After a successful run or a Chrome scan (``[]``) on a WORKER instance with auto-publish on.
        Never blocks the next batch."""

        # feat-uc4-16: the main instance resends its state with the stories just downloaded (worker thread)
        getattr(self, "_auto_discards", lambda: None)()
        sent, _applied = downloaded.auto_downloaded(self.connection)  # feat-uc4-15: with or without auto-publish
        if sent is not None:
            self._write_console(t("downloaded.sent", count=sent) + "\n")
        try:
            auto, mode = read_publish_settings(self.connection)
        except Exception:  # noqa: BLE001 - never break the run flow
            return
        if not auto:
            return
        publishable = {b for b, _n, _s in unpublished_batches(self.connection)}
        pending = [b for b in batch_ids if b in publishable]
        if not pending and not self._loose_stories():
            return
        try:
            pending, blocked, limit = split_by_pending(self.connection, pending)
        except Exception:  # noqa: BLE001 - without the count, do not publish a possibly unfinished batch
            self._write_console(t("publish.auto.check_failed") + "\n")
            return
        for batch_id, count in blocked.items():
            text = t("publish.auto.blocked", batch=batch_id, pending=count, limit=limit)
            self._write_console(text + "\n")
            self._set_status(text)
        if not pending and not self._loose_stories():
            return
        self._write_console(f"Publicando {len(pending)} lote(s) en la carpeta compartida…\n")

        def done(result: PublishResult) -> None:
            self._write_console(describe_result(result) + "\n")
            self._set_status(describe_result(result).splitlines()[0])

        self._run_publish_async(pending, mode, done)

    # -------------------------------------------------------------- manual
    def _open_publish_dialog(self) -> None:
        if self._publish_context() is None:
            messagebox.showinfo(t("publish.title"), t("publish.no_exchange"), parent=self.root)
            return
        batches = unpublished_batches(self.connection)
        loose = self._loose_stories()
        if not batches and not loose:
            messagebox.showinfo(t("publish.title"), t("publish.none"), parent=self.root)
            return
        _auto, default_mode = read_publish_settings(self.connection)
        window = tk.Toplevel(self.root)
        window.title(t("publish.title"))
        window.geometry("620x420")
        window.transient(self.root)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        ttk.Label(frame, text=t("publish.hint"), wraplength=580, justify="left").grid(row=0, column=0, sticky="w")
        columns = ("id", "name", "status", "pending")
        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="extended")
        for column, width in zip(columns, (60, 320, 120, 90), strict=True):
            tree.heading(column, text=t(f"publish.col.{column}"))
            tree.column(column, width=width, anchor="w")
        pending_counts = pending_url_counts(self.connection, [b for b, _n, _s in batches])
        for batch_id, name, status in batches:
            tree.insert(
                "", tk.END, iid=str(batch_id), values=(batch_id, name, status, pending_counts.get(batch_id, 0))
            )
        tree.grid(row=1, column=0, sticky="nsew", pady=8)
        tree.selection_set(tree.get_children()[:1])
        mode_var = tk.StringVar(value=default_mode)
        options = ttk.Frame(frame)
        options.grid(row=2, column=0, sticky="w")
        ttk.Label(options, text=t("publish.mode")).pack(side=tk.LEFT)
        ttk.Radiobutton(options, text=t("publish.mode_move"), value="MOVE", variable=mode_var).pack(side=tk.LEFT, padx=8)
        ttk.Radiobutton(options, text=t("publish.mode_copy"), value="COPY", variable=mode_var).pack(side=tk.LEFT)
        status_var = tk.StringVar(value=t(
            "publish.loose_waiting", accounts=len(loose), files=sum(len(item.files) for item in loose)
        ) if loose else "")
        ttk.Label(frame, textvariable=status_var, wraplength=580, justify="left").grid(row=3, column=0, sticky="w", pady=(8, 0))
        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, sticky="e", pady=(10, 0))
        run = ttk.Button(buttons, text=t("publish.run"))

        def _publish() -> None:
            ids = [int(i) for i in tree.selection()]
            if not ids and not loose:
                messagebox.showinfo(t("publish.title"), t("publish.nothing_selected"), parent=window)
                return
            unfinished = {
                batch_id: count
                for batch_id, count in pending_url_counts(self.connection, ids).items()
                if count > 0
            }
            if unfinished and not messagebox.askyesno(
                t("publish.title"),
                t(
                    "publish.confirm_pending",
                    detail="\n".join(
                        t("publish.confirm_pending_line", batch=batch_id, pending=count)
                        for batch_id, count in unfinished.items()
                    ),
                ),
                icon="warning",
                default="no",
                parent=window,
            ):
                return
            run.configure(state="disabled")
            status_var.set("…")

            def done(result: PublishResult) -> None:
                text = describe_result(result)
                self._write_console(text + "\n")
                try:
                    status_var.set(text)
                    if result.ok:
                        loose.clear()
                    run.configure(state="normal")
                    if result.ok:
                        for iid in ids:
                            if tree.exists(str(iid)):
                                tree.delete(str(iid))
                except tk.TclError:
                    pass

            self._run_publish_async(ids, mode_var.get(), done)

        run.configure(command=_publish)
        run.pack(side=tk.RIGHT)
        ttk.Button(buttons, text=t("audit.close"), command=window.destroy).pack(side=tk.RIGHT, padx=(0, 8))
        bind_escape_close(window, on_close=window.destroy)
