"""Bring the index and counters of some accounts up to date, away from the interface."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from ig_orchestrator.db.connection import connect
from ig_orchestrator.library.scanner import LibraryScanner

DELAY_MS = 1500  # several deletions in a row are listed once


class Reindexer(QObject):
    done = Signal(str)  # error text, empty when it went well

    def __init__(self, database: Path, library: Path) -> None:
        super().__init__()
        self.database, self.library = database, library
        self._pending: set[int] = set()
        self._thread: threading.Thread | None = None
        self._timer = QTimer(self, singleShot=True, interval=DELAY_MS)
        self._timer.timeout.connect(self._start)

    def schedule(self, account_ids: set[int]) -> None:
        if account_ids:
            self._pending |= account_ids
            self._timer.start()

    def busy(self) -> bool:
        return bool(self._pending) or (self._thread is not None and self._thread.is_alive())

    def _start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            self._timer.start()
            return
        ids, self._pending = list(self._pending), set()
        if ids:
            self._thread = threading.Thread(target=self._run, args=(ids,))
            self._thread.start()

    def _run(self, ids: list[int]) -> None:
        error = ""
        try:
            connection = connect(self.database)
            try:
                LibraryScanner(connection, root=str(self.library)).refresh_accounts(ids)
            finally:
                connection.close()
        except (sqlite3.Error, OSError) as exc:  # the next disk sync of the app fixes it
            error = str(exc)
        self.done.emit(error)

    def finish(self) -> None:
        """On close: nothing is left half done."""

        self._timer.stop()
        self._start()
        if self._thread is not None:
            self._thread.join()
