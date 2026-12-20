"""Live refresh: tell the window that something changed under the root."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

REFRESH_MS = 800
_EVENTS = {"created", "deleted", "modified", "moved"}


class _Handler(FileSystemEventHandler):
    def __init__(self, notify) -> None:
        self._notify = notify

    def on_any_event(self, event) -> None:
        if event.event_type in _EVENTS:
            self._notify()


class FolderWatcher(QObject):
    changed = Signal()  # at most once every REFRESH_MS, also during long downloads
    _event = Signal()

    def __init__(self, root: Path) -> None:
        super().__init__()
        self._timer = QTimer(self, singleShot=True, interval=REFRESH_MS)
        self._timer.timeout.connect(self.changed.emit)
        self._event.connect(self._schedule)  # queued: emitted from the observer thread
        self._observer = None
        if root.is_dir():
            observer = Observer()
            observer.schedule(_Handler(self._event.emit), str(root), recursive=True)
            observer.start()
            self._observer = observer

    def _schedule(self) -> None:
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=2)
            self._observer = None
