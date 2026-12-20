"""Duplicate photos and videos by media id or by size and extension (feat-uc2-39). No Qt.

Writes nothing. Only the files that end up in a group become entries: the whole library has
hundreds of thousands, so the rest are kept as small records while the folders are read.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from ig_orchestrator.media_viewer.files import Entry, file_extension, file_kind, media_id_of, path_key

MEDIA_ID, SIZE = "media_id", "size"
CRITERIA = (MEDIA_ID, SIZE)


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

    def add(self, entries: Iterable[Entry]) -> None:
        for entry in entries:
            if not entry.is_dir and file_kind(entry.name) != "other":
                path = str(entry.path)
                self._seen[path_key(path)] = (path, entry.size, entry.mtime, entry.origin)

    @property
    def files(self) -> int:
        return len(self._seen)

    def _key(self, path: str, size: int):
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

        result = Result(files=self.files, without_id=without_id)
        for number, entries in enumerate(groups, 1):
            cross = len({e.origin.casefold() for e in entries}) > 1
            for position, entry in enumerate(entries):
                entry.group, entry.cross = number, cross
                entry.keeper = position == 0 and not cross
            result.groups.append(Group(number, tuple(entries)))
        return result
