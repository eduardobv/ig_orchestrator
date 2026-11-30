"""Files of the quarantine: ``LIBRARY\\07.Quarantine\\<username>``.

A special, temporary folder. It is not part of the catalog (the scanner never enters it). Files are
merged without overwriting (a name clash aborts) and "delete" goes to the library trash.
Moving the downloads of a batch in or out is a documented exception to ``FsOperationService``,
like renaming and staging.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from ig_orchestrator.library.fsops import FsOperationService
from ig_orchestrator.library.paths import to_abs
from ig_orchestrator.library.rules import quarantine_folder_rel
from ig_orchestrator.library.trash import TrashService
from ig_orchestrator.quarantine.service import (
    DELETED,
    IN_QUARANTINE,
    RETURNED,
    TRASHED,
    QuarantineEntry,
    QuarantineError,
    QuarantineService,
    folder_has_files,
)
from ig_orchestrator.renaming.mover import MOVED, move_folder_to


def _prune_empty(folder: str) -> None:
    """Remove *folder* when it only holds empty directories."""

    if not os.path.isdir(folder) or folder_has_files(folder):
        return
    for current, _dirs, _names in os.walk(folder, topdown=False):
        try:
            os.rmdir(current)
        except OSError:
            pass


def _move_or_raise(source: str, destination: str) -> None:
    moved = move_folder_to(source, destination)
    if moved.status != MOVED:
        clashes = ", ".join(os.path.basename(path) for path in moved.conflicts[:3])
        raise QuarantineError(
            f"No se pudo mover {source} a {destination}: {moved.detail}" + (f" ({clashes})" if clashes else "")
        )


class QuarantineDisk:
    def __init__(
        self, connection: sqlite3.Connection, *, root: str | None = None, instance: str | None = None
    ) -> None:
        self.conn = connection
        self.fs = FsOperationService(connection, root=root)
        self.service = QuarantineService(connection, instance=instance)

    # ------------------------------------------------------------- paths
    def is_online(self) -> bool:
        return bool(self.fs.root) and self.fs.is_online()

    def folder_rel(self, entry: QuarantineEntry) -> str:
        return f"{quarantine_folder_rel(self.conn)}\\{entry.username}"

    def folder(self, entry: QuarantineEntry) -> str:
        return to_abs(self.folder_rel(entry), self.fs.root)

    def base_folder(self) -> str:
        return to_abs(quarantine_folder_rel(self.conn), self.fs.root)

    def current_folder(self, entry: QuarantineEntry, working_folder: Path | None) -> str | None:
        """Where the downloads of the entry are right now (``None`` if there is no folder)."""

        candidates = []
        if entry.disk_state == IN_QUARANTINE and self.is_online():
            candidates.append(self.folder(entry))
        if working_folder is not None:
            candidates.append(str(Path(working_folder) / entry.username))
        return next((path for path in candidates if os.path.isdir(path)), None)

    def _require_library(self) -> None:
        if not self.is_online():
            raise QuarantineError("La biblioteca (G:) no esta disponible: el movimiento queda pendiente")

    # ------------------------------------------------------------- moves
    def move_in(self, entry: QuarantineEntry, working_folder: Path | None) -> QuarantineEntry:
        """Downloads go to the quarantine folder as they are; without downloads an empty folder."""

        self._require_library()
        target = self.folder(entry)
        source = str(Path(working_folder) / entry.username) if working_folder is not None else ""
        had_files = bool(source) and folder_has_files(source)
        if source and os.path.isdir(source):
            _move_or_raise(source, target)
            detail = f"descargas movidas sin renombrar desde {source}"
        else:
            os.makedirs(target, exist_ok=True)
            detail = "carpeta creada sin descargas"
        self.service.update(entry.id, disk_state=IN_QUARANTINE)
        self.service.log(entry.id, "MOVED_IN", f"{detail} a {self.folder_rel(entry)}")
        self.service.refresh_case(entry.id, had_files)
        return self.service.get(entry.id)

    def return_to_working(self, entry: QuarantineEntry, working_folder: Path) -> QuarantineEntry:
        """Bring the quarantined files back to the download folder (to rename or release them)."""

        if entry.disk_state != IN_QUARANTINE:
            return entry
        self._require_library()
        source = self.folder(entry)
        target = str(Path(working_folder) / entry.username)
        if folder_has_files(source):
            _move_or_raise(source, target)
            detail = f"ficheros devueltos a {target}"
        else:
            _prune_empty(source)
            detail = "carpeta vacia eliminada"
        self.service.update(entry.id, disk_state=RETURNED)
        self.service.log(entry.id, "MOVED_OUT", detail)
        self.conn.commit()
        return self.service.get(entry.id)

    def keep_placeholder(self, entry: QuarantineEntry) -> None:
        """The entry stays after its files left: keep an (empty) folder with its name."""

        if self.is_online():
            os.makedirs(self.folder(entry), exist_ok=True)
            self.service.update(entry.id, disk_state=IN_QUARANTINE)
            self.conn.commit()

    def release(self, entry: QuarantineEntry, working_folder: Path, reason: str) -> int | None:
        """Take the account out of the quarantine. Returns the open batch where it is completed again."""

        entry = self.return_to_working(entry, working_folder)
        batch_id = self.service.complete_open_batch_account(entry)
        self.service.close(entry.id, "RELEASED", reason)
        return batch_id

    def discard(self, entry: QuarantineEntry, working_folder: Path | None) -> int | None:
        """Delete: only the quarantine files go to the trash. The database keeps history and URLs.

        Returns the trash item id (``None`` when there was nothing to keep).
        """

        self._require_library()
        entry = self.move_in(entry, working_folder) if entry.disk_state != IN_QUARANTINE else entry
        folder = self.folder(entry)
        item_id = None
        if folder_has_files(folder):
            item_id = TrashService(self.conn, root=self.fs.root).add_quarantine_folder(
                entry.catalog_account_id, entry.id, self.folder_rel(entry)
            )
        else:
            _prune_empty(folder)
        if entry.is_new_account:
            # nothing is linked to a new account: it only stays as history
            self.conn.execute(
                "UPDATE catalog_accounts SET status_id = (SELECT id FROM catalog_account_statuses"
                " WHERE code = 'DELETED'), deleted_at = datetime('now'), updated_at = datetime('now') WHERE id = ?",
                (entry.catalog_account_id,),
            )
        self.service.update(entry.id, disk_state=TRASHED)
        self.service.close(
            entry.id, DELETED,
            "ficheros enviados a la papelera" if item_id is not None else "no habia ficheros",
        )
        return item_id

    def rename_folders(self, old_username: str, new_username: str, working_folder: Path | None) -> None:
        """The account changed its name: its quarantine and pending download folders follow."""

        if old_username == new_username:
            return
        bases = []
        if self.is_online():
            bases.append(self.base_folder())
        if working_folder is not None:
            bases.append(str(working_folder))
        for base in bases:
            source = os.path.join(base, old_username)
            target = os.path.join(base, new_username)
            if not os.path.isdir(source):
                continue
            if old_username.casefold() == new_username.casefold():
                os.rename(source, target)
            else:
                _move_or_raise(source, target)


__all__ = ["QuarantineDisk"]
