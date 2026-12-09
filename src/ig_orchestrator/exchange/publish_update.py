"""WORKER side: add an account's new downloads to an already published package (feat-gui-38).

The package grows in place: new files go under ``data/<username>/`` and ``manifest.json`` is
rewritten **last** (atomic) with ``revision`` + 1, the new ``files[]`` entries tagged ``rev`` and the
account entry tagged ``updated_revision``. MAIN imports only what is newer than the revision it has.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from ig_orchestrator.exchange.inbox_scan import iter_files, long_path
from ig_orchestrator.exchange.manifest import (
    MANIFEST_NAME,
    AccountStats,
    build_manifest,
    manifest_revision,
    parse_version,
    write_manifest,
)
from ig_orchestrator.exchange.publish import ProgressCallback, _account_folders
from ig_orchestrator.exchange.pull import _copy_verified, _prune_empty_dirs


@dataclass(slots=True)
class PublishedPackage:
    package_id: str
    path: Path
    revision: int
    batch_id: int


@dataclass(slots=True)
class UpdateResult:
    ok: bool = False
    package_id: str = ""
    package_name: str = ""
    username: str = ""
    revision: int = 0
    files: int = 0
    bytes: int = 0
    nothing_new: bool = False
    cancelled: bool = False
    error: str = ""
    warnings: list[str] = field(default_factory=list)

    def message(self) -> str:
        if self.ok:
            return f"La cuenta @{self.username} ha sido agregada al package {self.package_name} (rev {self.revision}, {self.files} fichero(s))."
        if self.nothing_new:
            return f"@{self.username} no tiene ficheros nuevos que agregar al package {self.package_name}."
        return f"No se pudo actualizar el package: {self.error}"


def find_published_package(conn: sqlite3.Connection, batch_id: int) -> PublishedPackage | None:
    """Newest ``PUBLISHED`` package of this instance that holds *batch_id* and still exists on disk."""

    rows = conn.execute(
        "SELECT package_id, batch_ids, path, revision FROM exchange_publications"
        " WHERE status = 'PUBLISHED' AND path IS NOT NULL ORDER BY id DESC"
    ).fetchall()
    for row in rows:
        try:
            ids = [int(i) for i in json.loads(row["batch_ids"] or "[]")]
        except (TypeError, ValueError):
            continue
        if batch_id in ids and (Path(row["path"]) / MANIFEST_NAME).is_file():
            return PublishedPackage(str(row["package_id"]), Path(row["path"]), int(row["revision"] or 1), batch_id)
    return None


def update_published_package(
    conn: sqlite3.Connection,
    package: PublishedPackage,
    username: str,
    working_folder: Path,
    *,
    mode: str = "MOVE",
    progress: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> UpdateResult:
    """Copy *username*'s files that are not in the package yet and bump its revision."""

    result = UpdateResult(package_id=package.package_id, package_name=package.path.name, username=username)
    cancel = cancel_event or threading.Event()
    manifest_path = package.path / MANIFEST_NAME
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        result.error = f"No se puede leer el manifest del package: {exc}"
        return result

    batch = conn.execute("SELECT name FROM batches WHERE id = ?", (package.batch_id,)).fetchone()
    entry = next((b for b in manifest.get("batches", []) if batch and b.get("batch_name") == batch["name"]), None)
    if entry is None:
        result.error = "El lote ya no esta en el package"
        return result

    folder = _account_folders(working_folder).get(username.casefold())
    if folder is None:
        result.error = f"No hay carpeta de descarga de @{username}"
        return result

    known = {str(f.get("path")) for f in manifest.get("files", [])}
    new_files = [
        (rel, size)
        for rel, size, _mtime in iter_files(folder)
        if f"data/{username}/{rel.as_posix()}" not in known
    ]
    if not new_files:
        result.nothing_new = True
        return result

    old = next((a for a in entry.get("accounts", []) if str(a.get("username", "")).casefold() == username.casefold()), None)
    folder_rel = (old or {}).get("folder") or f"data/{username}"
    revision = manifest_revision(manifest) + 1
    added: list[dict] = []
    copied: list[tuple[Path, Path]] = []
    total = len(new_files)
    for done, (rel, size) in enumerate(new_files, start=1):
        if cancel.is_set():
            result.cancelled = True
            result.error = "Cancelado"
            break
        destination = package.path / "data" / username / rel
        try:
            _copy_verified(folder / rel, destination, size)
        except OSError as exc:
            result.error = f"Fallo al copiar {rel.name}: {exc}"
            break
        copied.append((folder / rel, destination))
        added.append({"path": f"data/{username}/{rel.as_posix()}", "size": size, "rev": revision})
        result.bytes += size
        if progress is not None:
            progress(done, total)
    if result.error:
        for _source, destination in copied:  # the manifest was not touched: leave no orphans behind
            try:
                os.remove(long_path(destination))
            except OSError:
                pass
        _prune_empty_dirs(package.path / "data" / username)
        result.bytes = 0
        return result

    previous = (old or {}).get("files") or {}
    stats = {
        username.casefold(): AccountStats(
            folder=folder_rel,
            count=int(previous.get("count", 0)) + len(added),
            bytes=int(previous.get("bytes", 0)) + result.bytes,
        )
    }
    fresh = build_manifest(conn, [package.batch_id], package_id=package.package_id, instance="", stats=stats, files=[])
    account = next(
        (a for b in fresh["batches"] for a in b["accounts"] if str(a["username"]).casefold() == username.casefold()),
        None,
    )
    if account is None:
        result.error = "La cuenta no esta en el lote"
        return result
    account["updated_revision"] = revision
    if old is not None:
        entry["accounts"][entry["accounts"].index(old)] = account
    else:
        entry.setdefault("accounts", []).append(account)
    manifest["files"] = list(manifest.get("files", [])) + added
    if parse_version(fresh["min_reader_version"]) > parse_version(str(manifest.get("min_reader_version", "0"))):
        manifest["min_reader_version"] = fresh["min_reader_version"]
    manifest["revision"] = revision
    manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
    try:
        write_manifest(package.path, manifest)  # last write: MAIN never sees a manifest without its files
    except OSError as exc:
        result.error = f"No se pudo escribir el manifest: {exc}"
        return result

    if mode.upper() == "MOVE":
        for source, _destination in copied:
            try:
                os.remove(long_path(source))
            except OSError:
                pass
        _prune_empty_dirs(folder)
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "UPDATE exchange_publications SET revision = ?, files = COALESCE(files, 0) + ?,"
        " bytes = COALESCE(bytes, 0) + ?, updated_at = ? WHERE package_id = ?",
        (revision, len(added), result.bytes, now, package.package_id),
    )
    conn.commit()
    result.ok = True
    result.revision = revision
    result.files = len(added)
    return result
