"""Delete files of the library to a trash on the same disk (feat-uc2-37). No Qt.

Only files inside an account folder of the catalog; they go to the trash. Folders left empty are
removed by ``FsOperationService`` (feat-uc2-38), and restoring brings them and the card back.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Callable
from pathlib import Path

from ig_orchestrator.db.discarded import Discard, DiscardedRepository
from ig_orchestrator.library.fsops import FsOperationService, FsOpsError
from ig_orchestrator.library.prune import SUBFOLDERS, Prune, pruned_group
from ig_orchestrator.library.paths import rel_key
from ig_orchestrator.library.rules import quarantine_folder_rel
from ig_orchestrator.media_viewer.files import Entry, file_kind, media_id_of, path_key
from ig_orchestrator.media_viewer.trash import MISSING, OUTSIDE, DeleteResult, TrashService

LIBRARY_TRASH = Path(".trash") / "files"
FOLDER, BUSY, NOT_EMPTY = "folder", "busy", "not_empty"
ORIGIN = "library"

_KINDS = {"reels": "reel", "story": "story", "highlights": "highlight"}


class LibraryTrash(TrashService):
    def __init__(
        self,
        root: Path,
        connection: sqlite3.Connection,
        discards: DiscardedRepository | None = None,
        running: Callable[[], bool] = lambda: False,
    ) -> None:
        super().__init__(root, Path(root) / LIBRARY_TRASH, discards, running)
        self.connection = connection
        self.fs = FsOperationService(connection, root=str(root))
        self.warnings: list[str] = []
        self._accounts: dict[str, tuple[int, str, Path]] = {}
        self.affected: set[int] = set()  # accounts to list again

    # -- accounts ------------------------------------------------------------
    def load_accounts(self) -> None:
        """Fresh from the catalog: folders move."""

        quarantine = rel_key(quarantine_folder_rel(self.connection))
        self._accounts = {}
        for account_id, username, rel_path in self.connection.execute(
            "SELECT id, username, rel_path FROM catalog_accounts"
            " WHERE rel_path IS NOT NULL AND rel_path <> ''"
        ).fetchall():
            rel = str(rel_path).strip("\\")
            key = rel_key(rel)
            if key.startswith(".") or key == quarantine or key.startswith(quarantine + "\\"):
                continue
            folder = self.root / rel
            self._accounts[path_key(folder)] = (int(account_id), str(username), folder)

    def account_of(self, path: Path) -> tuple[int, str, Path] | None:
        for folder in path.parents:
            if found := self._accounts.get(path_key(folder)):
                return found
        return None

    # -- what can be deleted -------------------------------------------------
    def blocked(self, path: Path, running: bool | None = None) -> str | None:
        if not self._parts(path):
            return OUTSIDE
        if not path.exists():
            return MISSING
        if path.is_dir():
            return FOLDER
        if self.account_of(path) is None:
            return OUTSIDE
        if self.running() if running is None else running:
            return BUSY
        return super().blocked(path, False)  # still being written

    def plan(self, entries: list[Entry]) -> tuple[list[Entry], list[tuple[str, str]], dict[str, int]]:
        """What a deletion would do: ``(allowed, skipped, files per account)``."""

        self.load_accounts()
        running = self.running()
        allowed, skipped, accounts = [], [], {}
        for entry in entries:
            if reason := self.blocked(entry.path, running):
                skipped.append((entry.name, reason))
                continue
            allowed.append(entry)
            name = self.account_of(entry.path)[1]
            accounts[name] = accounts.get(name, 0) + 1
        return allowed, skipped, accounts

    def preview_prunes(self, entries: list[Entry]) -> list[Prune]:
        """The folders that deleting those files would leave empty."""

        gone: dict[int, set[str]] = {}
        for entry in entries:
            if account := self.account_of(entry.path):
                gone.setdefault(account[0], set()).add(os.path.normcase(str(entry.path)))
        found = (self.fs.plan_prune_account(account_id, paths) for account_id, paths in gone.items())
        return [p for p in found if p.folders]

    def empty_folders(self, entries: list[Entry]) -> tuple[list[Prune], list[tuple[str, str]]]:
        """What deleting those (empty) folders would do: ``(one plan per account, skipped)``."""

        self.load_accounts()
        running = self.running()
        plans: dict[int, Prune] = {}
        skipped: list[tuple[str, str]] = []
        for entry in entries:
            account = self.account_of(entry.path / "_")  # the folder itself counts
            key = path_key(entry.path)
            if running:
                skipped.append((entry.name, BUSY))
                continue
            if not entry.path.is_dir():
                skipped.append((entry.name, MISSING))
                continue
            if account is None or (path_key(account[2]) != key and not (
                    path_key(entry.path.parent) == path_key(account[2])
                    and entry.name.lower() in SUBFOLDERS)):
                skipped.append((entry.name, OUTSIDE))
                continue
            prune = plans.get(account[0]) or self.fs.plan_prune_account(account[0])
            if any(path_key(Path(self.fs.abs(folder))) == key for folder in prune.folders):
                plans[account[0]] = prune
            else:
                skipped.append((entry.name, NOT_EMPTY))
        return list(plans.values()), skipped

    def remove_folders(self, prunes: list[Prune]) -> tuple[list[Path], list[str]]:
        """Run the plans: ``(removed folders, operation groups for undo)``."""

        removed: list[Path] = []
        groups: list[str] = []
        for prune in prunes:
            account_id = prune.plan.steps[0].account_id
            try:
                groups.append(self.fs.execute(prune.plan))
            except (FsOpsError, sqlite3.Error, OSError) as exc:
                self.warnings.append(str(exc))
                continue
            self.affected.add(account_id)
            removed += [Path(self.fs.abs(folder)) for folder in prune.folders]
        return removed, groups

    def undo_folders(self, group: str) -> bool:
        """Folders (and card) of one removal back. ``False`` with a warning when it cannot."""

        try:
            self.fs.undo(group)
        except (FsOpsError, sqlite3.Error, OSError) as exc:
            self.warnings.append(str(exc))
            return False
        self.load_accounts()
        return True

    def delete(self, entries: list[Entry], *, arrival: bool = False,
               kept: set[tuple[str, str]] = frozenset(), prune: bool = True) -> DeleteResult:
        self.load_accounts()
        return super().delete(entries, kept=kept, prune=prune)

    def restore(self, refs: list[str]):
        self.load_accounts()
        result = super().restore(refs)
        for path in result.restored:
            if account := self.account_of(path):
                self.affected.add(account[0])
        return result

    # -- hooks of TrashService ----------------------------------------------
    def _extra(self, path: Path) -> dict:
        account_id, username, folder = self.account_of(path)
        self.affected.add(account_id)
        return {"account_id": account_id, "username": username, "inside": path.relative_to(folder).as_posix()}

    def _target(self, item: dict) -> Path | None:
        """Where the account is now; ``None`` if it has no folder (restoring would invent one)."""

        account_id = item.get("account_id")
        if (folder := self._folder_of(item)) is None:
            group = pruned_group(self.connection, account_id)
            if group is None or not self.undo_folders(group):
                return None
            self.affected.add(account_id)
            folder = self._folder_of(item)
        return None if folder is None else folder / item["inside"]

    def _folder_of(self, item: dict) -> Path | None:
        """By id and name: the id of a deleted card can be given to another account."""

        for account_id, username, folder in self._accounts.values():
            if account_id != item.get("account_id") or not folder.is_dir():
                continue
            names = {username.casefold()} | {str(r[0]).casefold() for r in self.connection.execute(
                "SELECT username FROM account_usernames WHERE catalog_account_id = ?", (account_id,))}
            if str(item.get("username", username)).casefold() in names:
                return folder
        return None

    def _discard_of(self, file: Path, ref: str, origin: str) -> Discard | None:
        media_id = media_id_of(file.name)
        account = self.account_of(file)
        if not media_id or account is None or file_kind(file.name) == "other":
            return None
        parts = file.relative_to(account[2]).parts
        kind = next((_KINDS[p.lower()] for p in parts[:-1] if p.lower() in _KINDS), "post")
        return Discard(account[1], kind, media_id, file.name, ref, ORIGIN)

    def _keep_discards(self, discards: list[Discard]) -> list[Discard]:
        """Not when the account still has another copy of that media: it is not discarded."""

        folders = {name: folder for _, name, folder in self._accounts.values()}
        left: dict[str, set[str]] = {}
        for name in {d.username for d in discards}:
            left[name] = {
                media_id_of(file) for _, _, files in os.walk(folders[name]) for file in files
            }
        return [d for d in discards if d.media_id not in left[d.username]]

    def _prune(self, folders: set[Path], running: bool) -> list[Path]:
        ids = {account[0] for f in folders if (account := self.account_of(f / "_"))}
        prunes = [self.fs.plan_prune_account(account_id) for account_id in sorted(ids)]
        return self.remove_folders([p for p in prunes if p.folders])[0]
