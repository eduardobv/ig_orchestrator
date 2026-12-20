"""Filtering, ordering and text formats of a listing."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from ig_orchestrator.media_viewer.files import Entry

SORT_FIELDS = ("age", "name", "size", "mtime", "kind", "origin", "dims", "group")
KIND_FILTERS = ("all", "image", "video", "other")


def filter_entries(entries: Iterable[Entry], kinds: str = "all", text: str = "") -> list[Entry]:
    """Folders pass the kind filter; the text matches the name or the origin."""

    needle = text.casefold().strip()
    return [
        e
        for e in entries
        if (kinds == "all" or e.is_dir or e.kind == kinds)
        and (not needle or needle in e.name.casefold() or needle in e.origin.casefold())
    ]


def sort_key(
    field: str, dims: Callable[[Entry], tuple[int, int] | None] = lambda _: None
) -> Callable[[Entry], object]:
    def pixels(entry: Entry) -> int:
        size = dims(entry)
        return size[0] * size[1] if size else 0

    return {
        "age": lambda e: (e.age, e.name.casefold()),
        "name": lambda e: e.name.casefold(),
        "size": lambda e: (e.size, e.name.casefold()),
        "mtime": lambda e: (e.mtime, e.name.casefold()),
        "kind": lambda e: (e.kind, e.extension, e.name.casefold()),
        "origin": lambda e: (e.origin.casefold(), -e.age),  # A to Z, newest first
        "dims": lambda e: (pixels(e), e.name.casefold()),
        "group": lambda e: (e.group, not e.keeper, -e.size, e.age, e.key),
    }[field]


def sort_entries(
    entries: Iterable[Entry],
    field: str = "age",
    descending: bool = True,
    dims: Callable[[Entry], tuple[int, int] | None] = lambda _: None,
) -> list[Entry]:
    """Folders first (by name), then files by ``field``."""

    items = list(entries)
    folders = sorted((e for e in items if e.is_dir), key=lambda e: e.name.casefold())
    files = sorted((e for e in items if not e.is_dir), key=sort_key(field, dims), reverse=descending)
    return folders + files


def human_size(size: int) -> str:
    value = float(size)
    unit = "B"
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            break
        value /= 1024
    if unit in ("B", "KB"):
        return f"{value:.0f} {unit}"
    return f"{value:.1f}".replace(".", ",") + f" {unit}"


def human_duration(milliseconds: int | None) -> str:
    if not milliseconds or milliseconds < 0:
        return ""
    minutes, seconds = divmod(round(milliseconds / 1000), 60)
    return f"{minutes}:{seconds:02d}"
