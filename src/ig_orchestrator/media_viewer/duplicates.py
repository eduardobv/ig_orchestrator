"""Duplicate photos and videos by media id or by size and extension (feat-uc2-39). No Qt.

Writes nothing: ``review`` says what of a selection may go to the trash (feat-uc2-40). Only the files that end up in a group become entries: the whole library has
hundreds of thousands, so the rest are kept as small records while the folders are read.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from ig_orchestrator.media_viewer import content
from ig_orchestrator.media_viewer.files import Entry, file_extension, file_kind, media_id_of, path_key

MEDIA_ID, SIZE, CONTENT = "media_id", "size", "content"
CRITERIA = (MEDIA_ID, SIZE, CONTENT)
MARKABLE = (MEDIA_ID, CONTENT)  # by size alone there are false positives: chosen by hand
KEEPER_GONE, CHANGED, SAME_FILE = "keeper_gone", "changed", "same_file"


@dataclass(frozen=True)
class Group:
    number: int
    entries: tuple[Entry, ...]  # the one proposed to stay goes first

    @property
    def cross(self) -> bool:
        """Spans several accounts: nothing is proposed, the user chooses."""

        return self.entries[0].cross


@dataclass
class Result:
    groups: list[Group] = field(default_factory=list)
    files: int = 0  # photos and videos compared
    without_id: int = 0  # left out of the media id search
    unread: int = 0  # content: could not be read, or still being written
    criterion: str = ""

    @property
    def entries(self) -> list[Entry]:
        return [e for g in self.groups for e in g.entries]

    @property
    def spare(self) -> list[Entry]:
        """What would be left over in the groups of a single account."""

        return [e for g in self.groups if not g.cross for e in g.entries[1:]]

    @property
    def cross_groups(self) -> int:
        return sum(g.cross for g in self.groups)

    def without(self, gone: set[str]) -> Result:
        """As it is once the files of those keys are gone: a lone file is no longer a duplicate.
        Numbers are kept. It marks the entries, which are shared, for this result."""

        groups = []
        for group in self.groups:
            left = [e for e in group.entries if e.key not in gone]
            if len(left) > 1:
                groups.append(_group(group.number, left))
        lost = sum(e.key in gone for e in self.entries)
        return Result(groups, self.files - lost, self.without_id, self.unread, self.criterion)


def _group(number: int, entries: list[Entry]) -> Group:
    """``entries`` in order: the first one stays, unless several accounts are in it."""

    cross = len({e.origin.casefold() for e in entries}) > 1
    for position, entry in enumerate(entries):
        entry.group, entry.cross = number, cross
        entry.keeper = position == 0 and not cross
    return Group(number, tuple(entries))


@dataclass
class Review:
    allowed: list[Entry] = field(default_factory=list)
    refused: list[tuple[str, str]] = field(default_factory=list)  # (name, reason)
    emptied: int = 0  # groups that would be left without any copy
    kept: set[tuple[str, str]] = field(default_factory=set)  # (media id, image/video) staying


def _unchanged(entry: Entry, dated: bool = False) -> bool:
    """Same size and, for the content search (a hash is only valid for that date too), same date."""

    try:
        stat = os.stat(entry.path)
    except OSError:
        return False
    return stat.st_size == entry.size and (
        not dated or abs(stat.st_mtime - entry.mtime) < content.MTIME_TOLERANCE)


def _same_file(first: Entry, second: Entry) -> bool:
    try:
        return os.path.samefile(first.path, second.path)
    except OSError:
        return False


def review(result: Result, selected: set[str]) -> Review:
    """Check on disk, just before deleting, that each group still has the copy that stays."""

    found = Review()
    dated = result.criterion == CONTENT
    for group in result.groups:
        chosen = [e for e in group.entries if e.key in selected]
        if not chosen:
            continue
        staying = [e for e in group.entries if e.key not in selected]
        keeper = [e for e in staying if e.keeper]  # the proposed one must still be there
        present = [e for e in (keeper or staying) if _unchanged(e, dated)]
        if staying and not present:
            found.refused += [(e.name, KEEPER_GONE) for e in chosen]
            continue
        allowed = []
        for entry in chosen:
            if not _unchanged(entry, dated):
                found.refused.append((entry.name, CHANGED))
            elif any(_same_file(entry, other) for other in present):  # a link, not a copy
                found.refused.append((entry.name, SAME_FILE))
            else:
                allowed.append(entry)
        found.allowed += allowed
        found.emptied += bool(allowed) and not staying
        found.kept |= {(e.media_id, e.kind) for e in present if e.media_id}
    return found


def _place(path: str, root: Path | None) -> str:
    folder = os.path.dirname(path)
    if root is None:
        return folder
    relative = os.path.relpath(folder, root)
    return "" if relative == "." else relative


class Finder:
    def __init__(self, criterion: str, root: Path | None = None) -> None:
        if criterion not in CRITERIA:
            raise ValueError(f"Unknown criterion: {criterion}")
        self.criterion = criterion
        self.root = root  # the places are shown relative to it
        self._seen: dict[str, tuple[str, int, float, str]] = {}  # by path: never twice
        self._full: dict[str, str] = {}  # content: path key -> hash of the whole file
        self._unread = 0

    def add(self, entries: Iterable[Entry]) -> None:
        for entry in entries:
            if not entry.is_dir and file_kind(entry.name) != "other":
                path = str(entry.path)
                self._seen[path_key(path)] = (path, entry.size, entry.mtime, entry.origin)

    @property
    def files(self) -> int:
        return len(self._seen)

    def plan(self, store_path: Path) -> content.HashPlan:
        """Content: what reading would cost, before reading. In the thread that will use it."""

        store = content.HashStore(store_path)
        try:
            return content.plan(list(self._seen.values()), store)
        finally:
            store.close()

    def hash(self, store_path: Path, cancelled: Callable[[], bool], progress: content.Progress) -> bool:
        """Content: compute (or take from the cache) the hashes. ``False`` if cancelled."""

        store = content.HashStore(store_path)
        try:
            done = content.compare(list(self._seen.values()), store, cancelled, progress)
        finally:
            store.close()
        if done is None:
            return False
        self._full, self._unread = done
        return True

    def _key(self, path: str, size: int):
        if self.criterion == CONTENT:
            full = self._full.get(path_key(path))
            return (size, full) if full else None
        name = os.path.basename(path)
        if self.criterion == MEDIA_ID:
            media_id = media_id_of(name)
            # A video and its cover share the id: never in the same group.
            return (media_id, file_kind(name)) if media_id else None
        return (size, file_extension(name)) if size else None

    def result(self) -> Result:
        found: dict[object, list[tuple[str, int, float, str]]] = {}
        without_id = 0
        for record in self._seen.values():
            key = self._key(record[0], record[1])
            if key is None:
                without_id += self.criterion == MEDIA_ID
                continue
            found.setdefault(key, []).append(record)

        groups = []
        for records in found.values():
            if len(records) < 2:
                continue
            entries = [Entry(Path(p), False, size, mtime, origin, place=_place(p, self.root))
                       for p, size, mtime, origin in records]
            # The largest stays; when equal, the oldest.
            entries.sort(key=lambda e: (-e.size, e.age, e.key))
            groups.append(entries)
        # Newest first.
        groups.sort(key=lambda g: (-max(e.age for e in g), g[0].key))

        result = Result(files=self.files, without_id=without_id, unread=self._unread, criterion=self.criterion)
        for number, entries in enumerate(groups, 1):
            result.groups.append(_group(number, entries))
        return result
