"""feat-gui-54: mark as deleted the accounts a Chrome scan did not find."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.job import plan_job
from ig_orchestrator.chrome_scan.result import AccountResult
from ig_orchestrator.chrome_scan.store import (
    create_scan_job,
    deleted_usernames,
    record_account,
    start_run,
)
from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.chrome_scan.mixin import ChromeScanMixin
from ig_orchestrator.gui.chrome_scan.scan_dialog import ChromeScanDialog
from ig_orchestrator.gui.chrome_scan.table import TableRow, deletion_targets, row_values
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.library import lifecycle_actions


def test_targets_are_the_missing_accounts_unless_failed_rows_are_marked() -> None:
    rows = [
        TableRow("ok", 1, "", status="OK"),
        TableRow("gone", 2, "", status="NOT_FOUND"),
        TableRow("owner", 3, "", status="OWNER_MISMATCH"),
        TableRow("pending", 4, ""),
        TableRow("done", 5, "", status="NOT_FOUND", deleted=True),
    ]
    assert deletion_targets(rows, []) == ["gone"]
    assert deletion_targets(rows, [2]) == ["owner"]  # marked by hand
    assert deletion_targets(rows, [0, 3, 4]) == ["gone"]  # nothing usable marked
    assert t("chrome.st.deleted") in row_values(rows[4], False)[2]


class _App(ChromeScanMixin, lifecycle_actions.AccountLifecycleActionsMixin):
    def __init__(self, conn, db: Path, root: tk.Tk) -> None:
        self.connection = conn
        self.root = root
        self.settings = type("S", (), {"sqlite_gui_db_path": str(db)})()
        self.changes = 0

    def _fsops_guard(self) -> bool:
        return True

    def _write_console(self, text: str) -> None:
        pass

    def _set_status(self, text: str) -> None:
        pass

    def _after_fsops_change(self) -> None:
        self.changes += 1


def test_window_marks_and_moves_the_missing_accounts(tmp_path: Path, monkeypatch) -> None:
    lib = tmp_path / "lib"
    for name in ("ana", "bea"):
        (lib / "00.MODELS" / name).mkdir(parents=True)
    db = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    conn.execute("UPDATE path_roots SET path = ? WHERE code = 'LIBRARY'", (str(lib),))
    parent = None
    for depth, path in enumerate((str(lib), str(lib / "00.MODELS"))):
        parent = conn.execute(
            "INSERT INTO catalog_folders (parent_id, name, full_path, depth, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, 'x', 'x')",
            (parent, Path(path).name, path, depth),
        ).lastrowid
    ids = []
    for name in ("ana", "bea"):
        aid = conn.execute(
            "INSERT INTO catalog_accounts (username, folder_id, rel_path, status_id, created_at, updated_at)"
            " VALUES (?, ?, ?, 1, 'x', 'x')",
            (name, parent, f"00.MODELS\\{name}"),
        ).lastrowid
        conn.execute(
            "INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
            " VALUES (?, 0, 1, 1000, '2030-01-01T00:00:00', 't')",
            (aid,),
        )
        ids.append(int(aid))
    conn.commit()
    plan = plan_job(conn, account_ids=ids)
    scan_job_id = create_scan_job(conn, plan)
    run = start_run(conn, scan_job_id, plan)
    record_account(conn, run, AccountResult("ana", "OK"))
    record_account(conn, run, AccountResult("bea", "NOT_FOUND"))

    asked: list[list[int]] = []

    def choose(_parent, service, account_ids):
        asked.append(account_ids)
        return service.plan_mark_deleted(account_ids)

    monkeypatch.setattr(lifecycle_actions, "choose_delete_plan", choose)
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk is not available")
    root.withdraw()
    try:
        app = _App(conn, db, root)
        dialog = ChromeScanDialog(app, plan, folder_ids=[], account_ids=ids, favorites=False,
                                  scan_job_id=scan_job_id)
        assert dialog.delete_button.winfo_manager() == "pack"
        assert dialog.delete_button.cget("text") == t("chrome.mark_deleted", count=1)

        dialog.mark_deleted()

        assert asked == [[ids[1]]] and app.changes == 1
        assert (lib / "09.DELETED" / "bea").is_dir() and not (lib / "00.MODELS" / "bea").exists()
        assert deleted_usernames(conn) == {"bea"}
        assert [c.username for c in dialog.plan.candidates] == ["ana"]
        assert not dialog.delete_button.winfo_manager()
        bea = next(r for r in dialog.rows if r.username == "bea")
        assert bea.deleted and not bea.selectable
        dialog.window.destroy()
    finally:
        root.destroy()
        conn.close()
