"""Which just-imported batches can still be renamed from the pull dialog (feat-gui-36)."""

from __future__ import annotations

from sqlite3 import Connection

from ig_orchestrator.gui.batches.resume import list_renamed_usernames


def renamable_batch_ids(connection: Connection, batch_ids: list[int]) -> list[int]:
    """Batches that are ``AWAITING_RENAME`` and have no account renamed yet.

    An already renamed or processed batch is never offered again.
    """

    result: list[int] = []
    for batch_id in dict.fromkeys(batch_ids):
        row = connection.execute(
            "SELECT status FROM input_batches WHERE id = ?", (batch_id,)
        ).fetchone()
        if row is None or str(row["status"]) != "AWAITING_RENAME":
            continue
        if list_renamed_usernames(connection, batch_id):
            continue
        result.append(batch_id)
    return result
