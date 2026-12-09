from __future__ import annotations

from pathlib import Path

from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.batches.resume import mark_accounts_renamed
from ig_orchestrator.gui.exchange.pull_rename import renamable_batch_ids

NOW = "2026-10-10T10:00:00"


def add_batch(conn, name: str, status: str) -> int:
    status_id = conn.execute("SELECT id FROM batch_statuses WHERE code = ?", (status,)).fetchone()[0]
    batch_id = conn.execute(
        "INSERT INTO batches (name, schema_version, status_id, start_date, created_at, updated_at)"
        " VALUES (?, '1.0', ?, '2026-10-10', ?, ?)",
        (name, status_id, NOW, NOW),
    ).lastrowid
    conn.commit()
    return batch_id


def add_account(conn, batch_id: int, username: str) -> int:
    catalog_id = conn.execute(
        "INSERT INTO catalog_accounts (username, instagram_user_id, status_id, created_at, updated_at)"
        " VALUES (?, ?, 1, ?, ?)", (username, f"id_{username}", NOW, NOW)).lastrowid
    status_id = conn.execute("SELECT id FROM batch_account_statuses WHERE code = 'COMPLETED'").fetchone()[0]
    conn.execute(
        "INSERT INTO batch_accounts (batch_id, catalog_account_id, download_stories, is_new_account, status_id,"
        " sort_order, created_at, updated_at) VALUES (?, ?, 0, 0, ?, 1, ?, ?)",
        (batch_id, catalog_id, status_id, NOW, NOW),
    )
    conn.commit()
    return int(conn.execute("SELECT id FROM accounts WHERE batch_id = ?", (batch_id,)).fetchone()[0])


def test_only_awaiting_rename_untouched_batches_are_renamable(tmp_path: Path) -> None:
    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    with connect(db) as conn:
        fresh = add_batch(conn, "fresh", "AWAITING_RENAME")
        add_account(conn, fresh, "alice")
        renamed = add_batch(conn, "renamed", "AWAITING_RENAME")
        account_id = add_account(conn, renamed, "bob")
        mark_accounts_renamed(conn, batch_id=renamed, account_ids=[account_id])
        done = add_batch(conn, "done", "COMPLETED")
        add_account(conn, done, "carol")

        assert renamable_batch_ids(conn, [fresh, renamed, done, 9999, fresh]) == [fresh]
        assert renamable_batch_ids(conn, []) == []


def test_pull_dialog_builds_with_rename_and_clean_buttons(tmp_path: Path) -> None:
    import pytest

    tk = pytest.importorskip("tkinter")
    from types import SimpleNamespace

    from ig_orchestrator.gui.exchange.pull_dialog import PullDialogMixin

    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk display is not available")
    root.withdraw()

    class Host(PullDialogMixin):
        pass

    try:
        with connect(db) as conn:
            host = Host()
            host.root = root
            host.connection = conn
            host.settings = SimpleNamespace(
                working_folder=tmp_path / "work", download_stable_seconds=5, sqlite_gui_db_path=db
            )
            host.process_runner = SimpleNamespace(is_running=lambda: False)
            host._open_pull_dialog()
            window = host._pull_window
            window.update()
            texts = []

            def walk(widget) -> None:
                for child in widget.winfo_children():
                    try:
                        texts.append((str(child.cget("text")), str(child.cget("state"))))
                    except tk.TclError:
                        pass
                    walk(child)

            walk(window)
            states = dict(texts)
            assert states["Renombrar"] == "disabled"  # nothing imported in this window
            assert "Limpiar importados…" in states and "Solo nuevos" in states
            window.destroy()
    finally:
        root.destroy()
