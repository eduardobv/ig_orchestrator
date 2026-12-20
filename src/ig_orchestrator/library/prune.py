"""Empty account folders and their catalog card (feat-uc2-38). Planned here, run by ``FsOperationService``.

Only an account folder and its known sub-folders, never a container. The card of an account that
appears in a batch (or has quarantine, trash or staging records) is kept, without folder.
"""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from ig_orchestrator.library.fsops_plan import OpType, Plan, Step
from ig_orchestrator.library.paths import rel_key

# The ones 4K Stogram makes. Removed when empty; any other folder keeps the account folder.
SUBFOLDERS = ("reels", "story", "highlights", "tagged", ".thumb.stogram")
_RESIDUAL = frozenset({"thumbs.db", "desktop.ini", ".ds_store"})
_PENDING_BATCHES = ("DRAFT", "IMPORTED", "PROCESSING", "AWAITING_RENAME")
# Records that must outlive the folder: with any of them the card stays.
_HOLDERS = (("batch_accounts", "catalog_account_id"), ("staged_accounts", "catalog_account_id"),
            ("trash_items", "catalog_account_id"), ("quarantine_entries", "catalog_account_id"))
# Rows that go away with the card and come back with it (the media index is rebuilt from disk).
_CHILDREN = (("account_usernames", "catalog_account_id"), ("account_lifecycle", "account_id"))

DELETE_CARD, KEEP_CARD = "delete", "keep"


@dataclass(frozen=True, slots=True)
class Prune:
    plan: Plan
    username: str
    folders: tuple[str, ...] = ()  # relative paths, deepest first
    card: str = ""  # DELETE_CARD, KEEP_CARD or "" (the account folder stays)


def is_residual(name: str) -> bool:
    return name.lower() in _RESIDUAL or name.startswith("._")


def _rows(connection: sqlite3.Connection, sql: str, params=()) -> list:
    try:
        return connection.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []  # table not present in this database


def _pending_work(connection: sqlite3.Connection, account_id: int) -> bool:
    marks = ",".join("?" * len(_PENDING_BATCHES))
    return bool(
        _rows(connection,
              "SELECT 1 FROM batch_accounts ba JOIN batches b ON b.id = ba.batch_id"
              " JOIN batch_statuses s ON s.id = b.status_id"
              f" WHERE ba.catalog_account_id = ? AND s.code IN ({marks}) LIMIT 1", (account_id, *_PENDING_BATCHES))
        or _rows(connection, "SELECT 1 FROM staged_accounts WHERE catalog_account_id = ? AND status <> 'DUMPED'"
                             " LIMIT 1", (account_id,))
        or _rows(connection, "SELECT 1 FROM quarantine_entries WHERE catalog_account_id = ? AND state = 'ACTIVE'"
                             " LIMIT 1", (account_id,)))


def _empty(path: str, gone: set[str]) -> bool:
    """Nothing but system leftovers and files about to be deleted."""

    with os.scandir(path) as entries:
        return all(not e.is_dir() and (is_residual(e.name) or os.path.normcase(e.path) in gone) for e in entries)


def plan_prune(fs, account_id: int, gone: set[str] = frozenset()) -> Prune:
    """What emptied folders of one account would be removed. ``gone``: ``normcase`` paths of files
    that are going to be deleted (for the preview)."""

    row = fs.conn.execute("SELECT * FROM catalog_accounts WHERE id = ?", (account_id,)).fetchone()
    username = str(row["username"]) if row is not None else ""
    plan = Plan(f"Eliminar carpetas vacias de @{username}")
    nothing = Prune(plan, username)
    if row is None or not row["rel_path"] or not fs.is_online():
        return nothing
    rel = str(row["rel_path"]).strip("\\")
    path = fs.abs(rel)
    if not os.path.isdir(path):
        return nothing
    folders, whole = [], True
    try:
        with os.scandir(path) as entries:
            for entry in entries:
                if entry.is_dir():
                    if entry.name.lower() in SUBFOLDERS and _empty(entry.path, gone):
                        folders.append(f"{rel}\\{entry.name}")
                    else:
                        whole = False
                elif not (is_residual(entry.name) or os.path.normcase(entry.path) in gone):
                    whole = False
    except OSError:
        return nothing
    others = [a for a in fs.accounts_under(rel) if int(a["id"]) != account_id]
    card = ""
    if whole and not others and not _pending_work(fs.conn, account_id):
        folders.append(rel)
        held = any(_rows(fs.conn, f"SELECT 1 FROM {t} WHERE {c} = ? LIMIT 1", (account_id,)) for t, c in _HOLDERS)
        card = KEEP_CARD if held else DELETE_CARD
    plan.steps = [Step(OpType.PRUNE_DIR, folder, None, account_id) for folder in folders]
    if card:
        plan.steps.append(Step(OpType.CARD_OFF, rel, None, account_id, _snapshot(fs.conn, row, card)))
    plan.affected_accounts, plan.affected_folders = int(bool(card)), len(folders)
    return Prune(plan, username, tuple(folders), card)


def _snapshot(connection: sqlite3.Connection, row: sqlite3.Row, card: str) -> str:
    children = {}
    if card == DELETE_CARD:
        for table, column in _CHILDREN:
            children[table] = [dict(r) for r in _rows(connection, f"SELECT * FROM {table} WHERE {column} = ?",
                                                      (row["id"],))]
    return json.dumps({"card": card, "account": dict(row), "children": children}, ensure_ascii=False)


def card_off(connection: sqlite3.Connection, payload: str) -> None:
    data = json.loads(payload)
    account_id = data["account"]["id"]
    if data["card"] == KEEP_CARD:
        connection.execute(
            "UPDATE catalog_accounts SET previous_rel_path = rel_path, rel_path = NULL, folder_id = NULL,"
            " disk_state = 'MISSING', posts_count = 0, reels_count = 0, story_count = 0, highlights_count = 0,"
            " last_media_at = NULL, updated_at = ? WHERE id = ?",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), account_id))
    for table, column in (("media_index", "account_id"), ("media_index_state", "account_id")):
        _rows(connection, f"DELETE FROM {table} WHERE {column} = ?", (account_id,))
    if data["card"] == DELETE_CARD:
        for table, column in _CHILDREN:
            _rows(connection, f"DELETE FROM {table} WHERE {column} = ?", (account_id,))
        connection.execute("DELETE FROM catalog_accounts WHERE id = ?", (account_id,))


def card_on_blocker(connection: sqlite3.Connection, payload: str) -> str:
    """Why the card cannot come back (empty text = it can)."""

    data = json.loads(payload)
    account = data["account"]
    row = connection.execute("SELECT username, rel_path FROM catalog_accounts WHERE id = ?",
                             (account["id"],)).fetchone()
    if data["card"] == KEEP_CARD:
        if row is None or str(row["username"]).casefold() != str(account["username"]).casefold():
            return f"La ficha de @{account['username']} ya no esta"
        if row["rel_path"]:
            return f"@{account['username']} ya tiene otra carpeta: {row['rel_path']}"
        return ""
    if row is not None or connection.execute(
            "SELECT 1 FROM catalog_accounts WHERE username = ? COLLATE NOCASE", (account["username"],)).fetchone():
        return f"Ya hay otra ficha en el sitio de @{account['username']}"
    wanted = rel_key(str(account["rel_path"]))
    if any(rel_key(str(r[0])) == wanted for r in connection.execute(
            "SELECT rel_path FROM catalog_accounts WHERE rel_path IS NOT NULL")):
        return f"Ya hay otra cuenta en {account['rel_path']}"
    return ""


def _insert(connection: sqlite3.Connection, table: str, values: dict) -> None:
    columns = {str(r[1]) for r in connection.execute(f"PRAGMA table_info({table})")}
    values = {k: v for k, v in values.items() if k in columns}
    connection.execute(
        f"INSERT INTO {table} ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})", list(values.values()))


def card_on(connection: sqlite3.Connection, payload: str) -> None:
    data = json.loads(payload)
    account = data["account"]
    if data["card"] == KEEP_CARD:
        columns = ("rel_path", "previous_rel_path", "folder_id", "disk_state", "posts_count", "reels_count",
                   "story_count", "highlights_count", "last_media_at")
        columns = [c for c in columns if c in account]
        connection.execute(f"UPDATE catalog_accounts SET {', '.join(f'{c} = ?' for c in columns)} WHERE id = ?",
                           [*(account[c] for c in columns), account["id"]])
        return
    if account.get("folder_id") and not connection.execute(
            "SELECT 1 FROM catalog_folders WHERE id = ?", (account["folder_id"],)).fetchone():
        account["folder_id"] = None
    _insert(connection, "catalog_accounts", account)
    for table, rows in data["children"].items():
        for row in rows:
            row.pop("id", None)
            _insert(connection, table, row)


def pruned_group(connection: sqlite3.Connection, account_id: int) -> str | None:
    """The last removal of this account's folder that has not been undone."""

    for row in connection.execute(
            "SELECT op_group, payload FROM fs_operations WHERE op_type = 'CARD_OFF' AND status = 'COMMITTED'"
            " ORDER BY id DESC"):
        if json.loads(row["payload"])["account"]["id"] == account_id:
            return str(row["op_group"])
    return None
