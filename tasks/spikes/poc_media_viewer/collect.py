"""Recorre muchas carpetas en un hilo y entrega lo encontrado por tandas."""

from __future__ import annotations

import threading
import time

from PySide6.QtCore import QObject, Signal

from data_source import DataSource


class DupFinder(QObject):
    progress = Signal(int, int, int)  # turno, hechos, total
    done = Signal(int, object)  # turno, {pkey: grupo}

    def __init__(self, source: DataSource) -> None:
        super().__init__()
        self.source = source
        self._stop = threading.Event()

    def start(self, token: int, entries: list, criterion: str) -> None:
        self.cancel()
        stop = self._stop = threading.Event()

        def run() -> None:
            last = 0.0

            def report(done: int, total: int) -> None:
                nonlocal last
                if time.perf_counter() - last > 0.4:
                    last = time.perf_counter()
                    self.progress.emit(token, done, total)

            groups = self.source.find_duplicates(entries, criterion, report, stop)
            if not stop.is_set():
                self.done.emit(token, groups)

        threading.Thread(target=run, daemon=True).start()

    def cancel(self) -> None:
        self._stop.set()


class Collector(QObject):
    batch = Signal(int, object, int, int, bool)  # turno, elementos, carpetas hechas, total, terminado

    def __init__(self, source: DataSource) -> None:
        super().__init__()
        self.source = source
        self._stop = threading.Event()

    def start(self, token: int, targets: list[tuple[str, str]], category: str) -> None:
        self.cancel()
        self._stop = threading.Event()
        threading.Thread(target=self._run, args=(self._stop, token, targets, category), daemon=True).start()

    def cancel(self) -> None:
        self._stop.set()

    def _run(self, stop, token, targets, category) -> None:
        pending, sent = [], time.perf_counter()
        for done, (path, label) in enumerate(targets, 1):
            if stop.is_set():
                return
            found = self.source.walk_category(path, label, category)
            for entry in found:
                entry.pkey, entry.fkey, entry.age  # calcular aquí y no en la ventana
            pending += found
            if time.perf_counter() - sent > 0.7:
                self.batch.emit(token, pending, done, len(targets), False)
                pending, sent = [], time.perf_counter()
        if not stop.is_set():
            self.batch.emit(token, pending, len(targets), len(targets), True)
