"""Move files between folders of one tree (feat-uc2-48), with preview, journal and undo. No Qt.

In Downloads any folder is a destination. In the library only an account folder or its ``reels``,
``story`` and ``highlights``; folders created or left empty there go through
``FsOperationService``. Names are kept and nothing is overwritten.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ig_orchestrator.library.fsops import FsOperationService, FsOpsError
from ig_orchestrator.library.fsops_plan import OpType, Plan, Step
from ig_orchestrator.media_viewer.file_ops import (BUSY, EXISTS, GONE, IN_USE, MISSING, NO_CHANGE,
                                                   OUTSIDE, PROTECTED, SUFFIXED, FileRenamer, RenameError,
                                                   Renamed, move_file)
from ig_orchestrator.media_viewer.files import MEDIA_SUBFOLDERS, path_key
from ig_orchestrator.media_viewer.trash import MANIFEST, TrashService, is_residual

OTHER_ACCOUNT = "other_account"


@dataclass(frozen=True)
class MovePlan:
    source: Path
    target: Path
    problems: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    accounts: tuple[int, ...] = ()  # library: the ones to index again

    @property
    def can_run(self) -> bool:
        return not self.problems


@dataclass(frozen=True)
class Moved:
    operation: str  # empty when nothing was done
    done: tuple[Renamed, ...] = ()
    failed: tuple[tuple[str, str], ...] = ()  # name, code
    pruned: tuple[Path, ...] = ()  # folders left empty and removed
    accounts: frozenset = frozenset()
    left: int = 0  # undo: files still to be given back
    warnings: tuple[str, ...] = ()


class FileMover:
    def __init__(self, renamer: FileRenamer, trash: TrashService) -> None:
        """``renamer`` gives root, journal and guards; ``trash`` removes the folders left empty."""

        self.renamer, self.trash = renamer, trash
        self.root = renamer.root

    @property
    def library(self) -> bool:
        return self.renamer.library

    @property
    def fs(self) -> FsOperationService:
        return self.trash.fs

    # -- destinations ----------------------------------------------------------
    def _account(self, folder: Path) -> tuple | None:
        return self.renamer.account_of(folder / "_") if self.library else None

    def destination_problem(self, folder: Path, running: bool | None = None) -> str:
        folder = Path(folder)
        root, key = path_key(self.root), path_key(folder)
        if key != root and not key.startswith(root + os.sep):
            return OUTSIDE
        running = self.renamer.running() if running is None else running
        media = folder.name.lower() in MEDIA_SUBFOLDERS
        if self.library:
            account = self._account(folder)
            if account is None or not (path_key(account[2]) == key
                                       or (media and path_key(folder.parent) == path_key(account[2]))):
                return OUTSIDE
            if running:
                return BUSY
        elif running and key == root:
            return PROTECTED
        if folder.is_dir():
            return ""
        if folder.exists() or not (media and folder.parent.is_dir() and path_key(folder.parent) != root):
            return MISSING
        return ""

    def _group(self, path: Path) -> str:
        """Which account a file belongs to, to warn when it changes."""

        if self.library:
            account = self.renamer.account_of(path)
            return str(account[0]) if account else ""
        parts = Path(os.path.relpath(path, self.root)).parts
        return parts[0].casefold() if len(parts) > 1 else ""

    # -- preview ---------------------------------------------------------------
    def plan(self, sources: list[Path], folder: Path) -> list[MovePlan]:
        folder = Path(folder)
        running = self.renamer.running()
        destination = self.destination_problem(folder, running)
        taken: set[str] = set()
        plans = []
        for source in map(Path, sources):
            plan = self._plan(source, folder, destination, taken, running)
            if plan.can_run:
                taken.add(path_key(plan.target))
            plans.append(plan)
        return plans

    def _plan(self, source: Path, folder: Path, destination: str, taken: set[str], running: bool) -> MovePlan:
        target = folder / source.name
        if reason := destination or self.renamer.blocked(source, running):
            return MovePlan(source, target, (reason,))
        if path_key(source.parent) == path_key(folder):
            return MovePlan(source, target, (NO_CHANGE,))
        warnings: list[str] = []

        def used(path: Path) -> bool:
            return path_key(path) in taken or path.exists()

        if used(target):
            if not self.library:  # ``123 (1).jpg`` would slip past the renaming gate
                return MovePlan(source, target, (EXISTS,))
            number = 1
            while used(target):
                target = folder / f"{source.stem} ({number}){source.suffix}"
                number += 1
            warnings.append(SUFFIXED)
        before, after = self._group(source), self._group(target)
        if before and after and before != after:
            warnings.append(OTHER_ACCOUNT)
        accounts = tuple(sorted({int(a) for a in (before, after) if a})) if self.library else ()
        return MovePlan(source, target, (), tuple(warnings), accounts)

    def emptied(self, plans: list[MovePlan]) -> list[Path]:
        """Folders that will be left without files (media subfolders and account folders)."""

        gone = {path_key(p.source) for p in plans if p.can_run}
        kept = [path_key(p.target) for p in plans if p.can_run]
        root = path_key(self.root)
        found: dict[str, Path] = {}
        for plan in plans:
            if not plan.can_run:
                continue
            folder = plan.source.parent
            while path_key(folder) != root and path_key(folder) not in found:
                key = path_key(folder)
                if any(target.startswith(key + os.sep) for target in kept):
                    break
                if any(path_key(Path(where) / name) not in gone and not is_residual(name)
                       for where, _, names in os.walk(folder) for name in names):
                    break
                found[key] = folder
                if folder.name.lower() not in MEDIA_SUBFOLDERS:
                    break
                folder = folder.parent
        return list(found.values())

    # -- execute -----------------------------------------------------------------
    def _write(self, operation: str, data: dict) -> None:
        folder = self.renamer.journal / operation
        folder.mkdir(parents=True, exist_ok=True)
        (folder / MANIFEST).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def _make(self, folder: Path) -> None:
        """A missing media sub-folder."""

        if not self.library:
            folder.mkdir()
            return
        account = self._account(folder)
        rel = str(folder.relative_to(self.root))
        self.fs.execute(Plan(f"Crear {rel}", [Step(OpType.UNPRUNE_DIR, None, rel, account[0])]))

    def _remove_if_empty(self, folder: Path) -> None:
        if not folder.is_dir() or any(not is_residual(p.name) for p in folder.iterdir()):
            return
        if not self.library:
            for leftover in folder.iterdir():
                leftover.unlink()
            folder.rmdir()
            return
        account = self._account(folder)
        rel = str(folder.relative_to(self.root))
        self.fs.execute(Plan(f"Quitar {rel}", [Step(OpType.PRUNE_DIR, rel, None, account[0] if account else None)]))

    def execute(self, plans: list[MovePlan]) -> Moved:
        """Every file is checked again; what cannot be moved is left out and reported."""

        if not plans:
            return Moved("")
        folder = plans[0].target.parent
        ready: list[MovePlan] = []
        failed: list[tuple[str, str]] = []
        for before, fresh in zip(plans, self.plan([p.source for p in plans], folder)):
            if fresh.problems:
                failed.append((before.source.name, fresh.problems[0]))
            elif fresh.target != before.target:  # what was confirmed is taken now
                failed.append((before.source.name, EXISTS))
            else:
                ready.append(fresh)
        if not ready:
            return Moved("", failed=tuple(failed))
        operation = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
        data = {"date": f"{datetime.now():%Y-%m-%d %H:%M}", "type": "move", "created": [], "groups": [],
                "items": [{"from": self.renamer.relative(p.source), "to": self.renamer.relative(p.target)}
                          for p in ready]}
        sources: dict[int, str] = {}  # library account folders files are leaving
        if self.library:
            sources = {account[0]: account[1] for p in ready if (account := self.renamer.account_of(p.source))}
        try:
            self._write(operation, data)  # without journal nothing is touched
            if not folder.is_dir():
                self._make(folder)
                data["created"].append(self.renamer.relative(folder))
                self._write(operation, data)
        except (OSError, FsOpsError, sqlite3.Error) as exc:
            raise RenameError(IN_USE, str(exc)) from exc
        done: list[Renamed] = []
        moved: list[dict] = []
        accounts: set[int] = set()
        for plan, item in zip(ready, data["items"]):
            try:
                move_file(plan.source, plan.target)
            except OSError as exc:
                failed.append((plan.source.name, EXISTS if isinstance(exc, FileExistsError) else IN_USE))
                continue
            moved.append(item)
            accounts.update(plan.accounts)
            done.append(Renamed(operation, plan.source, plan.target))
        data["items"] = moved
        pruned, warnings = self._prune({item.source.parent for item in done}, sources, data) if done else ((), ())
        if not done:
            if data["created"]:
                self._remove_if_empty(folder)
            (self.renamer.journal / operation / MANIFEST).unlink(missing_ok=True)
            return Moved("", failed=tuple(failed))
        try:
            self._write(operation, data)
        except OSError as exc:
            warnings = (*warnings, str(exc))
        return Moved(operation, tuple(done), tuple(failed), pruned, frozenset(accounts), warnings=warnings)

    def _prune(self, folders: set[Path], sources: dict[int, str], data: dict) -> tuple[tuple, tuple]:
        if not self.library:
            return tuple(self.trash._prune(folders, self.renamer.running())), ()
        self.trash.load_accounts()
        prunes = [self.fs.plan_prune_account(account_id) for account_id in sorted(sources)]
        removed, groups = self.trash.remove_folders([p for p in prunes if p.folders])
        data["groups"] = groups
        warnings, self.trash.warnings = tuple(self.trash.warnings), []
        return tuple(removed), warnings

    # -- undo ----------------------------------------------------------------------
    def undo(self, operation: str) -> Moved:
        try:
            data = json.loads((self.renamer.journal / operation / MANIFEST).read_text(encoding="utf-8"))
            items = data["items"]
        except (OSError, ValueError, KeyError) as exc:
            raise RenameError(GONE, str(exc)) from exc
        if data.get("undone") or not items:
            raise RenameError(GONE)
        running = self.renamer.running()
        if self.library:
            if running:
                raise RenameError(BUSY)
            self.trash.load_accounts()
            # the folders (and cards) that the move removed come back first
            while data["groups"]:
                if not self.trash.undo_folders(data["groups"][-1]):
                    detail, self.trash.warnings = "; ".join(self.trash.warnings), []
                    raise RenameError(IN_USE, detail)
                data["groups"].pop()
                self._write(operation, data)
        done: list[Renamed] = []
        failed: list[tuple[str, str]] = []
        left: list[dict] = []
        accounts: set[int] = set()
        for item in reversed(items):
            current, previous = self.root / item["to"], self.root / item["from"]
            if not current.exists() and previous.exists():
                continue  # never moved (the app closed half way)
            reason = self.renamer.blocked(current, running)
            if not reason and previous.exists():
                reason = EXISTS
            if not reason and running and path_key(previous.parent) == path_key(self.root):
                reason = PROTECTED
            if not reason:
                try:
                    if not previous.parent.is_dir():
                        if not self.library:
                            previous.parent.mkdir(parents=True, exist_ok=True)
                        elif previous.parent.parent.is_dir() and not self.destination_problem(previous.parent):
                            self._make(previous.parent)
                    both = [self.renamer.account_of(p) for p in (current, previous)] if self.library else []
                    if not previous.parent.is_dir():
                        reason = MISSING
                    else:
                        move_file(current, previous)
                        accounts.update(a[0] for a in both if a)
                except (OSError, FsOpsError, sqlite3.Error):
                    reason = IN_USE
            if reason:
                failed.append((current.name, reason))
                left.insert(0, item)
                continue
            done.append(Renamed(operation, current, previous))
        pruned: list[Path] = []
        if not left:
            for rel in data["created"]:
                folder = self.root / rel
                try:
                    self._remove_if_empty(folder)
                except (OSError, FsOpsError, sqlite3.Error):
                    continue
                if not folder.exists():
                    pruned.append(folder)
        data["items"], data["undone"] = left or items, not left
        try:
            self._write(operation, data)
        except OSError:
            pass
        return Moved(operation, tuple(done), tuple(failed), tuple(pruned), frozenset(accounts), len(left))


