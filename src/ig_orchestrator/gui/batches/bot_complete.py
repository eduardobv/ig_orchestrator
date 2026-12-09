"""«Completar por bot» (feat-gui-37): reopen an account's failed URLs and close what stays failed.

The bot run itself is the normal ``run_continue --accounts`` subprocess; this module only prepares
the database before it (failed URLs back to ``PENDING``) and tidies it after (URLs the run did not
reach go back to ``FAILED_FINAL`` so nothing stays half-open). Pure SQLite, no Tk.
"""

from __future__ import annotations

from dataclasses import dataclass
from sqlite3 import Connection

from ig_orchestrator.gui.batches.resume import _has_renamed_column

_PROCESSABLE_ACCOUNT = ("PENDING", "PROCESSING", "PARTIAL", "INCOMPLETE")
_TERMINAL_URL = ("COMPLETED", "FAILED_FINAL")
_REOPENABLE_BATCH = ("AWAITING_RENAME", "FAILED", "PARTIAL", "PROCESSING", "IMPORTED")


@dataclass(frozen=True, slots=True)
class BotCandidate:
    job_id: int
    publication_type: str


@dataclass(frozen=True, slots=True)
class BotCompletionResult:
    completed: int
    still_failed: int
    restored: int
    account_status: str
    needs_rename: bool


def list_failed_candidates(connection: Connection, account_id: int) -> list[BotCandidate]:
    """The account's ``FAILED_FINAL`` URLs, in import order."""

    rows = connection.execute(
        "SELECT id, publication_type FROM url_jobs WHERE account_id = ? AND status = 'FAILED_FINAL' ORDER BY id",
        (account_id,),
    ).fetchall()
    return [BotCandidate(int(r["id"]), str(r["publication_type"])) for r in rows]


def _marks(count: int) -> str:
    return ",".join("?" for _ in range(count))


def reset_failed_urls(
    connection: Connection, *, batch_id: int, account_id: int, job_ids: list[int]
) -> int:
    """Put the chosen failed URLs back to ``PENDING`` so a bot run picks them up.

    Also makes the account processable and the batch resumable. The error text and type of each
    URL are kept (informative; the next attempt overwrites them). Returns the URLs reopened.
    """

    if not job_ids:
        return 0
    batch = connection.execute("SELECT status FROM input_batches WHERE id = ?", (batch_id,)).fetchone()
    if batch is None:
        raise ValueError(f"Batch not found: {batch_id}")
    if str(batch["status"]) not in _REOPENABLE_BATCH:
        raise ValueError("Solo se puede completar por bot en un lote no finalizado")
    owner = connection.execute(
        "SELECT status FROM accounts WHERE id = ? AND batch_id = ?", (account_id, batch_id)
    ).fetchone()
    if owner is None:
        raise ValueError(f"Account {account_id} does not belong to batch {batch_id}")
    if str(owner["status"]) == "QUARANTINED":
        raise ValueError("La cuenta esta en cuarentena: usa «Continuar descarga» desde la cuarentena")

    # ``url_jobs`` is a compatibility view in the GUI database: its UPDATE reports no rowcount.
    reopened = connection.execute(
        f"SELECT COUNT(*) FROM url_jobs WHERE account_id = ? AND status = 'FAILED_FINAL'"
        f" AND id IN ({_marks(len(job_ids))})",
        (account_id, *job_ids),
    ).fetchone()[0]
    connection.execute(
        f"""
        UPDATE url_jobs
        SET status = 'PENDING', retries = 0, non_retryable = 0, next_retry_at = NULL,
            finished_at = NULL, updated_at = datetime('now')
        WHERE account_id = ? AND status = 'FAILED_FINAL' AND id IN ({_marks(len(job_ids))})
        """,
        (account_id, *job_ids),
    )
    if str(owner["status"]) not in _PROCESSABLE_ACCOUNT:
        connection.execute(
            "UPDATE accounts SET status = 'PARTIAL', updated_at = datetime('now') WHERE id = ?",
            (account_id,),
        )
    if str(batch["status"]) != "PROCESSING":
        connection.execute(
            "UPDATE input_batches SET status = 'PARTIAL', updated_at = datetime('now') WHERE id = ?",
            (batch_id,),
        )
    connection.commit()
    return int(reopened)


def mark_account_needs_rename(connection: Connection, account_id: int) -> bool:
    """A renamed account that downloaded something new goes back to «Por renombrar»."""

    if not _has_renamed_column(connection):
        return False
    row = connection.execute("SELECT renamed_at FROM accounts WHERE id = ?", (account_id,)).fetchone()
    if row is None or not row["renamed_at"]:
        return False
    connection.execute("UPDATE accounts SET renamed_at = NULL WHERE id = ?", (account_id,))
    connection.commit()
    return True


def finish_bot_completion(
    connection: Connection, *, account_id: int, job_ids: list[int]
) -> BotCompletionResult:
    """After the run: count results, close URLs the run never reached, reopen rename if needed."""

    if not job_ids:
        return BotCompletionResult(0, 0, 0, "", False)
    rows = connection.execute(
        f"SELECT id, status FROM url_jobs WHERE account_id = ? AND id IN ({_marks(len(job_ids))})",
        (account_id, *job_ids),
    ).fetchall()
    completed = sum(1 for r in rows if str(r["status"]) == "COMPLETED")
    still_failed = sum(1 for r in rows if str(r["status"]) == "FAILED_FINAL")
    leftover = [int(r["id"]) for r in rows if str(r["status"]) not in _TERMINAL_URL]
    if leftover:
        connection.execute(
            f"""
            UPDATE url_jobs
            SET status = 'FAILED_FINAL', non_retryable = 1, next_retry_at = NULL,
                last_error = COALESCE(last_error, 'Completar por bot detenido'),
                last_error_type = COALESCE(last_error_type, 'MANUAL_ACCOUNT_COMPLETION'),
                finished_at = COALESCE(finished_at, datetime('now')), updated_at = datetime('now')
            WHERE account_id = ? AND id IN ({_marks(len(leftover))})
            """,
            (account_id, *leftover),
        )
    statuses = [
        str(r["status"])
        for r in connection.execute("SELECT status FROM url_jobs WHERE account_id = ?", (account_id,))
    ]
    account = connection.execute("SELECT status FROM accounts WHERE id = ?", (account_id,)).fetchone()
    account_status = str(account["status"]) if account is not None else ""
    if leftover and statuses and all(s in _TERMINAL_URL for s in statuses):
        if all(s == "COMPLETED" for s in statuses):
            account_status = "COMPLETED"
        elif all(s == "FAILED_FINAL" for s in statuses):
            account_status = "FAILED"
        else:
            account_status = "PARTIAL"
        connection.execute(
            "UPDATE accounts SET status = ?, updated_at = datetime('now') WHERE id = ?",
            (account_status, account_id),
        )
    connection.commit()
    needs_rename = mark_account_needs_rename(connection, account_id) if completed else False
    return BotCompletionResult(completed, still_failed, len(leftover), account_status, needs_rename)
