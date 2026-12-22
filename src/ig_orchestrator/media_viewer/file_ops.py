"""Rename files, one (feat-uc2-45) or several by a pattern (feat-uc2-46), with preview, journal and undo. No Qt.

Folders are not handled here: every change of a library folder goes through ``FsOperationService``.
Each operation writes ``<journal>/<operation>/manifest.json`` **before** touching the disk, with the
paths relative to the root, like the viewer's trash does. Nothing is ever overwritten.
"""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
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
# why a pattern gives no name
PATTERN, NO_ID = "pattern", "no_id"

_TOKEN = re.compile(r"\{([^{}]*)\}")
_EXTENSION = re.compile(r"[A-Za-z0-9]{1,10}")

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


@dataclass(frozen=True)
class Batch:
    operation: str  # empty when nothing was done
    done: tuple[Renamed, ...] = ()
    failed: tuple[tuple[str, str], ...] = ()  # name, code
    left: int = 0  # undo: names still to be given back


def pattern_name(source: Path, pattern: str, extension: str, number: int) -> tuple[str, str]:
    """``(new name, problem)``. ``{nombre}`` (or ``{name}``), ``{id}`` and ``{n}`` (``{nnn}``: padded
    to 3); an empty ``extension`` keeps that of the file."""

    stem, dot, own = source.name.rpartition(".")
    if not dot or not stem:
        stem, own = source.name, ""
    extension = extension.strip().removeprefix(".")
    if extension and not _EXTENSION.fullmatch(extension):
        return "", PATTERN
    problems: list[str] = []

    def value(match: re.Match) -> str:
        token = match.group(1)
        if token in ("nombre", "name"):
            return stem
        if token == "id":
            if media := media_id_of(source.name):
                return media
            problems.append(NO_ID)
        elif token and set(token) == {"n"}:
            return str(number).zfill(len(token))
        else:
            problems.append(PATTERN)
        return ""

    new = _TOKEN.sub(value, pattern)
    if problems:
        return "", problems[0]
    if not new.strip():
        return "", INVALID
    ending = extension or own
    return (f"{new}.{ending}" if ending else new), ""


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


def move_file(source: Path, target: Path) -> None:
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
        self._seen: dict[tuple[str, int], str] = {}  # content, so a preview reads each file once

    def _content_of(self, path: Path) -> str:
        try:
            key = (path_key(path), path.stat().st_mtime_ns)
        except OSError:  # gone while previewing
            return ""
        if key not in self._seen:
            self._seen[key] = content_of(path)
        return self._seen[key]

    @property
    def library(self) -> bool:
        return self.account_of is not None

    # -- preview -------------------------------------------------------------
    def blocked(self, path: Path, running: bool | None = None) -> str | None:
        root, key = path_key(self.root), path_key(path)
        if not key.startswith(root + os.sep):
            return OUTSIDE
        if not path.exists():
            return MISSING
        if path.is_dir():
            return FOLDER
        if self.library and self.account_of(path) is None:
            return OUTSIDE
        if self.running() if running is None else running:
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

    def plan(self, source: Path, new_name: str, taken: set[str] = frozenset(),
             running: bool | None = None) -> RenamePlan:
        """``taken``: keys of the names other files of the same batch are going to get."""

        source = Path(source)
        if reason := self.blocked(source, running):
            return RenamePlan(source, source, (reason,))
        if validate_name(new_name):
            return RenamePlan(source, source, (INVALID,))
        if new_name == source.name:
            return RenamePlan(source, source, (NO_CHANGE,))
        target = source.with_name(new_name)
        warnings: list[str] = []
        def used(path: Path) -> bool:
            return path_key(path) in taken or (path_key(path) != path_key(source) and path.exists())

        if used(target):
            if not self.library:  # ``123 (1).jpg`` would slip past the renaming gate: left as it is
                return RenamePlan(source, target, (EXISTS,))
            number, stem, suffix = 1, target.stem, target.suffix
            while used(target):
                target = source.with_name(f"{stem} ({number}){suffix}")
                number += 1
            warnings.append(SUFFIXED)
        warnings += self._warnings(source, target.name)
        content = self._content_of(source) if CONTENT in warnings else ""
        account = self.account_of(source) if self.library else None
        return RenamePlan(source, target, (), tuple(warnings), content, account[0] if account else None)

    def plan_batch(self, sources: list[Path], pattern: str, extension: str = "",
                   start: int = 1) -> list[RenamePlan]:
        """One plan per file, numbered in the order given. A name that exists now is taken even
        if its file is going to be renamed too: no chains nor swaps."""

        running = self.running()
        taken: set[str] = set()
        plans = []
        for number, source in enumerate(map(Path, sources), start):
            name, problem = pattern_name(source, pattern, extension, number)
            plan = (RenamePlan(source, source, (problem,)) if problem
                    else self.plan(source, name, taken, running))
            if plan.can_run:
                taken.add(path_key(plan.target))
            plans.append(plan)
        return plans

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
            family, content = _FAMILIES.get(extension), self._content_of(source)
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

    def relative(self, path: Path) -> str:
        return Path(os.path.relpath(path, self.root)).as_posix()

    def _drop(self, operation: str) -> None:
        """Nothing was renamed: no record to keep."""

        try:
            (self.journal / operation / MANIFEST).unlink(missing_ok=True)
            (self.journal / operation).rmdir()
        except OSError:
            pass

    def execute(self, plan: RenamePlan) -> Renamed:
        batch = self.execute_batch([plan])
        if batch.failed:
            raise RenameError(batch.failed[0][1])
        return batch.done[0]

    def execute_batch(self, plans: list[RenamePlan]) -> Batch:
        """Every plan is checked again; what cannot be done is left out and reported."""

        running = self.running()
        ready: list[RenamePlan] = []
        failed: list[tuple[str, str]] = []
        taken: set[str] = set()
        for plan in plans:
            fresh = self.plan(plan.source, plan.target.name, taken, running)  # the disk may have changed
            if fresh.problems:
                failed.append((plan.source.name, fresh.problems[0]))
            elif fresh.target != plan.target:  # what was confirmed is taken now
                failed.append((plan.source.name, EXISTS))
            else:
                taken.add(path_key(fresh.target))
                ready.append(replace(plan, account_id=fresh.account_id))
        if not ready:
            return Batch("", failed=tuple(failed))
        operation = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
        items = [{"from": self.relative(p.source), "to": self.relative(p.target)} for p in ready]
        try:
            self._write(operation, items)
        except OSError as exc:  # without journal nothing is touched
            self._drop(operation)
            raise RenameError(IN_USE, str(exc)) from exc
        done: list[Renamed] = []
        moved: list[dict] = []
        for plan, item in zip(ready, items):
            try:
                move_file(plan.source, plan.target)
            except OSError as exc:
                failed.append((plan.source.name, EXISTS if isinstance(exc, FileExistsError) else IN_USE))
                continue
            moved.append(item)
            done.append(Renamed(operation, plan.source, plan.target, plan.account_id))
        if not moved:
            self._drop(operation)
            return Batch("", failed=tuple(failed))
        if len(moved) < len(items):
            try:
                self._write(operation, moved)
            except OSError:
                pass  # undo skips what was never renamed
        return Batch(operation, tuple(done), tuple(failed))

    def undo(self, operation: str) -> Renamed:
        """The old name back; ``source`` of the result is the name it had until now."""

        batch = self.undo_batch(operation)
        if batch.failed:
            raise RenameError(batch.failed[0][1])
        return batch.done[0]

    def undo_batch(self, operation: str) -> Batch:
        """What cannot be given back now stays in the journal, to try again."""

        try:
            data = json.loads((self.journal / operation / MANIFEST).read_text(encoding="utf-8"))
            items = data["items"]
        except (OSError, ValueError, KeyError) as exc:
            raise RenameError(GONE, str(exc)) from exc
        if data.get("undone") or not items:
            raise RenameError(GONE)
        running = self.running()
        done: list[Renamed] = []
        failed: list[tuple[str, str]] = []
        left: list[dict] = []
        for item in reversed(items):
            current, previous = self.root / item["to"], self.root / item["from"]
            if not current.exists() and previous.exists():
                continue  # never renamed (the app closed half way)
            reason = self.blocked(current, running)
            if not reason and path_key(current) != path_key(previous) and previous.exists():
                reason = EXISTS
            account = self.account_of(current) if self.library and not reason else None
            if not reason:
                try:
                    move_file(current, previous)
                except OSError:
                    reason = IN_USE
            if reason:
                failed.append((current.name, reason))
                left.insert(0, item)
                continue
            done.append(Renamed(operation, current, previous, account[0] if account else None))
        try:
            self._write(operation, left or items, undone=not left)
        except OSError:
            pass  # the names are back; the journal is only the record
        return Batch(operation, tuple(done), tuple(failed), len(left))
