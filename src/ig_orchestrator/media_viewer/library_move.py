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
from ig_orchestrator.library.fsops_plan import OpType, Plan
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

    def destinations(self, leaving: Path | None = None) -> list[Destination]:
        """Every folder an account or folder can be moved into, by path. Without ``leaving`` and
        what is inside it: a folder cannot go into itself."""

        skip = rel_key(self.rel_of(leaving)) if leaving is not None else None
        rows = self.connection.execute(
            "SELECT id, name, rel_path, parent_id FROM catalog_folders"
            " WHERE rel_path IS NOT NULL AND rel_path <> ''").fetchall()
        found = [Destination(int(r[0]), str(r[2]), str(r[1]), r[3]) for r in rows]
        if skip:
            found = [d for d in found if not (rel_key(d.rel) == skip or rel_key(d.rel).startswith(skip + "\\"))]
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
