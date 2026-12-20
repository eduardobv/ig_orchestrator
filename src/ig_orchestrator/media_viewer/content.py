"""Identical content by hash, with the hashes remembered between searches (feat-uc2-41). No Qt.

Three stages so that few files are read whole: same size, then the hash of the first 64 KB,
then the hash of the whole file. Every hash is kept in ``media_hashes.sqlite`` with the size and
modification date it was computed for, so an unchanged file is never read twice, and a search
that is cancelled keeps what it had done. Nothing here writes next to the media.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from ig_orchestrator.media_viewer.files import path_key

HEAD_BYTES = 64 * 1024
CHUNK = 1 << 20
WORKERS = 2  # on a hard disk more threads only add seeks
BATCH = 32  # files per step: cancelling and the progress are checked between steps
SAVE_SECONDS = 2.0
FRESH_SECONDS = 30  # changed this recently: still being written, not read
MTIME_TOLERANCE = 1e-3

# (path, size, modification time, origin)
Record = tuple[str, int, float, str]
Row = tuple[int, float, "str | None", "str | None"]  # size, mtime, head, full

_SCHEMA = """
CREATE TABLE IF NOT EXISTS file_hashes (
    path TEXT NOT NULL PRIMARY KEY,   -- normalised absolute path
    size INTEGER NOT NULL,
    mtime REAL NOT NULL,
    head TEXT,                        -- first 64 KB
    full TEXT                         -- whole file
) WITHOUT ROWID
"""


class HashStore:
    """The cache. Use it in the thread that created it."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        try:
            self.connection = self._open()
        except sqlite3.DatabaseError:  # only a cache: start again rather than fail
            self.path.replace(self.path.with_name(self.path.name + ".bad"))
            self.connection = self._open()

    def _open(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=30)
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")
            connection.execute(_SCHEMA)
            connection.commit()
        except sqlite3.DatabaseError:
            connection.close()
            raise
        return connection

    def lookup(self, keys: list[str]) -> dict[str, Row]:
        found: dict[str, Row] = {}
        for start in range(0, len(keys), 500):
            part = keys[start:start + 500]
            rows = self.connection.execute(
                "SELECT path, size, mtime, head, full FROM file_hashes WHERE path IN (%s)"
                % ",".join("?" * len(part)), part)
            found.update({r[0]: (r[1], r[2], r[3], r[4]) for r in rows})
        return found

    def save(self, rows: list[tuple[str, int, float, str | None, str | None]]) -> None:
        if rows:
            with self.connection:
                self.connection.executemany(
                    "INSERT OR REPLACE INTO file_hashes (path, size, mtime, head, full)"
                    " VALUES (?, ?, ?, ?, ?)", rows)

    def forget(self, keys: list[str]) -> None:
        with self.connection:
            self.connection.executemany("DELETE FROM file_hashes WHERE path = ?", [(k,) for k in keys])

    def forget_under(self, folders: list[str]) -> None:
        """Everything below each folder (keys as ``path_key`` makes them): the folder moved."""

        with self.connection:
            for folder in folders:
                low = folder.rstrip("\\/") + os.sep
                high = low[:-1] + chr(ord(low[-1]) + 1)  # the keys that start with ``low``
                self.connection.execute("DELETE FROM file_hashes WHERE path >= ? AND path < ?", (low, high))

    def close(self) -> None:
        self.connection.close()


def hash_file(path: str, limit: int | None = None, cancelled: Callable[[], bool] = lambda: False,
              counter: list[int] | None = None) -> str | None:
    """Hash of the first ``limit`` bytes (all by default); ``None`` if cancelled. ``OSError`` if unreadable."""

    digest = hashlib.blake2b(digest_size=20)
    left = limit
    with open(path, "rb") as handle:
        while left is None or left > 0:
            chunk = handle.read(CHUNK if left is None else min(CHUNK, left))
            if not chunk:
                break
            digest.update(chunk)
            if counter is not None:
                counter[0] += len(chunk)
            if left is not None:
                left -= len(chunk)
            if cancelled():
                return None
    return digest.hexdigest()


@dataclass(frozen=True)
class HashPlan:
    """What comparing the content would read, before reading anything."""

    files: int = 0  # share their size with another file
    cached: int = 0  # whose hashes are already known
    bytes_min: int = 0  # only the 64 KB of each one
    bytes_max: int = 0  # all of them whole

    @property
    def to_read(self) -> int:
        return self.files - self.cached


def _same_size(records: list[Record]) -> list[Record]:
    sizes: dict[int, list[Record]] = {}
    for record in records:
        if record[1] > 0:
            sizes.setdefault(record[1], []).append(record)
    return sorted((r for group in sizes.values() if len(group) > 1 for r in group), key=lambda r: r[0])


def _valid(row: Row | None, record: Record) -> bool:
    return row is not None and row[0] == record[1] and abs(row[1] - record[2]) < MTIME_TOLERANCE


def plan(records: list[Record], store: HashStore) -> HashPlan:
    candidates = _same_size(records)
    rows = store.lookup([path_key(r[0]) for r in candidates])
    pending = [r for r in candidates if not (_valid(row := rows.get(path_key(r[0])), r) and row[3])]
    return HashPlan(
        len(candidates), len(candidates) - len(pending),
        sum(min(r[1], HEAD_BYTES) for r in pending), sum(r[1] for r in pending))


Progress = Callable[[int, int, int, int], None]  # stage, done, total, bytes read


class _Run:
    def __init__(self, store: HashStore, cancelled: Callable[[], bool], progress: Progress) -> None:
        self.store, self.cancelled, self.progress = store, cancelled, progress
        self.read = [0]
        self.unreadable = 0
        self._unsaved: list[tuple[str, int, float, str | None, str | None]] = []
        self._saved_at = time.monotonic()

    def keep(self, row: tuple[str, int, float, str | None, str | None] | None, force: bool = False) -> None:
        if row:
            self._unsaved.append(row)
        if self._unsaved and (force or time.monotonic() - self._saved_at >= SAVE_SECONDS):
            self.store.save(self._unsaved)
            self._unsaved, self._saved_at = [], time.monotonic()

    def digest(self, record: Record, limit: int | None) -> str | None:
        """``None``: cancelled or unreadable (``unreadable`` counts the second)."""

        try:
            return hash_file(record[0], limit, self.cancelled, self.read)
        except OSError:
            self.unreadable += 1
            return None


def compare(records: list[Record], store: HashStore, cancelled: Callable[[], bool] = lambda: False,
            progress: Progress = lambda *_: None, workers: int = WORKERS) -> tuple[dict[str, str], int] | None:
    """``({path key: hash of the whole file}, files that could not be read)`` for the files that share
    their size with another and also their first 64 KB; ``None`` if cancelled."""

    candidates = _same_size(records)
    keys = {r[0]: path_key(r[0]) for r in candidates}
    cache = store.lookup(list(keys.values()))
    run = _Run(store, cancelled, progress)
    heads: dict[str, str] = {}
    fulls: dict[str, str] = {}
    now = time.time()
    try:
        with ThreadPoolExecutor(workers) as pool:
            # stage 1: the first 64 KB
            todo = []
            for record in candidates:
                key, row = keys[record[0]], cache.get(keys[record[0]])
                if _valid(row, record) and row[2]:
                    heads[key] = row[2]
                    if row[3]:
                        fulls[key] = row[3]
                elif now - record[2] < FRESH_SECONDS:
                    run.unreadable += 1
                else:
                    todo.append(record)
            if not _stage(pool, run, 1, todo, HEAD_BYTES, keys, heads, fulls, len(candidates) - len(todo)):
                return None

            # stage 2: whole files, only where size and head agree
            groups: dict[tuple[int, str], list[Record]] = {}
            for record in candidates:
                if (head := heads.get(keys[record[0]])) is not None:
                    groups.setdefault((record[1], head), []).append(record)
            same = [r for g in groups.values() if len(g) > 1 for r in g]
            todo = []
            for record in same:
                key = keys[record[0]]
                if key in fulls:
                    continue
                if record[1] <= HEAD_BYTES:  # the head was the whole file
                    fulls[key] = heads[key]
                    run.keep((key, record[1], record[2], heads[key], heads[key]))
                else:
                    todo.append(record)
            if not _stage(pool, run, 2, todo, None, keys, heads, fulls, len(same) - len(todo)):
                return None
    finally:
        run.keep(None, force=True)  # what was computed stays, also when cancelled
    return {k: v for k, v in fulls.items() if k in {keys[r[0]] for r in same}}, run.unreadable


def _stage(pool, run: _Run, stage: int, todo: list[Record], limit: int | None, keys, heads, fulls,
           already: int) -> bool:
    total, done = len(todo) + already, already
    run.progress(stage, done, total, run.read[0])
    for start in range(0, len(todo), BATCH):
        if run.cancelled():
            return False
        step = todo[start:start + BATCH]
        for record, digest in zip(step, pool.map(lambda r: run.digest(r, limit), step)):
            if digest is None:
                if run.cancelled():
                    return False
                continue
            key = keys[record[0]]
            if stage == 1:
                heads[key] = digest
                full = digest if record[1] <= HEAD_BYTES else None
                if full:
                    fulls[key] = full
                run.keep((key, record[1], record[2], digest, full))
            else:
                fulls[key] = digest
                run.keep((key, record[1], record[2], heads.get(key), digest))
        done += len(step)
        run.progress(stage, done, total, run.read[0])
    return True
