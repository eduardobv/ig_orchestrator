"""Find the last downloaded post/reel of an account folder (read-only, for the Preview modal).

The "last" file is the one whose name carries the newest ``YYYY-MM-DD HH.MM.SS`` stamp. When no file
has a name in that format, the one with the newest modification time is used.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ig_orchestrator.library.filenames import parse_instagram_filename

IMAGE_EXTS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
VIDEO_EXTS = frozenset({".mp4", ".mov", ".mkv", ".webm"})
KIND_POST, KIND_REEL = "post", "reel"
_REEL_SUBFOLDER = "reels"


@dataclass(frozen=True, slots=True)
class LastMedia:
    path: Path
    size: int
    is_video: bool
    taken_at: datetime  # from the file name, or the modification time
    from_name: bool  # True when ``taken_at`` was read from the file name


def media_folder(account_dir: str | Path, kind: str) -> Path:
    base = Path(account_dir)
    return base / _REEL_SUBFOLDER if kind == KIND_REEL else base


def list_media(account_dir: str | Path, kind: str) -> list[LastMedia]:
    """Media of the folder in navigation order, oldest first (the last item is the "last" one).

    Files whose name has a ``YYYY-MM-DD HH.MM.SS`` stamp are ordered by that stamp (then media id).
    When none has it, every photo/video is ordered by modification time.
    """

    folder = media_folder(account_dir, kind)
    named: list[tuple[datetime, int, os.DirEntry[str]]] = []
    others: list[tuple[float, os.DirEntry[str]]] = []
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                ext = os.path.splitext(entry.name)[1].lower()
                if ext not in IMAGE_EXTS and ext not in VIDEO_EXTS:
                    continue
                try:
                    if not entry.is_file():
                        continue
                    mtime = entry.stat().st_mtime
                except OSError:
                    continue
                parsed = parse_instagram_filename(entry.name)
                if parsed is not None:
                    named.append((parsed.timestamp, int(parsed.media_id), entry))
                else:
                    others.append((mtime, entry))
    except OSError:
        return []
    try:
        if named:
            named.sort(key=lambda item: (item[0], item[1], item[2].name))
            return [_build(entry, stamp, True) for stamp, _media_id, entry in named]
        others.sort(key=lambda item: (item[0], item[1].name))
        return [_build(entry, datetime.fromtimestamp(mtime), False) for mtime, entry in others]
    except OSError:
        return []


def find_last_media(account_dir: str | Path, kind: str) -> LastMedia | None:
    """Return the last post (account root) or reel (``reels`` sub-folder), or ``None`` if none."""

    items = list_media(account_dir, kind)
    return items[-1] if items else None


def _build(entry: os.DirEntry[str], taken_at: datetime, from_name: bool) -> LastMedia:
    ext = os.path.splitext(entry.name)[1].lower()
    return LastMedia(
        path=Path(entry.path),
        size=entry.stat().st_size,
        is_video=ext in VIDEO_EXTS,
        taken_at=taken_at,
        from_name=from_name,
    )
