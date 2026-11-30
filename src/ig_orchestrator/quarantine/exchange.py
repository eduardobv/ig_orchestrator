"""Quarantine through batch packages: the WORKER hands the entry over, MAIN imports it."""

from __future__ import annotations

import sqlite3
from dataclasses import asdict

from ig_orchestrator.db.instances_repository import InstanceRepository
from ig_orchestrator.quarantine.service import (
    ACTIVE,
    HANDED_OVER,
    PENDING_MOVE,
    QuarantineEntry,
    QuarantineService,
    QuarantineUrl,
    now_text,
)

MIN_READER_VERSION = "4.46.0"

_EXPORTED = (
    "username", "instagram_user_id", "is_new_account", "case_code", "entered_at", "instance", "trigger_kind",
    "trigger_detail", "check_http_status", "check_detail", "download_stories", "is_catalog_update", "owner_id",
    "start_init_date", "destination_path", "start_now_date", "priority", "last_check_at", "last_check_status",
    "last_check_detail", "available_again_at",
)


def export_section(conn: sqlite3.Connection, batch_id: int, batch_account_id: int) -> dict | None:
    """Quarantine data of a batch account that is ``QUARANTINED`` (``None`` otherwise)."""

    row = conn.execute(
        "SELECT ba.catalog_account_id FROM batch_accounts ba JOIN batch_account_statuses s ON s.id = ba.status_id"
        " WHERE ba.id = ? AND ba.batch_id = ? AND s.code = 'QUARANTINED'",
        (batch_account_id, batch_id),
    ).fetchone()
    if row is None:
        return None
    # a handed-over entry still describes the package (re-publication of the same batch)
    found = conn.execute(
        "SELECT id FROM quarantine_entries WHERE catalog_account_id = ? AND state IN ('ACTIVE', 'HANDED_OVER')"
        " ORDER BY state = 'ACTIVE' DESC, id DESC LIMIT 1",
        (row[0],),
    ).fetchone()
    if found is None:
        return None
    service = QuarantineService(conn)
    entry = service.get(int(found[0]))
    values = asdict(entry)
    section = {name: values[name] for name in _EXPORTED}
    section["urls"] = [asdict(url) for url in service.urls(entry.id)]
    section["events"] = [asdict(event) for event in service.events(entry.id)]
    return section


def import_section(
    conn: sqlite3.Connection,
    section: dict,
    *,
    catalog_account_id: int,
    batch_id: int,
    batch_account_id: int,
) -> QuarantineEntry:
    """Create or update the local entry from a package. Does not commit (part of the import)."""

    service = QuarantineService(conn)
    now = now_text()
    row = conn.execute(
        "SELECT a.username, a.instagram_user_id, a.rel_path, b.name FROM catalog_accounts a, batches b"
        " WHERE a.id = ? AND b.id = ?",
        (catalog_account_id, batch_id),
    ).fetchone()
    entry = service.active_for_account(catalog_account_id)
    if entry is None:
        cursor = conn.execute(
            "INSERT INTO quarantine_entries (catalog_account_id, username, instagram_user_id, is_new_account,"
            " entered_at, instance, trigger_kind, original_rel_path, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                catalog_account_id, row["username"], row["instagram_user_id"] or section.get("instagram_user_id"),
                int(service.is_new_catalog_account(catalog_account_id)),  # what matters is this library
                section.get("entered_at") or now, section.get("instance"),
                section.get("trigger_kind") or "MANUAL", row["rel_path"], now,
            ),
        )
        entry = service.get(int(cursor.lastrowid))

    values: dict[str, object] = {
        "source_batch_id": batch_id,
        "source_batch_name": row["name"],
        "source_batch_account_id": batch_account_id,
        "continuation_batch_id": None,
        "disk_state": PENDING_MOVE,  # pulled downloads (or the empty folder) still have to be placed here
        "state": ACTIVE,
    }
    for name in (
        "trigger_detail", "check_http_status", "check_detail", "owner_id", "start_init_date", "destination_path",
        "start_now_date", "priority",
    ):
        if section.get(name):
            values[name] = section[name]
    for name in ("download_stories", "is_catalog_update"):
        if section.get(name):
            values[name] = 1
    if section.get("case_code") == "B":
        values["case_code"] = "B"
    if str(section.get("last_check_at") or "") >= str(entry.last_check_at or ""):
        for name in ("last_check_at", "last_check_status", "last_check_detail", "available_again_at"):
            values[name] = section.get(name)
    service.update(entry.id, **values)

    service.merge_urls(
        entry.id,
        (
            QuarantineUrl(
                str(u["url"]), str(u.get("publication_type") or "UNKNOWN"), str(u.get("source") or "INPUT_URL"),
                str(u.get("status") or "PENDING"), u.get("error_code"), u.get("error_text"), int(u.get("files") or 0),
            )
            for u in section.get("urls") or []
        ),
    )
    known = {(e.at, e.kind, e.detail) for e in service.events(entry.id)}
    for event in section.get("events") or []:
        if (event.get("at"), event.get("kind"), event.get("detail")) not in known:
            service.log(
                entry.id, str(event.get("kind")), str(event.get("detail") or ""),
                at=event.get("at"), instance=str(event.get("instance") or ""),
            )
    service.log(entry.id, "IMPORTED", f"importada en el lote {row['name']} (id={batch_id})")
    return service.get(entry.id)


def describe_import(entry: QuarantineEntry) -> str:
    where = f" en {entry.instance}" if entry.instance else ""
    return (
        f"@{entry.username} en cuarentena desde {entry.entered_at[:16].replace('T', ' ')}{where}:"
        f" {entry.check_detail or entry.trigger_detail or entry.trigger_kind}"
    )


def follow_continuation(conn: sqlite3.Connection, catalog_account_id: int, batch_id: int, batch_name: str) -> str | None:
    """An account that is quarantined here came back downloaded in a package. Returns a warning."""

    service = QuarantineService(conn)
    entry = service.active_for_account(catalog_account_id)
    if entry is None or entry.continuation_batch_id == batch_id:
        return None
    if entry.continuation_batch_id is not None:
        previous = conn.execute(
            "SELECT name FROM batches WHERE id = ?", (entry.continuation_batch_id,)
        ).fetchone()
        # the continuation came back under a new batch (name already used here)
        if previous is not None and batch_name == str(previous[0]):
            service.update(entry.id, continuation_batch_id=batch_id)
            service.log(entry.id, "CONTINUE", f"la continuacion llego importada en el lote id={batch_id}")
            return None
    return f"@{entry.username} sigue en cuarentena aqui, pero llego descargada: revisa «Verificar existencia»"


def hand_over_published(conn: sqlite3.Connection, batch_ids: list[int], package_name: str) -> list[str]:
    """On a WORKER, a published quarantine travels to MAIN: close it here so it blocks nothing."""

    try:
        local = InstanceRepository(conn).get_local()
    except Exception:  # noqa: BLE001 - instances not configured
        return []
    if local is None or local.role != "WORKER":
        return []
    service = QuarantineService(conn)
    handed = []
    for batch_id in batch_ids:
        for entry in service.batch_entries(batch_id):
            service.close(entry.id, HANDED_OVER, f"publicada para MAIN en {package_name}")
            handed.append(entry.username)
    return handed


__all__ = [
    "MIN_READER_VERSION", "describe_import", "export_section", "follow_continuation", "hand_over_published",
    "import_section",
]
