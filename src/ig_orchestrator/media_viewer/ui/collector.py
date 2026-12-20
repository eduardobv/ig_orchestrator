"""Run ``collect`` in a thread and hand the files over in batches."""

from __future__ import annotations

import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ig_orchestrator.media_viewer.collect import collect

BATCH_SECONDS = 0.5


class Collector(QObject):
    batch = Signal(int, object, int, int)  # token, new entries, folder N, of M
    finished = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self._stop = threading.Event()

    def start(self, token: int, folders: list[Path], category: str, root: Path) -> None:
        self.cancel()
        self._stop = stop = threading.Event()
        threading.Thread(target=self._run, args=(stop, token, folders, category, root), daemon=True).start()

    def cancel(self) -> None:
        self._stop.set()

    def _run(self, stop: threading.Event, token: int, folders: list[Path], category: str, root: Path) -> None:
        entries: list = []
        sent, number, total = time.monotonic(), 0, 0
        try:
            for number, total, found in collect(folders, category, root, stop.is_set):
                entries += found
                if entries and time.monotonic() - sent >= BATCH_SECONDS:
                    self.batch.emit(token, entries, number, total)
                    entries, sent = [], time.monotonic()
        finally:
            if not stop.is_set():
                self.batch.emit(token, entries, number, total)
                self.finished.emit(token)
