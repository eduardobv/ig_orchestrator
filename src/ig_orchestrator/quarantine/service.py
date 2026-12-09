"""Quarantine records: entry, URL snapshot and history. SQLite only (no disk, no network).

An entry keeps everything needed to act by hand later: rename data of the batch, every URL with
its result, and a history of what happened. The URL snapshot survives batch resets and deletes.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, fields
from datetime import datetime, timezone
from pathlib import Path

from ig_orchestrator.input.url_classifier import classify_instagram_url
from ig_orchestrator.quarantine.schema import ERROR_CODE
from ig_orchestrator.quarantine.verify import Verdict, Verification

ACTIVE, RELEASED, DELETED, HANDED_OVER = "ACTIVE", "RELEASED", "DELETED", "HANDED_OVER"
PENDING_MOVE, IN_QUARANTINE, RETURNED, TRASHED = "PENDING_MOVE", "IN_QUARANTINE", "RETURNED", "TRASHED"
CASE_NOTHING, CASE_PARTIAL = "A", "B"
TRIGGER_PRECHECK, TRIGGER_STREAK, TRIGGER_MANUAL = "PRECHECK", "ERROR_STREAK", "MANUAL"
TRIGGER_ACCOUNT_CHECK, TRIGGER_KNOWN = "ACCOUNT_CHECK", "KNOWN"
QUARANTINED = "QUARANTINED"  # batch account status


class QuarantineError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class QuarantineEntry:
    id: int
    catalog_account_id: int
    username: str
    instagram_user_id: str | None
    is_new_account: bool
    case_code: str
    state: str
    entered_at: str
    instance: str | None
    trigger_kind: str
    trigger_detail: str | None
    check_http_status: int | None
    check_detail: str | None
    source_batch_id: int | None
    source_batch_name: str | None
    source_batch_account_id: int | None
    original_rel_path: str | None
    download_stories: bool
    is_catalog_update: bool
    owner_id: str | None
    start_init_date: str | None
    destination_path: str | None
    start_now_date: str | None
    priority: int
    disk_state: str
    continuation_batch_id: int | None
    last_check_at: str | None
    last_check_status: str | None
    last_check_detail: str | None
    available_again_at: str | None
    closed_at: str | None
    closed_reason: str | None
    updated_at: str

    @property
    def active(self) -> bool:
        return self.state == ACTIVE


@dataclass(frozen=True, slots=True)
class QuarantineUrl:
    url: str
    publication_type: str
    source: str
    status: str
    error_code: str | None = None
    error_text: str | None = None
    files: int = 0


@dataclass(frozen=True, slots=True)
class QuarantineEvent:
    at: str
    kind: str
    instance: str | None
    detail: str | None


def now_text() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def folder_has_files(folder: str | os.PathLike | None) -> bool:
    if not folder or not os.path.isdir(folder):
        return False
    return any(names for _current, _dirs, names in os.walk(folder))


_BOOL_FIELDS = ("is_new_account", "download_stories", "is_catalog_update")


def _entry(row: sqlite3.Row) -> QuarantineEntry:
    values = {item.name: row[item.name] for item in fields(QuarantineEntry)}
    for name in _BOOL_FIELDS:
        values[name] = bool(values[name])
    return QuarantineEntry(**values)


class QuarantineService:
    def __init__(self, connection: sqlite3.Connection, *, instance: str | None = None) -> None:
        self.conn = connection
        self._instance = instance

    # ------------------------------------------------------------- queries
    @property
    def instance(self) -> str:
        if self._instance is None:
            row = self.conn.execute("SELECT name FROM instances WHERE is_local = 1 LIMIT 1").fetchone()
            self._instance = str(row[0]) if row is not None else ""
        return self._instance

    def get(self, entry_id: int) -> QuarantineEntry:
        row = self.conn.execute("SELECT * FROM quarantine_entries WHERE id = ?", (entry_id,)).fetchone()
        if row is None:
            raise QuarantineError(f"Entrada de cuarentena no encontrada: {entry_id}")
        return _entry(row)

    def _select(self, where: str, params: tuple = ()) -> list[QuarantineEntry]:
        rows = self.conn.execute(
            f"SELECT * FROM quarantine_entries WHERE {where} ORDER BY username COLLATE NOCASE, id", params
        ).fetchall()
        return [_entry(row) for row in rows]

    def list_active(self) -> list[QuarantineEntry]:
        return self._select("state = 'ACTIVE'")

    def active_for_account(self, catalog_account_id: int) -> QuarantineEntry | None:
        found = self._select("state = 'ACTIVE' AND catalog_account_id = ?", (catalog_account_id,))
        return found[0] if found else None

    def active_for_username(self, username: str) -> QuarantineEntry | None:
        name = username.strip().lstrip("@")
        found = self._select(
            "state = 'ACTIVE' AND (username = ? COLLATE NOCASE OR catalog_account_id IN"
            " (SELECT id FROM catalog_accounts WHERE username = ? COLLATE NOCASE))",
            (name, name),
        )
        return found[0] if found else None

    def urls(self, entry_id: int) -> list[QuarantineUrl]:
        rows = self.conn.execute(
            "SELECT url, publication_type, source, status, error_code, error_text, files FROM quarantine_urls"
            " WHERE entry_id = ? ORDER BY id",
            (entry_id,),
        ).fetchall()
        return [QuarantineUrl(*tuple(row)) for row in rows]

    def pending_urls(self, entry_id: int) -> list[QuarantineUrl]:
        """URLs the user added that never completed (the generated story URL is a flag, not a URL)."""

        return [u for u in self.urls(entry_id) if u.source == "INPUT_URL" and u.status != "COMPLETED"]

    def events(self, entry_id: int) -> list[QuarantineEvent]:
        rows = self.conn.execute(
            "SELECT at, kind, instance, detail FROM quarantine_events WHERE entry_id = ? ORDER BY id", (entry_id,)
        ).fetchall()
        return [QuarantineEvent(*tuple(row)) for row in rows]

    def batch_entries(self, batch_id: int) -> list[QuarantineEntry]:
        """Active entries whose account is quarantined inside *batch_id*."""

        return self._select(
            "state = 'ACTIVE' AND catalog_account_id IN (SELECT ba.catalog_account_id FROM batch_accounts ba"
            " JOIN batch_account_statuses s ON s.id = ba.status_id WHERE ba.batch_id = ? AND s.code = 'QUARANTINED')",
            (batch_id,),
        )

    def batch_continuations(self, batch_id: int) -> list[QuarantineEntry]:
        """Active entries being continued in *batch_id* whose account did not fall back into quarantine."""

        return self._select(
            "state = 'ACTIVE' AND continuation_batch_id = ? AND catalog_account_id IN (SELECT ba.catalog_account_id"
            " FROM batch_accounts ba JOIN batch_account_statuses s ON s.id = ba.status_id"
            " WHERE ba.batch_id = ? AND s.code <> 'QUARANTINED')",
            (batch_id, batch_id),
        )

    def continuation_batch(self, entry: QuarantineEntry) -> tuple[int, str] | None:
        """``(batch id, name)`` of the continuation, if that batch still holds the account."""

        if entry.continuation_batch_id is None:
            return None
        row = self.conn.execute(
            "SELECT b.id, b.name FROM batches b JOIN batch_accounts ba ON ba.batch_id = b.id"
            " WHERE b.id = ? AND ba.catalog_account_id = ?",
            (entry.continuation_batch_id, entry.catalog_account_id),
        ).fetchone()
        return (int(row[0]), str(row[1])) if row is not None else None

    def is_new_catalog_account(self, catalog_account_id: int) -> bool:
        """True when the account was never placed in the library (nothing is linked to it)."""

        row = self.conn.execute(
            "SELECT rel_path, previous_rel_path FROM catalog_accounts WHERE id = ?", (catalog_account_id,)
        ).fetchone()
        if row is None or row["rel_path"] or row["previous_rel_path"]:
            return row is None
        staged = self.conn.execute(
            "SELECT 1 FROM staged_accounts WHERE catalog_account_id = ? LIMIT 1", (catalog_account_id,)
        ).fetchone()
        return staged is None

    # ------------------------------------------------------------- history
    def log(self, entry_id: int, kind: str, detail: str = "", *, at: str | None = None, instance: str | None = None) -> None:
        self.conn.execute(
            "INSERT INTO quarantine_events (entry_id, at, kind, instance, detail) VALUES (?, ?, ?, ?, ?)",
            (entry_id, at or now_text(), kind, self.instance if instance is None else instance, detail),
        )

    def update(self, entry_id: int, **values: object) -> None:
        if not values:
            return
        values["updated_at"] = now_text()
        assignments = ", ".join(f"{name} = ?" for name in values)
        self.conn.execute(f"UPDATE quarantine_entries SET {assignments} WHERE id = ?", (*values.values(), entry_id))

    # ------------------------------------------------------------- entering
    def quarantine_batch_account(
        self,
        batch_account_id: int,
        *,
        trigger: str,
        detail: str = "",
        verification: Verification | None = None,
        working_folder: Path | None = None,
    ) -> QuarantineEntry:
        """Put a batch account in quarantine: close its unfinished URLs and keep everything."""

        row = self.conn.execute(
            "SELECT ba.*, b.name AS batch_name, b.start_date, a.username, a.instagram_user_id, a.rel_path"
            " FROM batch_accounts ba JOIN batches b ON b.id = ba.batch_id"
            " JOIN catalog_accounts a ON a.id = ba.catalog_account_id WHERE ba.id = ?",
            (batch_account_id,),
        ).fetchone()
        if row is None:
            raise QuarantineError(f"Cuenta de lote no encontrada: {batch_account_id}")
        now = now_text()
        closed = self._close_unfinished_urls(batch_account_id, now)
        self.conn.execute(
            "UPDATE batch_accounts SET status_id = (SELECT id FROM batch_account_statuses WHERE code = 'QUARANTINED'),"
            " updated_at = ? WHERE id = ?",
            (now, batch_account_id),
        )
        catalog_id = int(row["catalog_account_id"])
        working_files = working_folder is not None and folder_has_files(
            Path(working_folder) / str(row["username"])
        )
        batch_values = self._batch_snapshot(row)

        entry = self.active_for_account(catalog_id)
        if entry is None:
            entry_id = self._create(
                catalog_id, str(row["username"]), row["instagram_user_id"], row["rel_path"],
                trigger, detail, verification, now,
            )
            kind = "ENTERED"
        else:
            entry_id = entry.id
            kind = "ENTERED_AGAIN"
            batch_values["continuation_batch_id"] = None
            if working_files:
                batch_values["disk_state"] = PENDING_MOVE
        self.update(entry_id, **batch_values)
        self._sync_urls(entry_id, batch_account_id, now)
        self._refresh_case(entry_id, working_files)
        self._record_verification(entry_id, verification, now)
        parts = [f"origen: {trigger}", f"lote {row['batch_name']}", f"{closed} URL(s) sin terminar cerradas"]
        if detail:
            parts.append(detail)
        if verification is not None:
            parts.append(f"comprobacion: {verification.verdict} - {verification.detail}")
        self.log(entry_id, kind, " | ".join(parts), at=now)
        self.conn.commit()
        return self.get(entry_id)

    def quarantine_catalog_account(
        self,
        catalog_account_id: int,
        *,
        trigger: str,
        detail: str = "",
        verification: Verification | None = None,
    ) -> QuarantineEntry:
        """Quarantine a catalog account that is not tied to a batch (account status analysis)."""

        existing = self.active_for_account(catalog_account_id)
        if existing is not None:
            self._record_verification(existing.id, verification, now_text())
            self.conn.commit()
            return self.get(existing.id)
        row = self.conn.execute(
            "SELECT username, instagram_user_id, rel_path FROM catalog_accounts WHERE id = ?", (catalog_account_id,)
        ).fetchone()
        if row is None:
            raise QuarantineError(f"Cuenta no encontrada: {catalog_account_id}")
        now = now_text()
        entry_id = self._create(
            catalog_account_id, str(row["username"]), row["instagram_user_id"], row["rel_path"],
            trigger, detail, verification, now,
        )
        # Keep what its latest batch knows (rename data and URLs) without changing that batch.
        last = self.conn.execute(
            "SELECT ba.*, b.name AS batch_name, b.start_date FROM batch_accounts ba JOIN batches b"
            " ON b.id = ba.batch_id WHERE ba.catalog_account_id = ? ORDER BY ba.id DESC LIMIT 1",
            (catalog_account_id,),
        ).fetchone()
        if last is not None:
            self.update(entry_id, **self._batch_snapshot(last))
            self._sync_urls(entry_id, int(last["id"]), now)
            self._refresh_case(entry_id, False)
        self._record_verification(entry_id, verification, now)
        self.log(entry_id, "ENTERED", f"origen: {trigger}" + (f" | {detail}" if detail else ""), at=now)
        self.conn.commit()
        return self.get(entry_id)

    @staticmethod
    def _batch_snapshot(row) -> dict[str, object]:
        """Entry columns taken from a batch account; stored values are never replaced with empty ones."""

        values: dict[str, object] = {
            "source_batch_id": int(row["batch_id"]),
            "source_batch_name": str(row["batch_name"]),
            "source_batch_account_id": int(row["id"]),
            "start_now_date": row["start_date"],
        }
        for column, value in (
            ("owner_id", row["rename_owner_id"]),
            ("start_init_date", row["rename_start_init_date"]),
            ("destination_path", row["rename_destination_path"]),
        ):
            if value:
                values[column] = value
        if row["download_stories"]:
            values["download_stories"] = 1
        if row["is_catalog_update"]:
            values["is_catalog_update"] = 1
        if row["priority"]:
            values["priority"] = int(row["priority"])
        return values

    def _create(self, catalog_id, username, instagram_user_id, rel_path, trigger, detail, verification, now) -> int:
        cursor = self.conn.execute(
            "INSERT INTO quarantine_entries (catalog_account_id, username, instagram_user_id, is_new_account,"
            " entered_at, instance, trigger_kind, trigger_detail, check_http_status, check_detail,"
            " original_rel_path, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                catalog_id, username, instagram_user_id, int(self.is_new_catalog_account(catalog_id)), now,
                self.instance, trigger, detail or None,
                verification.http_status if verification else None,
                verification.detail if verification else None, rel_path, now,
            ),
        )
        return int(cursor.lastrowid)

    def _close_unfinished_urls(self, batch_account_id: int, now: str) -> int:
        open_ids = [
            int(r[0])
            for r in self.conn.execute(
                "SELECT bu.id FROM batch_urls bu JOIN batch_url_statuses s ON s.id = bu.status_id"
                " WHERE bu.batch_account_id = ? AND s.code NOT IN ('COMPLETED', 'FAILED_FINAL')",
                (batch_account_id,),
            )
        ]
        for url_id in open_ids:
            self.conn.execute(
                "UPDATE batch_urls SET status_id = (SELECT id FROM batch_url_statuses WHERE code = 'FAILED_FINAL'),"
                " last_error_id = (SELECT id FROM bot_errors WHERE code = ?),"
                " last_error_text = 'Account in quarantine'"
                "   || COALESCE(' (last error: ' || last_error_text || ')', ''),"
                " non_retryable = 1, next_retry_at = NULL, finished_at = COALESCE(finished_at, ?), updated_at = ?"
                " WHERE id = ?",
                (ERROR_CODE, now, now, url_id),
            )
        return len(open_ids)

    def _sync_urls(self, entry_id: int, batch_account_id: int, now: str) -> None:
        rows = self.conn.execute(
            "SELECT bu.url, pt.code, us.code, s.code, be.code, bu.last_error_text,"
            " (SELECT COUNT(*) FROM downloaded_files d WHERE d.batch_url_id = bu.id)"
            " FROM batch_urls bu JOIN publication_types pt ON pt.id = bu.publication_type_id"
            " JOIN url_sources us ON us.id = bu.source_id JOIN batch_url_statuses s ON s.id = bu.status_id"
            " LEFT JOIN bot_errors be ON be.id = bu.last_error_id WHERE bu.batch_account_id = ? ORDER BY bu.id",
            (batch_account_id,),
        ).fetchall()
        self.merge_urls(entry_id, (QuarantineUrl(*tuple(row)) for row in rows), now=now)

    def merge_urls(self, entry_id: int, urls: Iterable[QuarantineUrl], *, now: str | None = None) -> None:
        """Upsert by URL; a completed URL never goes back to another status."""

        now = now or now_text()
        for item in urls:
            self.conn.execute(
                "INSERT INTO quarantine_urls (entry_id, url, publication_type, source, status, error_code,"
                " error_text, files, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(entry_id, url) DO UPDATE SET"
                "  status = CASE WHEN quarantine_urls.status = 'COMPLETED' THEN 'COMPLETED' ELSE excluded.status END,"
                "  error_code = CASE WHEN quarantine_urls.status = 'COMPLETED' THEN NULL ELSE excluded.error_code END,"
                "  error_text = CASE WHEN quarantine_urls.status = 'COMPLETED' THEN NULL ELSE excluded.error_text END,"
                "  files = MAX(quarantine_urls.files, excluded.files), updated_at = excluded.updated_at",
                (entry_id, item.url, item.publication_type, item.source, item.status, item.error_code,
                 item.error_text, item.files, now),
            )

    def add_pending_urls(self, entry_id: int, urls: Iterable[str]) -> int:
        """URLs typed by the user for a quarantined account: kept as pending."""

        known = {u.url for u in self.urls(entry_id)}
        added = [url.strip() for url in urls if url.strip() and url.strip() not in known]
        added = list(dict.fromkeys(added))
        self.merge_urls(
            entry_id,
            (QuarantineUrl(u, classify_instagram_url(u).value, "INPUT_URL", "PENDING") for u in added),
        )
        if added:
            self.log(entry_id, "URLS_ADDED", f"{len(added)} URL(s) anadidas a mano")
        self.conn.commit()
        return len(added)

    def _refresh_case(self, entry_id: int, working_files: bool = False) -> None:
        entry = self.get(entry_id)
        downloaded = working_files or any(u.status == "COMPLETED" for u in self.urls(entry_id))
        if downloaded and entry.case_code != CASE_PARTIAL:
            self.update(entry_id, case_code=CASE_PARTIAL)

    def refresh_case(self, entry_id: int, working_files: bool = False) -> None:
        self._refresh_case(entry_id, working_files)
        self.conn.commit()

    # ------------------------------------------------------------- checks
    def _record_verification(self, entry_id: int, verification: Verification | None, now: str) -> None:
        if verification is None:
            return
        values: dict[str, object] = {
            "last_check_at": now,
            "last_check_status": verification.verdict.value,
            "last_check_detail": verification.detail,
        }
        if verification.verdict is Verdict.MISSING:
            values["available_again_at"] = None
        elif verification.verdict is Verdict.EXISTS and self.get(entry_id).available_again_at is None:
            values["available_again_at"] = now
        self.update(entry_id, **values)

    def record_check(self, entry_id: int, verification: Verification) -> QuarantineEntry:
        """A later verification. It never takes the account out: the user decides."""

        now = now_text()
        self._record_verification(entry_id, verification, now)
        self.log(entry_id, "CHECK", f"{verification.verdict} - {verification.detail}", at=now)
        self.conn.commit()
        return self.get(entry_id)

    # ------------------------------------------------------------- leaving
    def set_continuation(self, entry_id: int, batch_id: int, batch_name: str, urls: int) -> None:
        self.update(entry_id, continuation_batch_id=batch_id)
        self.log(entry_id, "CONTINUE", f"{urls} URL(s) pendientes en el lote {batch_name} (id={batch_id})")
        self.conn.commit()

    def close(self, entry_id: int, state: str, reason: str) -> None:
        now = now_text()
        self.update(entry_id, state=state, closed_at=now, closed_reason=reason, continuation_batch_id=None)
        self.log(entry_id, state, reason, at=now)
        self.conn.commit()

    def complete_open_batch_account(self, entry: QuarantineEntry) -> int | None:
        """Leaving the quarantine: the account of a still open batch becomes completed again."""

        rows = self.conn.execute(
            "SELECT ba.id, ba.batch_id FROM batch_accounts ba JOIN batches b ON b.id = ba.batch_id"
            " JOIN batch_statuses bs ON bs.id = b.status_id"
            " JOIN batch_account_statuses s ON s.id = ba.status_id"
            " WHERE ba.catalog_account_id = ? AND s.code = 'QUARANTINED' AND bs.code <> 'COMPLETED'",
            (entry.catalog_account_id,),
        ).fetchall()
        for row in rows:
            self.conn.execute(
                "UPDATE batch_accounts SET status_id = (SELECT id FROM batch_account_statuses"
                " WHERE code = 'COMPLETED'), updated_at = ? WHERE id = ?",
                (now_text(), row["id"]),
            )
        self.conn.commit()
        return int(rows[-1]["batch_id"]) if rows else None


__all__ = [
    "ACTIVE", "CASE_NOTHING", "CASE_PARTIAL", "DELETED", "HANDED_OVER", "IN_QUARANTINE", "PENDING_MOVE",
    "QUARANTINED", "RELEASED", "RETURNED", "TRASHED", "TRIGGER_ACCOUNT_CHECK", "TRIGGER_KNOWN",
    "TRIGGER_MANUAL", "TRIGGER_PRECHECK", "TRIGGER_STREAK", "QuarantineEntry", "QuarantineError",
    "QuarantineEvent", "QuarantineService", "QuarantineUrl", "folder_has_files", "now_text",
]
