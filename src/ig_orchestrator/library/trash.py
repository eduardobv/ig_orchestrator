"""Quarantine ("papelera") for library account folders.

Deleting an account moves its folder to ``LIBRARY\\.trash\\<stamp>__<username>`` on the same volume
(an instant rename). It can be restored while the original place is free; only an explicit,
typed confirmation removes it for good.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from ig_orchestrator.filesystem.run_lock import marks_library
from ig_orchestrator.library.fsops import FsOperationService
from ig_orchestrator.library.paths import to_abs

TRASH_DIR = ".trash"
CONFIRM_WORD = "ELIMINAR"
QUARANTINED, RESTORED, PURGED = "QUARANTINED", "RESTORED", "PURGED"


RETENTION_SETTING = "trash.retention_days"


def configured_retention_days(conn: sqlite3.Connection) -> int | None:
    """Days a trashed account is kept before it is offered for permanent deletion (``None`` = no limit)."""

    try:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (RETENTION_SETTING,)).fetchone()
    except sqlite3.OperationalError:
        return None
    try:
        days = int(str(row[0]).strip()) if row is not None else 0
    except ValueError:
        return None
    return days if days > 0 else None


class TrashError(RuntimeError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(slots=True)
class TrashItem:
    id: int
    account_id: int
    username: str
    original_rel: str
    trash_rel: str
    files: int
    bytes: int
    deleted_at: str
    status: str
    expires_at: str = ""


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS trash_items (
            id INTEGER PRIMARY KEY,
            catalog_account_id INTEGER NOT NULL REFERENCES catalog_accounts(id),
            original_rel TEXT NOT NULL,
            trash_rel TEXT NOT NULL,
            previous_status_id INTEGER,
            files INTEGER DEFAULT 0,
            bytes INTEGER DEFAULT 0,
            deleted_at TEXT NOT NULL,
            expires_at TEXT,
            status TEXT NOT NULL
        )
        """
    )
    columns = {str(row[1]) for row in conn.execute("PRAGMA table_info(trash_items)")}
    if "quarantine_entry_id" not in columns:  # feat-uc2-33: files of a quarantine entry
        conn.execute("ALTER TABLE trash_items ADD COLUMN quarantine_entry_id INTEGER")
    conn.commit()


def _stats(folder: str) -> tuple[int, int]:
    files = size = 0
    for current, _dirs, names in os.walk(folder):
        for name in names:
            files += 1
            try:
                size += os.path.getsize(os.path.join(current, name))
            except OSError:
                pass
    return files, size


class TrashService:
    def __init__(self, conn: sqlite3.Connection, *, root: str | None = None) -> None:
        self.conn = conn
        self.fs = FsOperationService(conn, root=root)
        ensure_schema(conn)

    # ------------------------------------------------------------- checks
    def blockers(self, account_id: int) -> list[str]:
        """Reasons why the account cannot be deleted right now (empty list = allowed)."""

        row = self.conn.execute("SELECT username, rel_path FROM catalog_accounts WHERE id = ?", (account_id,)).fetchone()
        if row is None:
            return ["La cuenta no existe"]
        reasons = []
        if not self.fs.is_online():
            reasons.append("La biblioteca (G:) no esta disponible")
        elif not row["rel_path"] or not os.path.isdir(self.fs.abs(str(row["rel_path"]))):
            reasons.append("La cuenta no tiene carpeta en la biblioteca")
        if self.fs._busy_accounts([account_id]):  # noqa: SLF001 - same rule as moves
            reasons.append("Esta en un lote en ejecucion")
        try:
            staged = self.conn.execute(
                "SELECT 1 FROM staged_accounts WHERE catalog_account_id = ? AND status <> 'DUMPED' LIMIT 1", (account_id,)
            ).fetchone()
        except sqlite3.OperationalError:
            staged = None
        if staged is not None:
            reasons.append("Tiene datos pendientes de volcar en el almacen")
        return reasons

    # ------------------------------------------------------------ actions
    @marks_library("-trash")
    def quarantine(self, account_id: int, *, retention_days: int | None = None) -> int:
        retention_days = retention_days if retention_days is not None else configured_retention_days(self.conn)
        reasons = self.blockers(account_id)
        if reasons:
            raise TrashError("; ".join(reasons))
        row = self.conn.execute(
            "SELECT username, rel_path, status_id FROM catalog_accounts WHERE id = ?", (account_id,)
        ).fetchone()
        stamp = _now().strftime("%Y%m%d_%H%M%S")
        trash_rel = f"{TRASH_DIR}\\{stamp}__{row['username']}"
        source = self.fs.abs(str(row["rel_path"]))
        target = self.fs.abs(trash_rel)
        files, size = _stats(source)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.exists(target):
            raise TrashError("Ya existe un elemento con ese nombre en la papelera")
        os.rename(source, target)
        deleted_id = self.conn.execute("SELECT id FROM catalog_account_statuses WHERE code = 'DELETED'").fetchone()[0]
        expires = (_now() + timedelta(days=retention_days)).isoformat(timespec="seconds") if retention_days else None
        cursor = self.conn.execute(
            "INSERT INTO trash_items (catalog_account_id, original_rel, trash_rel, previous_status_id, files, bytes,"
            " deleted_at, expires_at, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'QUARANTINED')",
            (account_id, row["rel_path"], trash_rel, row["status_id"], files, size, _now().isoformat(timespec="seconds"), expires),
        )
        self.conn.execute(
            "UPDATE catalog_accounts SET previous_rel_path = rel_path, rel_path = NULL, disk_state = 'TRASHED',"
            " status_id = ?, deleted_at = ?, updated_at = ? WHERE id = ?",
            (deleted_id, _now().isoformat(timespec="seconds"), _now().isoformat(timespec="seconds"), account_id),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def add_quarantine_folder(
        self, account_id: int, entry_id: int, folder_rel: str, *, retention_days: int | None = None
    ) -> int:
        """feat-uc2-33: trash the quarantine files only; the catalog account is not touched."""

        retention_days = retention_days if retention_days is not None else configured_retention_days(self.conn)
        source = self.fs.abs(folder_rel)
        stamp = _now().strftime("%Y%m%d_%H%M%S")
        trash_rel = f"{TRASH_DIR}\\{stamp}__quarantine__{os.path.basename(source)}"
        target = self.fs.abs(trash_rel)
        if os.path.exists(target):
            raise TrashError("Ya existe un elemento con ese nombre en la papelera")
        files, size = _stats(source)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.rename(source, target)
        expires = (_now() + timedelta(days=retention_days)).isoformat(timespec="seconds") if retention_days else None
        cursor = self.conn.execute(
            "INSERT INTO trash_items (catalog_account_id, original_rel, trash_rel, previous_status_id, files, bytes,"
            " deleted_at, expires_at, status, quarantine_entry_id)"
            " VALUES (?, ?, ?, NULL, ?, ?, ?, ?, 'QUARANTINED', ?)",
            (account_id, folder_rel, trash_rel, files, size, _now().isoformat(timespec="seconds"), expires, entry_id),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def _restore_quarantine_folder(self, item: sqlite3.Row) -> None:
        source, target = self.fs.abs(item["trash_rel"]), self.fs.abs(item["original_rel"])
        if not os.path.isdir(source):
            raise TrashError("La carpeta ya no esta en la papelera")
        if os.path.exists(target):
            raise TrashError("El sitio original esta ocupado: libera esa carpeta primero")
        entry = self.conn.execute(
            "SELECT id, is_new_account FROM quarantine_entries WHERE id = ?", (item["quarantine_entry_id"],)
        ).fetchone()
        if entry is not None and self.conn.execute(
            "SELECT 1 FROM quarantine_entries WHERE catalog_account_id = ? AND state = 'ACTIVE' AND id <> ?",
            (item["catalog_account_id"], entry["id"]),
        ).fetchone():
            raise TrashError("La cuenta ya tiene otra entrada activa en cuarentena")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.rename(source, target)
        now = _now().isoformat(timespec="seconds")
        if entry is not None:
            self.conn.execute(
                "UPDATE quarantine_entries SET state = 'ACTIVE', disk_state = 'IN_QUARANTINE', closed_at = NULL,"
                " closed_reason = NULL, updated_at = ? WHERE id = ?",
                (now, entry["id"]),
            )
            self.conn.execute(
                "INSERT INTO quarantine_events (entry_id, at, kind, instance, detail)"
                " VALUES (?, ?, 'RESTORED', NULL, 'ficheros restaurados desde la papelera')",
                (entry["id"], now),
            )
            if entry["is_new_account"]:
                self.conn.execute(
                    "UPDATE catalog_accounts SET status_id = (SELECT id FROM catalog_account_statuses"
                    " WHERE code = 'ENABLED'), deleted_at = NULL, updated_at = ? WHERE id = ?",
                    (now, item["catalog_account_id"]),
                )
        self.conn.execute("UPDATE trash_items SET status = 'RESTORED' WHERE id = ?", (item["id"],))
        self.conn.commit()

    @marks_library("-restore")
    def restore(self, item_id: int) -> None:
        item = self._item(item_id)
        if item["status"] != QUARANTINED:
            raise TrashError("El elemento ya no esta en la papelera")
        if not self.fs.is_online():
            raise TrashError("La biblioteca (G:) no esta disponible")
        if item["quarantine_entry_id"] is not None:
            self._restore_quarantine_folder(item)
            return
        source, target = self.fs.abs(item["trash_rel"]), self.fs.abs(item["original_rel"])
        if not os.path.isdir(source):
            raise TrashError("La carpeta ya no esta en la papelera")
        if os.path.exists(target) or self.conn.execute(
            "SELECT 1 FROM catalog_accounts WHERE lower(rel_path) = lower(?)", (item["original_rel"],)
        ).fetchone():
            raise TrashError("El sitio original esta ocupado: libera esa carpeta primero")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.rename(source, target)
        self.conn.execute(
            "UPDATE catalog_accounts SET rel_path = ?, disk_state = 'PRESENT', status_id = COALESCE(?, status_id),"
            " deleted_at = NULL, updated_at = ? WHERE id = ?",
            (item["original_rel"], item["previous_status_id"], _now().isoformat(timespec="seconds"), item["catalog_account_id"]),
        )
        self.conn.execute("UPDATE trash_items SET status = 'RESTORED' WHERE id = ?", (item_id,))
        self.conn.commit()

    def purge(self, item_ids: list[int] | None, confirm_word: str) -> tuple[int, int, int]:
        """Delete for good. Returns ``(items, files, bytes)``. Needs the typed confirmation word."""

        if confirm_word.strip() != CONFIRM_WORD:
            raise TrashError(f"Escribe {CONFIRM_WORD} para confirmar")
        if not self.fs.is_online():
            raise TrashError("La biblioteca (G:) no esta disponible")
        items = [i for i in self.list_items() if item_ids is None or i.id in item_ids]
        files = size = 0
        for item in items:
            folder = self.fs.abs(item.trash_rel)
            if os.path.isdir(folder):
                shutil.rmtree(folder)
            files += item.files
            size += item.bytes
            self.conn.execute("UPDATE trash_items SET status = 'PURGED' WHERE id = ?", (item.id,))
        self.conn.commit()
        return len(items), files, size

    def remove_from_catalog(self, account_ids: list[int]) -> tuple[int, list[str]]:
        """Delete the catalog rows of accounts whose folder was purged. An account that is still referenced
        (for example by a batch) is kept. Returns ``(removed, kept_usernames)``."""

        removed = 0
        kept: list[str] = []
        for account_id in account_ids:
            row = self.conn.execute(
                "SELECT username, rel_path FROM catalog_accounts WHERE id = ?", (account_id,)
            ).fetchone()
            if row is None:
                continue
            if row["rel_path"]:
                kept.append(str(row["username"]))  # it still has a library folder (trashed quarantine files)
                continue
            if self.conn.execute(
                "SELECT 1 FROM trash_items WHERE catalog_account_id = ? AND status = 'QUARANTINED' LIMIT 1", (account_id,)
            ).fetchone():
                kept.append(str(row["username"]))  # another copy is still in the trash
                continue
            self.conn.execute("SAVEPOINT remove_account")
            try:
                for table, column in (
                    ("trash_items", "catalog_account_id"), ("media_index", "account_id"), ("media_index_state", "account_id"),
                    ("account_lifecycle", "account_id"), ("account_usernames", "catalog_account_id"),
                    ("scan_findings", "account_id"), ("staged_accounts", "catalog_account_id"),
                ):
                    try:
                        self.conn.execute(f"DELETE FROM {table} WHERE {column} = ?", (account_id,))
                    except sqlite3.OperationalError:
                        pass  # table not present in this database
                self.conn.execute("DELETE FROM catalog_accounts WHERE id = ?", (account_id,))
                self.conn.execute("RELEASE remove_account")
                removed += 1
            except sqlite3.IntegrityError:
                self.conn.execute("ROLLBACK TO remove_account")
                self.conn.execute("RELEASE remove_account")
                kept.append(str(row["username"]))
        self.conn.commit()
        return removed, kept

    def expired(self) -> list[TrashItem]:
        now = _now().isoformat(timespec="seconds")
        rows = self.conn.execute(
            "SELECT id FROM trash_items WHERE status = 'QUARANTINED' AND expires_at IS NOT NULL AND expires_at <= ?", (now,)
        ).fetchall()
        ids = {int(r[0]) for r in rows}
        return [i for i in self.list_items() if i.id in ids]

    # ------------------------------------------------------------ queries
    def _item(self, item_id: int) -> sqlite3.Row:
        row = self.conn.execute("SELECT * FROM trash_items WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise TrashError("Elemento de la papelera no encontrado")
        return row

    def list_items(self) -> list[TrashItem]:
        rows = self.conn.execute(
            "SELECT t.*, a.username FROM trash_items t JOIN catalog_accounts a ON a.id = t.catalog_account_id"
            " WHERE t.status = 'QUARANTINED' ORDER BY t.id DESC"
        ).fetchall()
        return [
            TrashItem(int(r["id"]), int(r["catalog_account_id"]), str(r["username"]), str(r["original_rel"]),
                      str(r["trash_rel"]), int(r["files"] or 0), int(r["bytes"] or 0), str(r["deleted_at"]), str(r["status"]),
                      str(r["expires_at"] or ""))
            for r in rows
        ]

    def absolute(self, trash_rel: str) -> str:
        return to_abs(trash_rel, self.fs.root)
