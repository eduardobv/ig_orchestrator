"""Mixin: Lote -> Intercambio y almacén -> Descartes entre instancias (feat-uc4-10)."""

from __future__ import annotations

import json
import queue
import sqlite3
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk

from ig_orchestrator.db import connect
from ig_orchestrator.db.instances_repository import InstanceRepository
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.exchange import discard_sync as sync
from ig_orchestrator.exchange import scan_state
from ig_orchestrator.exchange.publish import local_exchange_root
from ig_orchestrator.exchange import downloaded
from ig_orchestrator.gui.exchange.scan_state_dialog import describe_auto_scan_state
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import bind_escape_close


def _local_date(text: str) -> str:
    try:
        return f"{datetime.fromisoformat(text).astimezone():%Y-%m-%d %H:%M}"
    except ValueError:
        return text


def describe_discards(connection, working: Path) -> tuple[list[str], str]:
    """``(lines, action)``; ``action`` is ``"send"``, ``"apply"`` or ``""``. Reads disk and share."""

    local = InstanceRepository(connection).get_local()
    if local is None:
        return [t("discards.error.no_instance")], ""
    if local.role == "MAIN":
        lines = [t("discards.main", name=local.name)]
        snapshot = sync.build_snapshot(connection, working)
        lines.append(t("discards.to_send", count=snapshot.count))
        if snapshot.present:
            lines.append(t("discards.present", count=snapshot.present))
        workers = sync.targets(connection)
        lines += [t("discards.target", name=w.name, path=w.exchange_path) for w in workers]
        sent = sync.read_setting(connection, sync.SENT_SETTING)
        if sent:
            data = json.loads(sent)
            lines.append(t("discards.last_sent", date=_local_date(data["at"]), count=data["count"],
                           names=", ".join(data["to"])))
        else:
            lines.append(t("discards.never_sent"))
        if not workers:
            return [*lines, t("discards.error.no_exchange")], ""
        return lines, "send"
    lines = [t("discards.worker", name=local.name)]
    try:
        items = sync.incoming_discards(connection)
    except sync.DiscardSyncError as exc:
        return [*lines, t(f"discards.error.{exc.code}")], ""
    if not items:
        lines.append(t("discards.none_incoming"))
    for item in items:
        if item.status == sync.INVALID:
            lines.append(t("discards.invalid", name=item.path.name))
            continue
        lines.append(t("discards.incoming", source=item.source, date=_local_date(item.generated_at),
                       count=item.received, added=item.added, removed=item.removed))
        if item.unassigned:
            lines.append(t("discards.unassigned", count=item.unassigned))
        lines.append(t(f"discards.status.{item.status}"))
    return lines, "apply" if any(i.applicable for i in items) else ""


def run_discards(connection, working: Path, action: str) -> list[str]:
    try:
        if action == "send":
            result = sync.send_discards(connection, working)
            lines = [t("discards.send_error", target=error) for error in result.errors]
            if result.written:
                lines.insert(0, t("discards.sent", count=result.count, names=", ".join(result.written)))
            return lines
        applied = [i for i in sync.apply_discards(connection) if i.applicable]
    except sync.DiscardSyncError as exc:
        return [t(f"discards.error.{exc.code}")]
    return [
        t("discards.applied", source=i.source, count=i.received, added=i.added, removed=i.removed)
        for i in applied
    ] or [t("discards.nothing_applied")]


def auto_discards_role(connection) -> str:
    """``"main"`` (has where to send), ``"worker"`` (has where to read) or ``""``. Database only."""

    try:
        if not is_gui_schema(connection):
            return ""
        local = InstanceRepository(connection).get_local()
        if local is None:
            return ""
        if local.role == "MAIN":
            return "main" if sync.targets(connection) else ""
        return "worker" if local_exchange_root(connection) is not None else ""
    except sqlite3.Error:
        return ""


def describe_auto(result: sync.AutoResult) -> list[str]:
    lines = []
    if result.sent is not None:
        lines += [t("discards.send_error", target=error) for error in result.sent.errors]
        if result.sent.written:
            lines.append(t("discards.sent", count=result.sent.count, names=", ".join(result.sent.written)))
    lines += [
        t("discards.applied", source=i.source, count=i.received, added=i.added, removed=i.removed)
        for i in result.applied
    ]
    if result.error:
        lines.append(t("discards.auto_failed", error=result.error))
    return lines


class DiscardsDialogMixin:
    # ------------------------------------------------------------ automatic (feat-uc4-11)
    def _auto_discards(self, then=None) -> None:
        """Send or apply on a worker thread; ``then()`` runs on the Tk thread when it ends."""

        if not auto_discards_role(self.connection):
            if then is not None:
                then()
            return
        database = self.connection.execute("PRAGMA database_list").fetchone()[2]
        working = Path(self.settings.working_folder)
        results: queue.Queue = queue.Queue()

        def work() -> None:
            try:
                connection = connect(database)
                try:
                    results.put((
                        sync.auto_sync(connection, working),
                        scan_state.auto_scan_state(connection, working),
                        downloaded.auto_downloaded(connection),
                    ))
                finally:
                    connection.close()
            except Exception as exc:  # noqa: BLE001 - never break what triggered it
                results.put((sync.AutoResult(error=str(exc)), scan_state.AutoResult(), (None, [])))

        def poll() -> None:
            try:
                discards, state, (sent, applied) = results.get_nowait()
            except queue.Empty:
                self.root.after(150, poll)
                return
            lines = describe_auto(discards) + describe_auto_scan_state(state)
            if sent is not None:
                lines.append(t("downloaded.sent", count=sent))
            lines += [t("downloaded.applied", source=source, count=count) for source, count in applied]
            if lines:
                self._write_console("\n".join(lines) + "\n")
            if then is not None:
                then()

        threading.Thread(target=work, name="discards-auto", daemon=True).start()
        self.root.after(150, poll)

    def _discards_before_scan(self, then) -> None:
        """A worker applies what it received before preparing a scan; MAIN does not wait."""

        if auto_discards_role(self.connection) == "worker":
            self._auto_discards(then)
        else:
            then()

    # ------------------------------------------------------------ window
    def _open_discards_dialog(self) -> None:
        self._open_sync_window("_discards_window", "discards.title", describe_discards, run_discards)

    def _open_sync_window(self, attribute: str, title_key: str, describe, run) -> None:
        """One window per exchange file: what is there, *Send now* / *Apply now* and *Refresh*."""

        existing = getattr(self, attribute, None)
        if existing is not None and existing.winfo_exists():
            existing.lift()
            return
        window = tk.Toplevel(self.root)
        setattr(self, attribute, window)
        window.title(t(title_key))
        window.geometry("640x320")
        window.transient(self.root)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)
        text = tk.StringVar(value=t("discards.working"))
        label = ttk.Label(frame, textvariable=text, justify=tk.LEFT, anchor=tk.NW, wraplength=610)
        buttons = ttk.Frame(frame)
        buttons.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))
        label.pack(fill=tk.BOTH, expand=True)
        ttk.Button(buttons, text=t("discards.close"), command=window.destroy).pack(side=tk.RIGHT)
        refresh = ttk.Button(buttons, text=t("discards.refresh"))
        refresh.pack(side=tk.RIGHT, padx=(0, 6))
        action_button = ttk.Button(buttons, text=t("discards.send"), state=tk.DISABLED)
        action_button.pack(side=tk.LEFT)
        results: queue.Queue = queue.Queue()
        gui_db = Path(self.settings.sqlite_gui_db_path)
        working = Path(self.settings.working_folder)

        def start(action: str = "") -> None:
            """Run the action (if any) and describe the state, on a worker with its own connection."""

            text.set(t("discards.working"))
            refresh.configure(state=tk.DISABLED)
            action_button.configure(state=tk.DISABLED)

            def work() -> None:
                try:
                    connection = connect(gui_db)
                    try:
                        done = run(connection, working, action) if action else []
                        lines, next_action = describe(connection, working)
                    finally:
                        connection.close()
                    results.put((done, lines, next_action))
                except Exception as exc:  # noqa: BLE001 - shown to the user
                    results.put(([], [str(exc)], ""))

            threading.Thread(target=work, name="exchange-sync", daemon=True).start()
            window.after(150, poll)

        def poll() -> None:
            try:
                done, lines, next_action = results.get_nowait()
            except queue.Empty:
                window.after(150, poll)
                return
            if done:
                self._write_console("\n".join(done) + "\n")
                lines = [*done, "", *lines]
            text.set("\n".join(lines))
            refresh.configure(state=tk.NORMAL)
            if next_action:
                action_button.configure(
                    text=t(f"discards.{next_action}"), state=tk.NORMAL, command=lambda: start(next_action))

        refresh.configure(command=start)
        bind_escape_close(window)
        start()
