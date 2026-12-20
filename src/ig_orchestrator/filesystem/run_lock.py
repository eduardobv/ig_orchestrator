"""Mark that a batch execution is running, so other processes can ask.

Each execution keeps one locked file; the system releases the lock if the process
dies, so a crash never leaves the mark on.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from functools import wraps
from pathlib import Path

try:  # Windows
    import msvcrt

    def _lock(handle) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)

    def _unlock(handle) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)

except ImportError:
    import fcntl

    def _lock(handle) -> None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(handle) -> None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def lock_folder_for(download_folder: Path) -> Path:
    return Path(download_folder).parent / ".ig_ejecuciones"


def library_lock_folder(download_folder: Path) -> Path:
    """Apart from the batch marks: a batch downloads, it does not touch the library."""

    return Path(download_folder).parent / ".ig_biblioteca"


def marks_library(name: str):
    """For methods of the services (with ``conn``) that move library files: the media viewer
    does not delete in the library while one runs."""

    def decorate(method):
        @wraps(method)
        def wrapper(self, *args, **kwargs):
            try:
                row = self.conn.execute(
                    "SELECT path FROM path_roots WHERE code = 'TELEGRAM_DESKTOP'").fetchone()
            except sqlite3.Error:
                row = None
            folder = str(row[0]).strip() if row else ""
            marks = library_lock_folder(Path(folder)) if folder and Path(folder).is_dir() else None
            with execution_mark(marks, name):
                return method(self, *args, **kwargs)

        return wrapper

    return decorate


@contextmanager
def execution_mark(folder: Path | None, name: str = "") -> Iterator[None]:
    """Hold the mark while the block runs. Never stops the execution if it fails."""

    handle = path = None
    if folder is not None:
        try:
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{os.getpid()}{name}.lock"
            handle = path.open("a+b")
            _lock(handle)
        except OSError:
            if handle is not None:
                handle.close()
            handle = path = None
    try:
        yield
    finally:
        if handle is not None:
            try:
                _unlock(handle)
                handle.close()
                path.unlink()
            except OSError:
                pass


def execution_running(folder: Path) -> bool:
    try:
        marks = list(folder.glob("*.lock"))
    except OSError:
        return False
    for mark in marks:
        try:
            with mark.open("a+b") as handle:
                _lock(handle)
                _unlock(handle)
        except OSError:
            return True
        try:  # left behind by a process that died
            mark.unlink()
        except OSError:
            pass
    return False
