"""Create and move library folders and accounts from the viewer (feat-uc2-42).

No Qt. It does not move anything itself: it asks ``FsOperationService`` for a plan, the window shows
the preview, and the same service executes (journal, catalog rows) and undoes. The status of the
accounts that cross a ``-Inactive`` / ``-Deleted`` folder is handled by ``AccountLifecycleService``,
as in the catalog of the app. ``media_index`` is keyed by account, not by path, so it needs nothing.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ig_orchestrator.library.account_lifecycle import AccountLifecycleService
from ig_orchestrator.library.compat_lite import lite_path_from_settings, mirror_to_lite
from ig_orchestrator.library.fsops import FsOperationService, FsOpsError
from ig_orchestrator.library.fsops_plan import Conflict, OpType, Plan
from ig_orchestrator.library.paths import rel_key, to_abs, to_rel

BUSY, OFFLINE, OUTSIDE, NOT_CATALOG = "busy", "offline", "outside", "not_catalog"


class MoveError(RuntimeError):
    """The operation cannot even be planned; ``code`` picks the text, ``detail`` is the raw reason."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code, self.detail = code, detail


@dataclass(frozen=True)
class Destination:
    id: int
    rel: str
    name: str
    parent_id: int | None


@dataclass
class Preview:
    """What the window shows before asking: the plan and the accounts whose status changes."""

    plan: Plan
    status: list[tuple[str, str]] = field(default_factory=list)  # (@username, DELETE|INACTIVATE|ACTIVATE)
    sources: list[Path] = field(default_factory=list)  # folders that leave their place
    targets: list[Path] = field(default_factory=list)  # and where they arrive


@dataclass
class Done:
    group: str
    messages: list[str]  # one per account whose status changed, and warnings
    accounts: list[int]


class LibraryMover:
    def __init__(self, connection: sqlite3.Connection, root: Path,
                 running: Callable[[], bool] = lambda: False) -> None:
        self.connection = connection
        self.root = Path(root)
        self.running = running
        self.fs = FsOperationService(connection, root=str(root))
        self.lifecycle = AccountLifecycleService(connection, fs=self.fs)

    # -- guards ---------------------------------------------------------------
    def blocked(self) -> str:
        """Why nothing can be changed now: ``''`` when it can."""

        if not self.root.is_dir():
            return OFFLINE
        if self.running():
            return BUSY
        return ""

    def _guard(self) -> None:
        if reason := self.blocked():
            raise MoveError(reason)

    # -- what a path is in the catalog -----------------------------------------
    def rel_of(self, path: Path) -> str:
        rel = to_rel(str(path), str(self.root))
        if rel is None:
            raise MoveError(OUTSIDE, str(path))
        return rel

    def account_id(self, path: Path) -> int | None:
        key = rel_key(self.rel_of(path))
        if not key:
            return None
        for account_id, rel in self.connection.execute(
                "SELECT id, rel_path FROM catalog_accounts WHERE rel_path IS NOT NULL AND rel_path <> ''"):
            if rel_key(str(rel)) == key:
                return int(account_id)
        return None

    def folder_id(self, path: Path) -> int | None:
        """A folder of the catalog (never an account). One that exists on disk but has no row yet
        is registered, as the app does when it adopts a folder."""

        rel = self.rel_of(path)
        if not rel or self.account_id(path) is not None:
            return None
        try:
            return self.fs.folder_id_for_rel(rel) or self.fs.ensure_folder_rows(rel)
        except (FsOpsError, sqlite3.Error):
            return None

    def can_move(self, path: Path) -> bool:
        """An account, or a folder below the categories (the app does not move a category)."""

        if self.account_id(path) is not None:
            return True
        return self.folder_id(path) is not None and "\\" in self.rel_of(path)

    def resolve(self, paths: list[Path]) -> dict[str, tuple[str, int]]:
        """What each path is in the catalog, read once: ``{key: ('account' | 'folder', id)}``.
        What the catalog does not know (or a category, which does not move) is not there."""

        wanted = {rel_key(self.rel_of(p)): rel_key(self.rel_of(p)) for p in paths}
        found: dict[str, tuple[str, int]] = {}
        for account_id, rel in self.connection.execute(
                "SELECT id, rel_path FROM catalog_accounts WHERE rel_path IS NOT NULL AND rel_path <> ''"):
            if (key := rel_key(str(rel))) in wanted:
                found[key] = ("account", int(account_id))
        for folder_id, rel in self.connection.execute(
                "SELECT id, rel_path FROM catalog_folders WHERE rel_path IS NOT NULL AND rel_path <> ''"):
            key = rel_key(str(rel))
            if key in wanted and key not in found and "\\" in key:
                found[key] = ("folder", int(folder_id))
        return found

    def can_move_all(self, paths: list[Path]) -> bool:
        return bool(paths) and len(self.resolve(paths)) == len({rel_key(self.rel_of(p)) for p in paths})

    def is_destination(self, path: Path) -> bool:
        """A folder of the catalog (not an account, not the library itself). Reads only: it is asked
        while the pointer goes over the tree."""

        try:
            rel = self.rel_of(path)
        except MoveError:
            return False
        key = rel_key(rel)
        if not key or not self.root.is_dir():
            return False
        known = (rel_key(str(r[0])) for r in self.connection.execute(
            "SELECT rel_path FROM catalog_folders WHERE rel_path IS NOT NULL"))
        return key in set(known)

    def destinations(self, leaving: Path | list[Path] | None = None) -> list[Destination]:
        """Every folder an account or folder can be moved into, by path. Without what is leaving and
        what is inside it: a folder cannot go into itself."""

        gone = [leaving] if isinstance(leaving, Path) else list(leaving or [])
        skips = [rel_key(self.rel_of(p)) for p in gone]
        rows = self.connection.execute(
            "SELECT id, name, rel_path, parent_id FROM catalog_folders"
            " WHERE rel_path IS NOT NULL AND rel_path <> ''").fetchall()
        found = [Destination(int(r[0]), str(r[2]), str(r[1]), r[3]) for r in rows]
        found = [d for d in found
                 if not any(rel_key(d.rel) == s or rel_key(d.rel).startswith(s + "\\") for s in skips)]
        return sorted(found, key=lambda d: rel_key(d.rel))

    # -- plans -----------------------------------------------------------------
    def plan_new_folder(self, parent: Path, name: str) -> Preview:
        self._guard()
        parent_id = self.folder_id(parent)
        if parent_id is None:
            raise MoveError(NOT_CATALOG, str(parent))
        try:
            return self._preview(self.fs.plan_mkdir(parent_id, name.strip()))
        except FsOpsError as exc:
            raise MoveError("plan", str(exc)) from exc

    def plan_move(self, path: Path, destination_id: int) -> Preview:
        """An account or a folder of the catalog into another folder. A name that is already
        there is a conflict: nothing is overwritten or renamed."""

        self._guard()
        try:
            account_id = self.account_id(path)
            if account_id is not None:
                plan = self.fs.plan_move_account(account_id, destination_id)
            elif (folder_id := self.folder_id(path)) is not None:
                plan = self.fs.plan_move_folder(folder_id, destination_id)
            else:
                raise MoveError(NOT_CATALOG, str(path))
            return self._preview(plan)
        except FsOpsError as exc:
            raise MoveError("plan", str(exc)) from exc

    def plan_move_many(self, paths: list[Path], destination_id: int) -> Preview:
        """Accounts and folders together, in one plan and one undo. What cannot move is left out with
        a note (it does not block the rest); what goes inside a selected folder travels with it."""

        self._guard()
        if len(paths) == 1:
            return self.plan_move(paths[0], destination_id)
        try:
            known = self.resolve(paths)
            dest = self.fs.folder(destination_id)
            plan = Plan(f"Mover {len(paths)} elemento(s) -> '{dest.rel_path or 'raiz'}'")
            folders, accounts = [], []
            for path in dict.fromkeys(paths):
                kind = known.get(rel_key(self.rel_of(path)))
                if kind is None:
                    plan.conflicts.append(Conflict("SKIPPED", f"'{path.name}' se omite: no se puede mover", False))
                elif kind[0] == "folder":
                    folders.append((path, kind[1]))
                else:
                    accounts.append((path, kind[1]))
            inside = [rel_key(self.rel_of(p)) for p, _ in folders]
            kept = []
            for path, account_id in accounts:
                key = rel_key(self.rel_of(path))
                if any(key.startswith(f + "\\") for f in inside):
                    plan.conflicts.append(
                        Conflict("SKIPPED", f"'{path.name}' se omite: va dentro de una carpeta seleccionada", False))
                else:
                    kept.append(account_id)
            parts = []
            if folders:
                parts.append(self.fs.plan_move_folders([i for _, i in folders], destination_id))
            if kept:
                parts.append(self.fs.plan_move_accounts(kept, destination_id))
            taken: set[str] = set()
            for part in parts:
                plan.conflicts += [c for c in part.conflicts if c.code != "NOTHING_TO_DO"]
                for step in part.steps:
                    if rel_key(step.dst_rel) in taken:  # a folder and an account with the same name
                        plan.conflicts.append(Conflict(
                            "SKIPPED", f"'{step.src_rel}' se omite: otro elemento llega con el mismo nombre", False))
                        continue
                    taken.add(rel_key(step.dst_rel))
                    plan.steps.append(step)
                plan.affected_accounts += part.affected_accounts
                plan.affected_folders += part.affected_folders
            if not plan.steps:
                plan.conflicts.append(Conflict("NOTHING_TO_DO", "Ninguno de los elementos seleccionados se puede mover"))
            return self._preview(plan)
        except FsOpsError as exc:
            raise MoveError("plan", str(exc)) from exc

    def _preview(self, plan: Plan) -> Preview:
        moves = [s for s in plan.steps if s.op_type is OpType.MOVE_DIR and s.src_rel and s.dst_rel]
        return Preview(plan, self._status(plan),
                       [Path(to_abs(s.src_rel, str(self.root))) for s in moves],
                       [Path(to_abs(s.dst_rel, str(self.root))) for s in moves])

    def _status(self, plan: Plan) -> list[tuple[str, str]]:
        return [("@" + name, kind) for _id, name, kind in self.lifecycle.preview_status_changes(plan)]

    # -- execution -------------------------------------------------------------
    def execute(self, preview: Preview) -> Done:
        self._guard()
        try:
            group = self.fs.execute(preview.plan)
        except FsOpsError as exc:
            raise MoveError("execute", str(exc)) from exc
        accounts = self.lifecycle.affected_accounts(group)
        messages = self.lifecycle.sync_with_location(accounts, group)
        messages += self._mirror()
        self.connection.commit()
        return Done(group, messages, accounts)

    def undo_reason(self, group: str) -> str:
        """``''`` when it can be undone, else why not."""

        if reason := self.blocked():
            return reason
        ok, why = self.fs.can_undo(group)
        return "" if ok else (why or "plan")

    def undo(self, group: str) -> Done:
        self._guard()
        try:
            undone = self.fs.undo(group)
        except FsOpsError as exc:
            raise MoveError("undo", str(exc)) from exc
        self.lifecycle.restore_after_undo(group)
        accounts = self.lifecycle.affected_accounts(undone)
        messages = self.lifecycle.sync_with_location(accounts, undone)
        messages += self._mirror()
        self.connection.commit()
        return Done(undone, messages, accounts)

    def _mirror(self) -> list[str]:
        """The old ``accounts_lite`` follows; if it is not reachable it does not fail the operation."""

        try:
            lite = lite_path_from_settings(self.connection)
            if lite is not None:
                mirror_to_lite(self.connection, lite, str(self.root))
        except (sqlite3.Error, OSError) as exc:
            return [f"accounts_lite: {exc}"]
        return []
