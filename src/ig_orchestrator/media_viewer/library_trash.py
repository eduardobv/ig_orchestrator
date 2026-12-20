"""Delete files of the library to a trash on the same disk (feat-uc2-37). No Qt.

Only files inside an account folder of the catalog. No folder is ever removed here, not even
an empty one. Each item remembers its account, so restoring follows it if it was moved.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Callable
from pathlib import Path

from ig_orchestrator.db.discarded import Discard, DiscardedRepository
from ig_orchestrator.library.paths import rel_key
from ig_orchestrator.library.rules import quarantine_folder_rel
from ig_orchestrator.media_viewer.files import Entry, file_kind, media_id_of, path_key
from ig_orchestrator.media_viewer.trash import MISSING, OUTSIDE, TrashService

LIBRARY_TRASH = Path(".trash") / "files"
FOLDER, BUSY = "folder", "busy"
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

    def delete(self, entries: list[Entry], *, arrival: bool = False):
        self.load_accounts()
        return super().delete(entries, arrival=False)

    def restore(self, refs: list[str]):
        self.load_accounts()
        result = super().restore(refs)
        for path in result.restored:
            if account := self.account_of(path):
                self.affected.add(account[0])
        return result

    # -- hooks of TrashService ----------------------------------------------
    def _extra(self, path: Path) -> dict:
        account_id, _, folder = self.account_of(path)
        self.affected.add(account_id)
        return {"account_id": account_id, "inside": path.relative_to(folder).as_posix()}

    def _target(self, item: dict) -> Path | None:
        """Where the account is now; ``None`` if it has no folder (restoring would invent one)."""

        for account_id, _, folder in self._accounts.values():
            if account_id == item.get("account_id") and folder.is_dir():
                return folder / item["inside"]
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
        return []  # empty folders and account records: feat-uc2-38
