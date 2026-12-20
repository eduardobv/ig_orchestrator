"""Run ``collect`` in a thread and hand the files over in batches."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

BATCH_SECONDS = 0.5


class Collector(QObject):
    batch = Signal(int, object, int, int)  # token, new entries, folder N, of M
    finished = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self._stop = threading.Event()

    def start(self, token: int, source: Callable[[Callable[[], bool]], object]) -> None:
        """``source(cancelled)`` yields ``(folder N, of M, files)``."""

        self.cancel()
        self._stop = stop = threading.Event()
        threading.Thread(target=self._run, args=(stop, token, source), daemon=True).start()

    def cancel(self) -> None:
        self._stop.set()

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
