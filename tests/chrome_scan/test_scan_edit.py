"""feat-gui-55: remove accounts from a scan; «Scan mode» catalog menu add / remove."""

from __future__ import annotations

from ig_orchestrator.chrome_scan.store import PENDING, remove_pending_accounts
from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.chrome_scan.table import TableRow, removable_usernames


def test_only_unscanned_marked_rows_can_be_removed() -> None:
    rows = [TableRow("a", 1, ""), TableRow("b", 2, "", status="OK"), TableRow("c", 3, "")]
    assert removable_usernames(rows, [0, 1, 2, 9]) == ["a", "c"]


def test_remove_pending_accounts_keeps_scanned_rows(tmp_path) -> None:
    path = tmp_path / "gui.sqlite"
    init_gui_database(path)
    connection = connect(path)
    connection.execute(
        "INSERT INTO chrome_scan_jobs (job_id, source_kind, source_path, state, created_at, updated_at)"
        " VALUES ('j', 'x', '', 'PREPARED', 't', 't')"
    )
    job = connection.execute("SELECT id FROM chrome_scan_jobs").fetchone()[0]
    for pos, (name, status) in enumerate([("Alice", PENDING), ("bob", "OK")]):
        connection.execute(
            "INSERT INTO chrome_scan_job_accounts (scan_job_id, position, username, folder_rel, status)"
            " VALUES (?, ?, ?, '', ?)",
            (job, pos, name, status),
        )
    assert remove_pending_accounts(connection, job, ["alice", "BOB"]) == 1
    left = [r[0] for r in connection.execute("SELECT username FROM chrome_scan_job_accounts")]
    assert left == ["bob"]
