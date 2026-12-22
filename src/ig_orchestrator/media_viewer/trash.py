"""Delete to the viewer's trash, restore and empty. No Qt.

Nothing is ever overwritten and nothing is removed for good except by ``empty``.
Each deletion is a folder ``<trash>/<operation>/`` with a ``manifest.json``, so the
trash can be read without the database.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from ig_orchestrator.db.discarded import Discard, DiscardedRepository
from ig_orchestrator.media_viewer.files import (
    MEDIA_SUBFOLDERS,
    Entry,
    file_kind,
    is_residual,
    media_id_of,
    path_key,
    scan_folder,
)

TRASH_NAME = ".papelera_visor"
MANIFEST = "manifest.json"
PARTIAL_EXTENSIONS = frozenset({"part", "tmp", "crdownload", "download"})
WRITING_SECONDS = 5  # a file changed this recently may still be downloading
_KINDS = {"reels": "reel", "story": "story", "highlights": "highlight"}

# why an element was not deleted
OUTSIDE, PROTECTED, WRITING, IN_USE, MISSING = "outside", "protected", "writing", "in_use", "missing"


def trash_folder_for(download_folder: Path) -> Path:
    return Path(download_folder).parent / TRASH_NAME


@dataclass(frozen=True, slots=True)
class TrashItem:
    ref: str  # "<operation>/<number>"
    original: str  # path relative to the root
    is_dir: bool
    size: int
    date: str
    place: str = ""  # shown before the folder: the library

    @property
    def name(self) -> str:
        return Path(self.original).name


@dataclass
class DeleteResult:
    refs: list[str] = field(default_factory=list)
    deleted: list[Path] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)  # name, reason
    pruned: list[Path] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class RestoreResult:
    restored: list[Path] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _files_under(path: Path) -> list[Path]:
    if not path.is_dir():
        return [path]
    return [Path(folder) / name for folder, _, names in os.walk(path) for name in names]


def _move(source: Path, target: Path) -> None:
    """Rename, retrying while a thumbnail is still reading the file."""

    for attempt in range(5):
        if target.exists():
            raise FileExistsError(str(target))
        try:
            os.rename(source, target)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.1)


def _free_name(path: Path) -> Path:
    number, candidate = 1, path
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({number}){path.suffix}")
        number += 1
    return candidate


class TrashService:
    def __init__(
        self,
        root: Path,
        trash: Path | None = None,
        discards: DiscardedRepository | None = None,
        running: Callable[[], bool] = lambda: False,
    ) -> None:
        self.root = Path(root)
        self.trash = Path(trash) if trash else trash_folder_for(self.root)
        self.discards = discards
        self.running = running

    # -- checks ------------------------------------------------------------
    def _parts(self, path: Path) -> tuple[str, ...]:
        """Parts below the root; empty when ``path`` is the root or outside it."""

        root, key = path_key(self.root), path_key(path)
        if not key.startswith(root + os.sep):
            return ()
        return Path(os.path.normpath(path)).parts[len(Path(os.path.normpath(self.root)).parts):]

    def blocked(self, path: Path, running: bool | None = None) -> str | None:
        parts = self._parts(path)
        if not parts:
            return OUTSIDE
        if not path.exists():
            return MISSING
        running = self.running() if running is None else running
        if running and len(parts) == 1:
            return PROTECTED  # the root is being written by the execution
        now = time.time()
        for file in _files_under(path):
            try:
                changed = now - file.stat().st_mtime
            except OSError:
                continue
            if changed < WRITING_SECONDS:
                return WRITING
            if running and file.suffix.lower().lstrip(".") in PARTIAL_EXTENSIONS:
                return WRITING
        return None

    def without_media_id(self, entries: list[Entry]) -> list[Path]:
        """Photos and videos whose discard cannot be remembered."""

        return [
            file
            for entry in entries
            for file in _files_under(entry.path)
            if file_kind(file.name) != "other" and not media_id_of(file.name)
        ]

    # -- delete ------------------------------------------------------------
    def delete(self, entries: list[Entry], *, arrival: bool = False,
               kept: set[tuple[str, str]] = frozenset(), prune: bool = True) -> DeleteResult:
        """``arrival``: a discarded file that was downloaded again (feat-uc2-36). The caller just
        received it, so the guards against files still being written do not apply.
        ``kept``: ``(media id, image/video)`` of copies that stay elsewhere: not discarded.
        ``prune``: ``False`` when another file is about to take that place (convert)."""

        result = DeleteResult()
        running = self.running()
        operation = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
        folder = self.trash / operation
        planned: list[tuple[Path, dict, list[Discard]]] = []
        for entry in entries:
            path = entry.path
            if arrival:
                reason = None if self._parts(path) and path.is_file() else OUTSIDE
            else:
                reason = self.blocked(path, running)
            if reason:
                result.skipped.append((path.name, reason))
                continue
            number = len(planned) + 1
            ref = f"{operation}/{number}"
            files = _files_under(path)
            item = {
                "n": number,
                "original": "/".join(self._parts(path)),
                "is_dir": path.is_dir(),
                "size": sum(f.stat().st_size for f in files if f.exists()),
                **self._extra(path),
            }
            origin = "arrived" if arrival else "downloads"
            found = [d for f in files if (d := self._discard_of(f, ref, origin)) is not None]
            planned.append((path, item, found))
        if not planned:
            return result
        folder.mkdir(parents=True, exist_ok=True)
        items = [item for _, item, _ in planned]
        self._write_manifest(folder, items)  # before moving: a crash keeps them listed
        moved: list[dict] = []
        discards: list[Discard] = []
        for path, item, found in planned:
            stored = folder / str(item["n"])
            stored.mkdir(exist_ok=True)
            try:
                _move(path, stored / path.name)
            except OSError:
                result.skipped.append((path.name, IN_USE))
                stored.rmdir()
                continue
            moved.append(item)
            discards += found
            result.refs.append(f"{operation}/{item['n']}")
            result.deleted.append(path)
        if not moved:
            shutil.rmtree(folder, ignore_errors=True)
        elif len(moved) < len(items):
            self._write_manifest(folder, moved)
        discards = [d for d in discards if (d.media_id, file_kind(d.original_name)) not in kept]
        if discards and self.discards is not None:
            discards = self._keep_discards(discards)
            try:
                self.discards.add(discards)
            except sqlite3.Error as exc:
                result.warnings.append(str(exc))
        if prune:
            result.pruned = self._prune({p.parent for p in result.deleted}, running)
        return result

    # -- hooks (the library trash changes them) ----------------------------
    def _extra(self, path: Path) -> dict:
        return {}

    def _target(self, item: dict) -> Path | None:
        return self.root / item["original"]

    def _keep_discards(self, discards: list[Discard]) -> list[Discard]:
        """Not when the user deletes one copy and the account folder keeps another (feat-uc4-9).
        An arrival is always noted: restoring it from the trash has to find its row."""

        left = {d.username: self._media_left(d.username) for d in discards if d.origin == "downloads"}
        return [d for d in discards if d.origin != "downloads" or d.media_id not in left[d.username]]

    def _media_left(self, username: str) -> set[str]:
        """Media ids still in that account folder; ``''``: loose in the root."""

        if username:
            names = [name for _, _, files in os.walk(self.root / username) for name in files]
        else:
            names = [p.name for p in self.root.iterdir() if p.is_file()] if self.root.is_dir() else []
        return {media_id_of(name) for name in names if file_kind(name) != "other"}

    def _discard_of(self, file: Path, ref: str, origin: str) -> Discard | None:
        media_id = media_id_of(file.name)
        if not media_id or file_kind(file.name) == "other":
            return None
        parts = self._parts(file)
        username = parts[0] if len(parts) > 1 else ""
        kind = next((_KINDS[p.lower()] for p in parts[:-1] if p.lower() in _KINDS), "post")
        return Discard(username, kind, media_id, file.name, ref, origin)

    def _prune(self, folders: set[Path], running: bool) -> list[Path]:
        """Remove emptied media subfolders and account folders; never the root."""

        pruned: list[Path] = []
        for folder in sorted(folders, key=lambda p: len(p.parts), reverse=True):
            current = folder
            while parts := self._parts(current):
                account = len(parts) == 1
                if not account and parts[-1].lower() not in MEDIA_SUBFOLDERS:
                    break
                if account and running:  # the execution may be about to write in it
                    break
                if not current.is_dir() or scan_folder(current):
                    break
                try:
                    for leftover in current.iterdir():
                        if leftover.is_file() and is_residual(leftover.name):
                            leftover.unlink()
                    current.rmdir()  # fails unless it is really empty
                except OSError:
                    break
                pruned.append(current)
                current = current.parent
        return pruned

    # -- trash -------------------------------------------------------------
    @staticmethod
    def _write_manifest(folder: Path, items: list[dict]) -> None:
        data = {"date": f"{datetime.now():%Y-%m-%d %H:%M}", "items": items}
        (folder / MANIFEST).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    @staticmethod
    def _read_manifest(folder: Path) -> dict | None:
        try:
            data = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def _operations(self) -> list[tuple[Path, dict]]:
        if not self.trash.is_dir():
            return []
        found = []
        for folder in sorted(self.trash.iterdir()):
            data = self._read_manifest(folder)
            if data is not None:
                found.append((folder, data))
        return found

    def items(self) -> list[TrashItem]:
        """Newest first."""

        items = [
            TrashItem(f"{folder.name}/{i['n']}", i["original"], i["is_dir"], i["size"], data["date"])
            for folder, data in self._operations()
            for i in data["items"]
            if (folder / str(i["n"]) / Path(i["original"]).name).exists()
        ]
        return items[::-1]

    def restore(self, refs: list[str]) -> RestoreResult:
        result = RestoreResult()
        operations: dict[str, list[str]] = {}
        for ref in refs:
            operations.setdefault(ref.partition("/")[0], []).append(ref)
        for operation, wanted in operations.items():
            folder = self.trash / operation
            data = self._read_manifest(folder)
            by_number = {str(i["n"]): i for i in data["items"]} if data else {}
            back: set[str] = set()
            for ref in wanted:
                number = ref.partition("/")[2]
                item = by_number.get(number)
                if item is None:
                    result.failed.append(ref)
                    continue
                target = self._target(item)
                name = Path(item["original"]).name
                if target is None:
                    result.failed.append(name)
                    continue
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    self._put_back(folder / number / name, target, result)
                except OSError:
                    result.failed.append(name)
                    continue
                back.add(number)
                if self.discards is not None:
                    try:
                        self.discards.remove(ref)
                    except sqlite3.Error as exc:
                        result.warnings.append(str(exc))
            if not back:
                continue
            data["items"] = [i for i in data["items"] if str(i["n"]) not in back]
            (folder / MANIFEST).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            if not data["items"]:
                shutil.rmtree(folder, ignore_errors=True)
        return result

    def _put_back(self, stored: Path, target: Path, result: RestoreResult) -> None:
        """Move back; a folder that exists again is merged, a file gets a suffix."""

        if stored.is_dir() and target.is_dir():
            for child in list(stored.iterdir()):
                self._put_back(child, target / child.name, result)
            stored.rmdir()
            return
        target = _free_name(target)
        _move(stored, target)
        result.restored.append(target)

    def empty(self) -> int:
        """Delete for good what is listed. Only folders with a manifest are touched."""

        operations = self._operations()
        count = len(self.items())
        for folder, _ in operations:
            shutil.rmtree(folder, ignore_errors=True)
        return count
