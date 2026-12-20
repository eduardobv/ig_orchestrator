"""Run ``collect`` in a thread and hand the files (or the duplicates) over."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

BATCH_SECONDS = 0.5
JOIN_SECONDS = 2


class Collector(QObject):
    batch = Signal(int, object, int, int)  # token, new entries, folder N, of M
    finished = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, token: int, source: Callable[[Callable[[], bool]], object]) -> None:
        """``source(cancelled)`` yields ``(folder N, of M, files)``."""

        self.cancel()
        self._stop = stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(stop, token, source), daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        self._stop.set()

    def stop(self) -> None:
        """Cancel and wait: see ``Loader.stop``."""

        self.cancel()
        if self._thread is not None:
            self._thread.join(JOIN_SECONDS)

    def _run(self, stop: threading.Event, token: int, source) -> None:
        entries: list = []
        sent, number, total = time.monotonic(), 0, 0
        try:
            for number, total, found in source(stop.is_set):
                for entry in found:  # cached here, not while the interface sorts
                    entry.age, entry.key
                entries += found
                if entries and time.monotonic() - sent >= BATCH_SECONDS:
                    self.batch.emit(token, entries, number, total)
                    entries, sent = [], time.monotonic()
        finally:
            if not stop.is_set():
                self.batch.emit(token, entries, number, total)
                self.finished.emit(token)


class DuplicateSearch(QObject):
    """Read the folders into a ``duplicates.Finder`` in a thread."""

    progress = Signal(int, int, int, int)  # token, folder N, of M, files
    finished = Signal(int, object, str)  # token, duplicates.Result or None, error

    def __init__(self) -> None:
        super().__init__()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, token: int, source: Callable[[Callable[[], bool]], object], finder) -> None:
        self.cancel()
        self._stop = stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(stop, token, source, finder), daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        self._stop.set()

    def stop(self) -> None:
        self.cancel()
        if self._thread is not None:
            self._thread.join(JOIN_SECONDS)

    def _run(self, stop: threading.Event, token: int, source, finder) -> None:
        result, error, sent = None, "", time.monotonic()
        try:
            for number, total, found in source(stop.is_set):
                finder.add(found)
                if time.monotonic() - sent >= BATCH_SECONDS:
                    self.progress.emit(token, number, total, finder.files)
                    sent = time.monotonic()
            if not stop.is_set():
                self.progress.emit(token, 0, 0, finder.files)  # all read: grouping
                result = finder.result()
        except Exception as exc:  # noqa: BLE001 - shown in the window, never a dead search
            error = str(exc)
        if not stop.is_set():
            self.finished.emit(token, result, error)
