"""Files and folders as the viewer sees them. Nothing here writes to disk."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import cached_property
from pathlib import Path

IMAGE_EXTENSIONS = frozenset({"jpg", "jpeg", "png", "webp", "jfif", "jpe", "gif", "bmp"})
VIDEO_EXTENSIONS = frozenset({"mp4", "mov", "wmv", "m4v", "webm"})
MEDIA_SUBFOLDERS = ("reels", "story", "highlights")
ROOT_ORIGIN = "raíz"
# System leftovers: not elements, never listed or counted.
RESIDUAL_FILES = frozenset({"thumbs.db", "desktop.ini", ".ds_store"})

_LIBRARY_NAME = re.compile(r"^(\d{4}-\d\d-\d\d \d\d\.\d\d\.\d\d) (\d+)_(\d+)")
_DOWNLOAD_NAME = re.compile(r"^(\d{15,})(?:\D|$)")
_INSTAGRAM_EPOCH_MS = 1314220021721


def is_residual(name: str) -> bool:
    return name.lower() in RESIDUAL_FILES or name.startswith("._")


def path_key(path: Path | str) -> str:
    return os.path.normcase(os.path.normpath(str(path)))


def file_extension(name: str) -> str:
    return name.rsplit(".", 1)[1].lower() if "." in name else ""


def file_kind(name: str) -> str:
    extension = file_extension(name)
    if extension in IMAGE_EXTENSIONS:
        return "image"
    if extension in VIDEO_EXTENSIONS:
        return "video"
    return "other"


def media_id_of(name: str) -> str:
    """Media id of ``{id}.ext`` (downloads) or ``date id_owner.ext`` (library)."""

    match = _LIBRARY_NAME.match(name)
    if match:
        return match.group(2)
    match = _DOWNLOAD_NAME.match(name)
    return match.group(1) if match else ""


def name_date_of(name: str) -> datetime | None:
    """UTC date written in a library file name."""

    match = _LIBRARY_NAME.match(name)
    if not match:
        return None
    try:
        stamp = datetime.strptime(match.group(1), "%Y-%m-%d %H.%M.%S")
    except ValueError:
        return None
    return stamp.replace(tzinfo=timezone.utc)


def published_at(media_id: str) -> float | None:
    """Publication time (POSIX seconds) encoded in an Instagram media id."""

    if not media_id:
        return None
    seconds = ((int(media_id) >> 23) + _INSTAGRAM_EPOCH_MS) / 1000
    return seconds if 1.2e9 < seconds < 2.5e9 else None


@dataclass
class Entry:
    """One file or folder of a listing."""

    path: Path
    is_dir: bool = False
    size: int = 0
    mtime: float = 0.0
    origin: str = ""  # raíz / reels / story / highlights when listed together
    # Duplicates view (feat-uc2-39): group number (0 elsewhere), proposed to stay, several accounts
    group: int = 0
    keeper: bool = False
    cross: bool = False
    place: str = ""  # folder, relative to the section root

    @property
    def name(self) -> str:
        return self.path.name

    @cached_property
    def key(self) -> str:
        return path_key(self.path)

    @property
    def signature(self) -> tuple[bool, int, float]:
        """Changes when the file does (a download in progress grows)."""

        return (self.is_dir, self.size, self.mtime)

    @property
    def kind(self) -> str:
        return "dir" if self.is_dir else file_kind(self.name)

    @property
    def extension(self) -> str:
        return "" if self.is_dir else file_extension(self.name)

    @property
    def media_id(self) -> str:
        return "" if self.is_dir else media_id_of(self.name)

    @property
    def name_date(self) -> datetime | None:
        return name_date_of(self.name)

    @cached_property
    def age(self) -> float:
        """Sort key: date in the name, else in the media id, else the file date."""

        named = self.name_date
        if named is not None:
            return named.timestamp()
        return published_at(self.media_id) or self.mtime


def scan_folder(folder: Path, origin: str = "") -> list[Entry]:
    entries: list[Entry] = []
    try:
        with os.scandir(folder) as iterator:
            for item in iterator:
                try:
                    is_dir = item.is_dir()
                    stat = item.stat()
                except OSError:  # moved by a running batch while listing
                    continue
                if not is_dir and is_residual(item.name):
                    continue
                size = 0 if is_dir else stat.st_size
                entries.append(Entry(Path(item.path), is_dir, size, stat.st_mtime, origin))
    except OSError:
        return []
    return entries


def list_folder(folder: Path, together: bool = False) -> list[Entry]:
    """Content of ``folder``; ``together`` merges reels, story and highlights."""

    entries = scan_folder(folder, ROOT_ORIGIN if together else "")
    if not together:
        return entries
    subfolders = [e for e in entries if e.is_dir and e.name.lower() in MEDIA_SUBFOLDERS]
    if not subfolders:
        return scan_folder(folder)
    merged = [e for e in entries if e not in subfolders]
    for sub in subfolders:
        merged += [e for e in scan_folder(sub.path, sub.name.lower()) if not e.is_dir]
    return merged
