"""Rename single files (feat-uc2-45), with preview, journal and undo. No Qt.

Folders are not handled here: every change of a library folder goes through ``FsOperationService``.
Each operation writes ``<journal>/<operation>/manifest.json`` **before** touching the disk, with the
paths relative to the root, like the viewer's trash does. Nothing is ever overwritten.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ig_orchestrator.library.filenames import parse_instagram_filename
from ig_orchestrator.library.fsops_plan import validate_name
from ig_orchestrator.media_viewer.files import file_extension, file_kind, media_id_of, path_key
from ig_orchestrator.media_viewer.trash import MANIFEST, PARTIAL_EXTENSIONS
from ig_orchestrator.renaming.files import FILENAME_MANUAL_RE, PHOTO_VIDEO_EXT

DOWNLOADS_JOURNAL = ".visor_ops"  # next to the download folder
LIBRARY_JOURNAL = Path(".trash") / "ops"  # inside the library, same disk
RECENT_SECONDS = 30  # changed this recently: it may still be downloading

# why a rename cannot run
OUTSIDE, MISSING, FOLDER, BUSY = "outside", "missing", "folder", "busy"
PROTECTED, WRITING, IN_USE = "protected", "writing", "in_use"
INVALID, NO_CHANGE, EXISTS, GONE = "invalid", "no_change", "exists", "gone"
# what the user should know before accepting
SUFFIXED, UNGATED, GATED, NOT_ID = "suffixed", "ungated", "gated", "not_id"
NOT_LIBRARY, MEDIA_ID, NOT_RENAMER, NOT_INDEXED = "not_library", "media_id", "not_renamer", "not_indexed"
CONTENT = "content"

_FAMILIES = {"jpg": "jpeg", "jpeg": "jpeg", "jfif": "jpeg", "jpe": "jpeg", "png": "png", "gif": "gif",
             "webp": "webp", "bmp": "bmp", "mp4": "mp4", "m4v": "mp4", "mov": "mov"}
_RENAMER = frozenset(e.lstrip(".") for e in PHOTO_VIDEO_EXT)


class RenameError(Exception):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code, self.detail = code, detail


@dataclass(frozen=True)
class RenamePlan:
    source: Path
    target: Path  # with the suffix, when one was needed
    problems: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    content: str = ""  # what the bytes say, for the ``content`` warning
    account_id: int | None = None  # library: the account to index again

    @property
    def can_run(self) -> bool:
        return not self.problems


@dataclass(frozen=True)
class Renamed:
    operation: str
    source: Path
    target: Path
    account_id: int | None = None


def content_of(path: Path) -> str:
    """Format told by the first bytes; empty when unknown or unreadable."""

    try:
        with open(path, "rb") as handle:
            head = handle.read(16)
    except OSError:
        return ""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"\x89PNG"):
        return "png"
    if head.startswith(b"GIF8"):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head[4:8] == b"ftyp":
        return "mov" if head[8:12] == b"qt  " else "mp4"
    if head.startswith(b"BM"):
        return "bmp"
    return ""


def _move(source: Path, target: Path) -> None:
    """Rename, retrying while a thumbnail is still reading the file. Never overwrites."""

    for attempt in range(5):
        if path_key(source) != path_key(target) and target.exists():
            raise FileExistsError(str(target))
        try:
            os.rename(source, target)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.1)


class FileRenamer:
    def __init__(
        self,
        root: Path,
        journal: Path,
        running: Callable[[], bool] = lambda: False,
        account_of: Callable[[Path], tuple | None] | None = None,
    ) -> None:
        """``account_of`` marks the library: only files of an account folder can be renamed."""

        self.root, self.journal = Path(root), Path(journal)
        self.running, self.account_of = running, account_of

    @property
    def library(self) -> bool:
        return self.account_of is not None

    # -- preview -------------------------------------------------------------
    def _blocked(self, path: Path) -> str | None:
        root, key = path_key(self.root), path_key(path)
        if not key.startswith(root + os.sep):
            return OUTSIDE
        if not path.exists():
            return MISSING
        if path.is_dir():
            return FOLDER
        if self.library and self.account_of(path) is None:
            return OUTSIDE
        if self.running():
            if self.library:
                return BUSY
            if path_key(path.parent) == root:  # the execution is writing in the root
                return PROTECTED
        try:
            age = time.time() - path.stat().st_mtime
        except OSError:
            return MISSING
        if age < RECENT_SECONDS or file_extension(path.name) in PARTIAL_EXTENSIONS:
            return WRITING
        return None

    def plan(self, source: Path, new_name: str) -> RenamePlan:
        source = Path(source)
        if reason := self._blocked(source):
            return RenamePlan(source, source, (reason,))
        if validate_name(new_name):
            return RenamePlan(source, source, (INVALID,))
        if new_name == source.name:
            return RenamePlan(source, source, (NO_CHANGE,))
        target = source.with_name(new_name)
        warnings: list[str] = []
        if path_key(target) != path_key(source) and target.exists():
            if not self.library:  # ``123 (1).jpg`` would slip past the renaming gate: left as it is
                return RenamePlan(source, target, (EXISTS,))
            number, stem, suffix = 1, target.stem, target.suffix
            while target.exists():
                target = source.with_name(f"{stem} ({number}){suffix}")
                number += 1
            warnings.append(SUFFIXED)
        warnings += self._warnings(source, target.name)
        content = content_of(source) if CONTENT in warnings else ""
        account = self.account_of(source) if self.library else None
        return RenamePlan(source, target, (), tuple(warnings), content, account[0] if account else None)

    def _warnings(self, source: Path, new: str) -> list[str]:
        old, found = source.name, []
        media = file_kind(old) != "other"
        old_extension, extension = file_extension(old), file_extension(new)
        if self.library:
            if parse_instagram_filename(old) and not parse_instagram_filename(new):
                found.append(NOT_LIBRARY)
        else:
            was_id, is_id = (media and Path(n).stem.isdigit() and media_id_of(n) for n in (old, new))
            if FILENAME_MANUAL_RE.match(old) and not FILENAME_MANUAL_RE.match(new):
                found.append(UNGATED)  # also ``{id}.png``: the gate only knows jpg, jpeg and mp4
            elif was_id and not is_id:
                found.append(NOT_ID)
            if FILENAME_MANUAL_RE.match(new) and not FILENAME_MANUAL_RE.match(old):
                found.append(GATED)
        if media_id_of(old) and media_id_of(old) != media_id_of(new):
            found.append(MEDIA_ID)
        if extension != old_extension:
            if media and extension not in _RENAMER:
                found.append(NOT_INDEXED if self.library else NOT_RENAMER)
            family, content = _FAMILIES.get(extension), content_of(source)
            if family and content and family != content:
                found.append(CONTENT)
        return found

    # -- execute and undo ----------------------------------------------------
    def _write(self, operation: str, items: list[dict], undone: bool = False) -> None:
        folder = self.journal / operation
        folder.mkdir(parents=True, exist_ok=True)
        data = {"date": f"{datetime.now():%Y-%m-%d %H:%M}", "type": "rename", "items": items}
        if undone:
            data["undone"] = True
        (folder / MANIFEST).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def _relative(self, path: Path) -> str:
        return Path(os.path.relpath(path, self.root)).as_posix()

    def execute(self, plan: RenamePlan) -> Renamed:
        fresh = self.plan(plan.source, plan.target.name)  # the disk may have changed
        if fresh.problems:
            raise RenameError(fresh.problems[0])
        if fresh.target != plan.target:  # what was confirmed is taken now
            raise RenameError(EXISTS)
        operation = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
        items = [{"from": self._relative(plan.source), "to": self._relative(plan.target)}]
        try:
            self._write(operation, items)
            _move(plan.source, plan.target)
        except OSError as exc:
            (self.journal / operation / MANIFEST).unlink(missing_ok=True)
            try:
                (self.journal / operation).rmdir()
            except OSError:
                pass
            raise RenameError(EXISTS if isinstance(exc, FileExistsError) else IN_USE, str(exc)) from exc
        return Renamed(operation, plan.source, plan.target, fresh.account_id)

    def undo(self, operation: str) -> Renamed:
        """The old name back; ``source`` of the result is the name it had until now."""

        try:
            data = json.loads((self.journal / operation / MANIFEST).read_text(encoding="utf-8"))
            item = data["items"][0]
        except (OSError, ValueError, KeyError, IndexError) as exc:
            raise RenameError(GONE, str(exc)) from exc
        if data.get("undone"):
            raise RenameError(GONE)
        current, previous = self.root / item["to"], self.root / item["from"]
        if reason := self._blocked(current):
            raise RenameError(reason)
        if path_key(current) != path_key(previous) and previous.exists():
            raise RenameError(EXISTS)
        account = self.account_of(current) if self.library else None
        try:
            _move(current, previous)
        except OSError as exc:
            raise RenameError(IN_USE, str(exc)) from exc
        try:
            self._write(operation, data["items"], undone=True)
        except OSError:
            pass  # the name is back; the journal is only the record
        return Renamed(operation, current, previous, account[0] if account else None)
