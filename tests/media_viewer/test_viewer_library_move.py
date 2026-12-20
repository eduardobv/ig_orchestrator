"""feat-uc2-42: new folder in the library from the viewer. A fake library in ``tmp_path``."""

from __future__ import annotations

from pathlib import Path

import pytest

from ig_orchestrator.db.connection import connect
from ig_orchestrator.db.gui_migrations import init_gui_database
from ig_orchestrator.media_viewer.library_move import BUSY, NOT_CATALOG, OFFLINE, LibraryMover, MoveError


@pytest.fixture()
def library(tmp_path) -> Path:
    root = tmp_path / "Library"
    (root / "00.MODELS" / "ana").mkdir(parents=True)
    (root / "00.MODELS" / "ana" / "a.jpg").write_bytes(b"x")
    (root / "00.MODELS-Inactive").mkdir()
    return root


@pytest.fixture()
def connection(tmp_path, library):
    path = tmp_path / "gui.sqlite"
    init_gui_database(path)
    conn = connect(path)
    conn.execute("DELETE FROM path_roots WHERE code = 'LIBRARY'")
    conn.execute("INSERT INTO path_roots (code, path, updated_at) VALUES ('LIBRARY', ?, '')", (str(library),))
    conn.execute("INSERT INTO catalog_accounts (username, rel_path, status_id, created_at, updated_at)"
                 " VALUES ('ana', '00.MODELS\\ana', 1, '', '')")
    conn.commit()
    mover = LibraryMover(conn, library)
    mover.fs.ensure_folder_rows("00.MODELS")
    mover.fs.ensure_folder_rows("00.MODELS-Inactive")
    conn.commit()
    yield conn
    conn.close()


def test_folder_and_account_are_told_apart(connection, library) -> None:
    mover = LibraryMover(connection, library)
    assert mover.folder_id(library / "00.MODELS") is not None
    assert mover.folder_id(library / "00.MODELS" / "ana") is None  # an account is not a folder
    assert mover.account_id(library / "00.MODELS" / "ana") is not None
    assert mover.account_id(library / "00.MODELS") is None
    assert mover.folder_id(library / "nope") is None
    with pytest.raises(MoveError):
        mover.rel_of(library.parent)
    assert [d.rel for d in mover.destinations()] == ["00.MODELS", "00.MODELS-Inactive"]


def test_new_folder_runs_and_is_undone(connection, library) -> None:
    mover = LibraryMover(connection, library)
    preview = mover.plan_new_folder(library / "00.MODELS", "grupo")
    assert preview.plan.can_execute and preview.status == []
    assert not (library / "00.MODELS" / "grupo").exists()  # a preview writes nothing

    done = mover.execute(preview)
    assert (library / "00.MODELS" / "grupo").is_dir()
    assert mover.folder_id(library / "00.MODELS" / "grupo") is not None
    assert mover.undo_reason(done.group) == ""

    mover.undo(done.group)
    assert not (library / "00.MODELS" / "grupo").exists()
    assert mover.fs.folder_id_for_rel("00.MODELS\\grupo") is None
    assert (library / "00.MODELS" / "ana" / "a.jpg").read_bytes() == b"x"


def test_new_folder_conflicts_do_not_overwrite(connection, library) -> None:
    mover = LibraryMover(connection, library)
    clash = mover.plan_new_folder(library / "00.MODELS", "ana")
    assert not clash.plan.can_execute  # already there: a conflict, never overwritten
    with pytest.raises(MoveError):
        mover.execute(clash)
    invalid = mover.plan_new_folder(library / "00.MODELS", "a:b")
    assert not invalid.plan.can_execute
    with pytest.raises(MoveError) as caught:
        mover.plan_new_folder(library / "00.MODELS" / "ana", "x")  # parent is an account
    assert caught.value.code == NOT_CATALOG


def test_guards_busy_and_offline(connection, library, tmp_path) -> None:
    busy = LibraryMover(connection, library, running=lambda: True)
    with pytest.raises(MoveError) as caught:
        busy.plan_new_folder(library / "00.MODELS", "x")
    assert caught.value.code == BUSY
    assert busy.undo_reason("whatever") == BUSY
    away = LibraryMover(connection, tmp_path / "gone")
    assert away.blocked() == OFFLINE


def test_window_new_folder_preview_and_undo(connection, library, tmp_path, monkeypatch) -> None:
    import os
    import time

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QInputDialog

    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.ui import window as window_module
    from ig_orchestrator.media_viewer.ui.window import ViewerWindow

    texts.load("es")
    application = QApplication.instance() or QApplication([])
    downloads = tmp_path / "Telegram_Desktop"
    downloads.mkdir()
    database = Path(connection.execute("PRAGMA database_list").fetchone()[2])
    window = ViewerWindow(downloads, tmp_path / "ui.ini", database)
    try:
        previews = []
        answer = {"ok": False}
        monkeypatch.setattr(window_module, "confirm_plan", lambda preview, parent: previews.append(preview) or answer["ok"])
        monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("grupo", True)))
        target = library / "00.MODELS"
        assert window.library_folder(target)
        assert not window.library_folder(target / "ana")  # an account has no «Nueva carpeta»
        assert not window.library_folder(downloads)
        menu = window.folder_menu(target)
        assert any(a.text().startswith("Nueva carpeta") for a in menu.actions())
        assert not any(a.text().startswith("Nueva carpeta") for a in window.folder_menu(target / "ana").actions())

        window.new_folder(target)  # the user says no in the preview
        assert previews and not (target / "grupo").exists() and window._undo == []

        answer["ok"] = True
        window.new_folder(target)
        assert (target / "grupo").is_dir() and len(window._undo) == 1

        window.undo()
        assert not (target / "grupo").exists() and window._undo == []
        application.processEvents()
        time.sleep(0)
    finally:
        window.close()
