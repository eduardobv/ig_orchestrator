"""Run ``collect`` in a thread and hand the files (or the duplicates) over."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ig_orchestrator.media_viewer.duplicates import CONTENT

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
    """Read the folders into a ``duplicates.Finder`` in a thread; for the content, then (once the
    user agreed) compare it in another."""

    progress = Signal(int, int, int, int)  # token, folder N, of M, files
    planned = Signal(int, object, str)  # token, content.HashPlan, error: the folders were read
    hashing = Signal(int, int, int, int, int)  # token, stage, done, of, bytes read
    finished = Signal(int, object, str)  # token, duplicates.Result or None, error

    def __init__(self) -> None:
        super().__init__()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, token: int, source: Callable[[Callable[[], bool]], object], finder,
              store: Path | None = None) -> None:
        """``store``: where the hashes are kept (needed for the content)."""

        self._launch(self._read, token, source, finder, store)

    def compare(self, token: int, finder, store: Path) -> None:
        """After ``planned``: read the files and finish."""

        self._launch(self._compare, token, finder, store)

    def _launch(self, target, token: int, *args) -> None:
        self.cancel()
        self._stop = stop = threading.Event()
        self._thread = threading.Thread(target=target, args=(stop, token, *args), daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        self._stop.set()

    def stop(self) -> None:
        self.cancel()
        if self._thread is not None:
            self._thread.join(JOIN_SECONDS)

    def _read(self, stop: threading.Event, token: int, source, finder, store) -> None:
        result, plan, error, sent = None, None, "", time.monotonic()
        try:
            for number, total, found in source(stop.is_set):
                finder.add(found)
                if time.monotonic() - sent >= BATCH_SECONDS:
                    self.progress.emit(token, number, total, finder.files)
                    sent = time.monotonic()
            if not stop.is_set():
                if finder.criterion == CONTENT:
                    plan = finder.plan(store)
                else:
                    self.progress.emit(token, 0, 0, finder.files)  # all read: grouping
                    result = finder.result()
        except Exception as exc:  # noqa: BLE001 - shown in the window, never a dead search
            error = str(exc)
        if stop.is_set():
            return
        if plan is not None or (error and finder.criterion == CONTENT):
            self.planned.emit(token, plan, error)
        else:
            self.finished.emit(token, result, error)

    def _compare(self, stop: threading.Event, token: int, finder, store) -> None:
        result, error = None, ""
        try:
            if finder.hash(store, stop.is_set,
                           lambda stage, done, total, read: self.hashing.emit(token, stage, done, total, read)):
                self.progress.emit(token, 0, 0, finder.files)
                result = finder.result()
        except Exception as exc:  # noqa: BLE001
            error = str(exc)
        if not stop.is_set():
            self.finished.emit(token, result, error)
