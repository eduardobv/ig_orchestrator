"""What the user can do with a quarantine entry. No Tk; disk goes through :mod:`quarantine.disk`.

Continue the download, rename selectively, change the username, unify with another account,
and the steps around the rename of a batch.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from ig_orchestrator.logging_config import get_logger
from ig_orchestrator.quarantine.disk import QuarantineDisk, _prune_empty
from ig_orchestrator.quarantine.service import (
    DELETED,
    IN_QUARANTINE,
    PENDING_MOVE,
    RELEASED,
    QuarantineEntry,
    QuarantineError,
    QuarantineService,
    folder_has_files,
)
from ig_orchestrator.quarantine.verify import Verdict, Verification
from ig_orchestrator.renaming import NewAccountSpec, RenameJob
from ig_orchestrator.settings import Settings

logger = get_logger()

# Rename results after which the files of an account are placed.
RENAMED_OK = frozenset({"RENAMED", "NEW", "RENEW", "PENDING_MOVE", "RENAMED_PENDING_MOVE"})


# ------------------------------------------------------------------ continue
def continuation_targets(connection: sqlite3.Connection) -> list[tuple[int, str]]:
    """Saved batches never executed, newest first: the pending URLs can be added to one."""

    rows = connection.execute(
        "SELECT b.id, b.name FROM batches b JOIN batch_statuses s ON s.id = b.status_id"
        " WHERE s.code = 'DRAFT' AND NOT EXISTS (SELECT 1 FROM batch_runs r WHERE r.batch_id = b.id)"
        " ORDER BY b.id DESC"
    ).fetchall()
    return [(int(r[0]), str(r[1])) for r in rows]


def continue_download(
    connection: sqlite3.Connection,
    entry_id: int,
    *,
    verification: Verification,
    download_stories: bool,
    target_batch_id: int | None = None,
    new_batch_name: str = "",
    start_date: str = "",
    settings: Settings | None = None,
) -> tuple[int, str, int]:
    """Put the pending URLs in a saved batch. Only for an account just verified as existing.

    Returns ``(batch id, batch name, URLs added)``. The entry stays until that batch is renamed.
    """

    from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
    from ig_orchestrator.gui.batch_resume_service import load_batch_draft
    from ig_orchestrator.gui.draft.service import save_batch_draft

    service = QuarantineService(connection)
    entry = service.get(entry_id)
    if not entry.active:
        raise QuarantineError("La cuenta ya no esta en cuarentena")
    if verification.verdict is not Verdict.EXISTS:
        raise QuarantineError(f"No se puede continuar sin confirmar que la cuenta existe: {verification.detail}")
    running = service.continuation_batch(entry)
    if running is not None and running[0] != target_batch_id:
        raise QuarantineError(f"Ya hay una continuacion en el lote {running[1]} (id={running[0]})")
    urls = [u.url for u in service.pending_urls(entry_id)]
    if not urls and not download_stories:
        raise QuarantineError("No quedan URLs pendientes y no se han pedido las stories")

    account = AccountDraft(
        username=entry.username,
        download_stories=download_stories,
        urls=urls,
        is_new_account=False,
    )
    if entry.is_new_account and entry.owner_id and entry.start_init_date and entry.destination_path:
        account.is_new_account = True
        account.owner_id = entry.owner_id
        account.start_init_date = entry.start_init_date
        account.destination_path = entry.destination_path
    elif entry.is_catalog_update and entry.owner_id and entry.destination_path:
        account.is_catalog_update = True
        account.owner_id = entry.owner_id
        account.destination_path = entry.destination_path

    if target_batch_id is None:
        day = start_date.strip() or date.today().isoformat()
        draft = BatchDraft(batch_name=new_batch_name.strip(), default_start_now_date=day, accounts=[])
    else:
        if target_batch_id not in {i for i, _n in continuation_targets(connection)}:
            raise QuarantineError("Solo se puede anadir a un lote guardado que nunca se ha ejecutado")
        draft = load_batch_draft(connection, target_batch_id)
        day = draft.default_start_now_date
    account.start_now_date = day
    present = next((a for a in draft.accounts if a.username.casefold() == entry.username.casefold()), None)
    if present is None:
        draft.accounts.append(account)
    else:
        present.urls = list(dict.fromkeys([*present.urls, *urls]))
        present.download_stories = present.download_stories or download_stories
    created = save_batch_draft(draft, connection, settings=settings, batch_id=target_batch_id)
    batch_id, name = int(created.batch.id), str(created.batch.batch_name)
    service.record_check(entry_id, verification)
    service.set_continuation(entry_id, batch_id, name, len(urls))
    return batch_id, name, len(urls)


# ------------------------------------------------------------------ username / unify
def follow_account_rename(
    connection: sqlite3.Connection,
    account_id: int,
    new_username: str,
    *,
    working_folder: Path | None = None,
    root: str | None = None,
) -> None:
    """The catalog account of an entry changed name or was merged: folders and entry follow."""

    service = QuarantineService(connection)
    entry = service.active_for_account(account_id)
    if entry is None:
        return
    if working_folder is None:
        row = connection.execute("SELECT path FROM path_roots WHERE code = 'WORKING'").fetchone()
        working_folder = Path(str(row[0])) if row is not None and str(row[0]).strip() else None
    old = entry.username
    try:
        QuarantineDisk(connection, root=root).rename_folders(old, new_username, working_folder)
    except (OSError, QuarantineError) as exc:
        logger.warning("Quarantine folder not renamed: old={} new={} error={}", old, new_username, exc)
        service.log(entry.id, "WARNING", f"no se pudo renombrar la carpeta de cuarentena: {exc}")
    catalog = connection.execute(
        "SELECT rel_path, instagram_user_id FROM catalog_accounts WHERE id = ?", (account_id,)
    ).fetchone()
    is_new = service.is_new_catalog_account(account_id)
    service.update(
        entry.id,
        username=new_username,
        is_new_account=int(is_new),
        original_rel_path=catalog["rel_path"],
        instagram_user_id=catalog["instagram_user_id"] or entry.instagram_user_id,
    )
    marker = f"/stories/{old.lower()}/"
    for url in service.urls(entry.id):
        index = url.url.lower().find(marker)
        if index >= 0:
            changed = url.url[:index] + f"/stories/{new_username}/" + url.url[index + len(marker):]
            connection.execute(
                "UPDATE OR IGNORE quarantine_urls SET url = ? WHERE entry_id = ? AND url = ?",
                (changed, entry.id, url.url),
            )
    if old != new_username:
        service.log(entry.id, "RENAMED_ACCOUNT", f"@{old} -> @{new_username}")
    connection.commit()


def public_id_mismatch(entry: QuarantineEntry, verification: Verification) -> bool:
    stored = str(entry.instagram_user_id or "").strip()
    return bool(stored and verification.profile_id and stored != verification.profile_id)


# ------------------------------------------------------------------ selective rename
def selective_rename_job(
    connection: sqlite3.Connection, entry: QuarantineEntry, *, start_now_date: str = "", root: str | None = None
) -> RenameJob:
    """Rename job over ``07.QUARANTINE`` limited to this account, with the data kept by the entry."""

    disk = QuarantineDisk(connection, root=root)
    if not disk.is_online():
        raise QuarantineError("La biblioteca (G:) no esta disponible")
    if entry.disk_state != IN_QUARANTINE or not folder_has_files(disk.folder(entry)):
        raise QuarantineError("No hay ficheros en la carpeta de cuarentena de esta cuenta")
    specs = ()
    if entry.is_new_account:
        if not (entry.owner_id and entry.start_init_date and entry.destination_path):
            raise QuarantineError("Faltan datos de cuenta nueva (Owner Id, fecha del primer post o destino)")
        specs = (NewAccountSpec(entry.username, entry.owner_id, entry.start_init_date, entry.destination_path),)
    return RenameJob(
        disk.base_folder(),
        start_now_date.strip() or entry.start_now_date or date.today().isoformat(),
        specs,
        only_usernames=(entry.username,),
        force_new=entry.is_new_account,
    )


def after_selective_rename(
    connection: sqlite3.Connection,
    entry_id: int,
    status: str,
    working_folder: Path,
    *,
    root: str | None = None,
) -> str:
    """Pending URLs keep the account in quarantine; without them it leaves. Returns what happened."""

    service = QuarantineService(connection)
    disk = QuarantineDisk(connection, root=root)
    entry = service.get(entry_id)
    if status not in RENAMED_OK or (disk.is_online() and folder_has_files(disk.folder(entry))):
        service.log(entry.id, "SELECTIVE_RENAME", f"no completado ({status}): los ficheros siguen en cuarentena")
        connection.commit()
        return "NOT_MOVED"
    catalog = connection.execute(
        "SELECT rel_path FROM catalog_accounts WHERE id = ?", (entry.catalog_account_id,)
    ).fetchone()
    if catalog is not None and catalog["rel_path"]:
        service.update(entry.id, is_new_account=0, original_rel_path=catalog["rel_path"])
    pending = len(service.pending_urls(entry.id))
    if pending:
        disk.keep_placeholder(entry)
        service.log(
            entry.id, "SELECTIVE_RENAME",
            f"descargas renombradas; quedan {pending} URL(s) pendientes: sigue en cuarentena",
        )
        connection.commit()
        return "KEPT"
    if disk.is_online():
        _prune_empty(disk.folder(entry))
    service.complete_open_batch_account(entry)
    service.close(entry.id, RELEASED, "descargas renombradas y sin URLs pendientes")
    return "RELEASED"


# ------------------------------------------------------------------ batch rename
@dataclass(slots=True)
class BatchRenamePlan:
    """What the quarantine does around the rename of a batch."""

    batch_id: int
    to_quarantine: list[QuarantineEntry] = field(default_factory=list)  # moved without renaming
    returning: list[QuarantineEntry] = field(default_factory=list)      # back to be renamed
    continuations: list[QuarantineEntry] = field(default_factory=list)  # released after the rename
    skip_usernames: tuple[str, ...] = ()                                # never renamed

    @property
    def needs_confirmation(self) -> bool:
        return bool(self.to_quarantine or self.returning)


def batch_rename_plan(connection: sqlite3.Connection, batch_id: int) -> BatchRenamePlan:
    service = QuarantineService(connection)
    names = [
        str(r[0])
        for r in connection.execute(
            "SELECT a.username FROM batch_accounts ba JOIN catalog_accounts a ON a.id = ba.catalog_account_id"
            " JOIN batch_account_statuses s ON s.id = ba.status_id WHERE ba.batch_id = ? AND s.code = 'QUARANTINED'",
            (batch_id,),
        )
    ]
    continuations = service.batch_continuations(batch_id)
    return BatchRenamePlan(
        batch_id,
        to_quarantine=[e for e in service.batch_entries(batch_id) if e.disk_state != IN_QUARANTINE],
        returning=[e for e in continuations if e.disk_state == IN_QUARANTINE],
        continuations=continuations,
        skip_usernames=tuple(sorted({n.casefold() for n in names})),
    )


def move_before_rename(
    connection: sqlite3.Connection,
    plan: BatchRenamePlan,
    working_folder: Path,
    *,
    root: str | None = None,
) -> tuple[list[str], list[str]]:
    """Quarantined folders go in, continuation files come back. Returns ``(done, problems)``."""

    disk = QuarantineDisk(connection, root=root)
    done: list[str] = []
    problems: list[str] = []
    for entry, move, label in (
        *((e, disk.move_in, "a cuarentena") for e in plan.to_quarantine),
        *((e, disk.return_to_working, "de vuelta para renombrar") for e in plan.returning),
    ):
        try:
            move(entry, working_folder)
            connection.commit()
            done.append(f"@{entry.username}: {label}")
        except (OSError, QuarantineError) as exc:
            problems.append(f"@{entry.username}: {exc}")
    return done, problems


def release_after_batch_rename(
    connection: sqlite3.Connection,
    plan: BatchRenamePlan,
    statuses: dict[str, str],
    working_folder: Path,
) -> list[str]:
    """Release the continuation entries whose downloads were renamed (or had nothing to rename)."""

    service = QuarantineService(connection)
    released = []
    for planned in plan.continuations:
        entry = service.get(planned.id)
        if not entry.active:
            continue
        status = {k.casefold(): v for k, v in statuses.items()}.get(entry.username.casefold())
        if folder_has_files(os.path.join(str(working_folder), entry.username)):
            continue
        if status is not None and status not in RENAMED_OK and status != "NO_FILES":
            continue
        service.close(entry.id, RELEASED, f"renombrado el lote de continuacion (id={plan.batch_id})")
        released.append(entry.username)
    return released


def resolve_batch_after_quarantine(connection: sqlite3.Connection, batch_id: int) -> bool:
    """A batch whose accounts are all completed or quarantined waits for rename."""

    row = connection.execute(
        "SELECT s.code FROM batches b JOIN batch_statuses s ON s.id = b.status_id WHERE b.id = ?", (batch_id,)
    ).fetchone()
    if row is None or str(row[0]) not in ("PARTIAL", "FAILED", "PROCESSING"):
        return False
    open_account = connection.execute(
        "SELECT 1 FROM batch_accounts ba JOIN batch_account_statuses s ON s.id = ba.status_id"
        " WHERE ba.batch_id = ? AND s.code NOT IN ('COMPLETED', 'QUARANTINED') LIMIT 1",
        (batch_id,),
    ).fetchone()
    if open_account is not None:
        return False
    connection.execute(
        "UPDATE batches SET status_id = (SELECT id FROM batch_statuses WHERE code = 'AWAITING_RENAME'),"
        " updated_at = datetime('now') WHERE id = ?",
        (batch_id,),
    )
    connection.commit()
    return True


__all__ = [
    "DELETED", "PENDING_MOVE", "RENAMED_OK", "BatchRenamePlan", "after_selective_rename", "batch_rename_plan",
    "continuation_targets", "continue_download", "follow_account_rename", "move_before_rename",
    "public_id_mismatch", "release_after_batch_rename", "resolve_batch_after_quarantine", "selective_rename_job",
]
