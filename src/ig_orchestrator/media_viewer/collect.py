"""«Mostrar solo» (feat-gui-71): the files of one kind below some folders. No Qt, writes nothing.

The origin of each entry is the account it belongs to (the nearest folder that is not
``reels``, ``story`` or ``highlights``); empty for the loose files of the root. A category of
``None`` takes every file (duplicates).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from ig_orchestrator.media_viewer.files import MEDIA_SUBFOLDERS, Entry, path_key, scan_folder

CATEGORIES = ("story", "reels", "posts", "highlights")


def place_of(folder: Path, root: Path) -> tuple[str, str]:
    """``(account, category)`` of the files directly in ``folder``."""

    current, category = Path(folder), ""
    while path_key(current) != path_key(root) and current.parent != current:
        if current.name.lower() not in MEDIA_SUBFOLDERS:
            return current.name, category or "posts"
        category = category or current.name.lower()
        current = current.parent
    return "", category or "posts"


def _outermost(folders: list[Path]) -> list[Path]:
    """Without repeats or folders already inside another one of the list."""

    keys = {path_key(f): Path(f) for f in folders}
    return [f for key, f in keys.items() if not any(path_key(p) in keys for p in f.parents)]


def _units(folders: list[Path]) -> list[tuple[Path, bool]]:
    """``(folder, whole tree)``: each account folder is one step of the progress."""

    units: list[tuple[Path, bool]] = []
    for folder in _outermost(folders):
        units.append((folder, False))
        units += [
            (entry.path, True)
            for entry in sorted(scan_folder(folder), key=lambda e: e.name.casefold())
            if entry.is_dir and entry.name.lower() not in MEDIA_SUBFOLDERS
        ]
    return units


def _walk(folder: Path, root: Path, category: str | None, deep: bool, cancelled: Callable[[], bool]) -> Iterator[Entry]:
    pending = [folder]
    while pending and not cancelled():
        current = pending.pop()
        account, found = place_of(current, root)
        for entry in scan_folder(current, account):
            if entry.is_dir:
                if deep or entry.name.lower() in MEDIA_SUBFOLDERS:
                    pending.append(entry.path)
            elif category is None or found == category:
                yield entry


@dataclass(frozen=True)
class Unit:
    """A folder of one account known beforehand (library, from the catalog)."""

    folder: Path
    account: str
    category: str = ""  # already inside reels / story / highlights


def _walk_account(unit: Unit, category: str | None, cancelled: Callable[[], bool]) -> Iterator[Entry]:
    pending = [(unit.folder, unit.category)]
    while pending and not cancelled():
        current, found = pending.pop()
        for entry in scan_folder(current, unit.account):
            if entry.is_dir:
                name = entry.name.lower()
                if not name.startswith("."):
                    pending.append((entry.path, found or (name if name in MEDIA_SUBFOLDERS else "")))
            elif category is None or (found or "posts") == category:
                yield entry


def collect_units(
    units: list[Unit], category: str | None, cancelled: Callable[[], bool] = lambda: False
) -> Iterator[tuple[int, int, list[Entry]]]:
    """Same as ``collect``, one step per unit and in their order."""

    for number, unit in enumerate(units, 1):
        if cancelled():
            return
        yield number, len(units), list(_walk_account(unit, category, cancelled))


def collect(
    folders: list[Path], category: str | None, root: Path, cancelled: Callable[[], bool] = lambda: False
) -> Iterator[tuple[int, int, list[Entry]]]:
    """``(folder N, of M, its files)``, one step per account folder."""

    units = _units(folders)
    for number, (folder, deep) in enumerate(units, 1):
        if cancelled():
            return
        yield number, len(units), list(_walk(folder, Path(root), category, deep, cancelled))
