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


def _account_row(connection, username: str = "ana"):
    return connection.execute(
        "SELECT a.rel_path, s.code FROM catalog_accounts a JOIN catalog_account_statuses s ON s.id = a.status_id"
        " WHERE a.username = ?", (username,)).fetchone()


def test_move_account_changes_status_and_is_undone(connection, library) -> None:
    mover = LibraryMover(connection, library)
    inactive = mover.fs.folder_id_for_rel("00.MODELS-Inactive")
    assert "00.MODELS-Inactive" in [d.rel for d in mover.destinations()]

    preview = mover.plan_move(library / "00.MODELS" / "ana", inactive)
    assert preview.plan.can_execute
    assert preview.status == [("@ana", "INACTIVATE")]  # the preview says it
    assert preview.sources == [library / "00.MODELS" / "ana"]
    assert preview.targets == [library / "00.MODELS-Inactive" / "ana"]
    assert (library / "00.MODELS" / "ana" / "a.jpg").exists()  # still there

    done = mover.execute(preview)
    assert not (library / "00.MODELS" / "ana").exists()
    assert (library / "00.MODELS-Inactive" / "ana" / "a.jpg").read_bytes() == b"x"
    assert tuple(_account_row(connection)) == ("00.MODELS-Inactive\\ana", "INACTIVE")
    assert any("ana" in m for m in done.messages)

    mover.undo(done.group)
    assert (library / "00.MODELS" / "ana" / "a.jpg").exists() and not (library / "00.MODELS-Inactive" / "ana").exists()
    assert _account_row(connection)[0] == "00.MODELS\\ana"
    assert _account_row(connection)[1] != "INACTIVE"


def test_move_folder_with_accounts_and_never_overwrites(connection, library) -> None:
    mover = LibraryMover(connection, library)
    (library / "00.MODELS-Inactive" / "ana").mkdir()  # the name is taken at the destination
    inactive = mover.fs.folder_id_for_rel("00.MODELS-Inactive")
    clash = mover.plan_move(library / "00.MODELS" / "ana", inactive)
    assert not clash.plan.can_execute  # a conflict: nothing is overwritten
    with pytest.raises(MoveError):
        mover.execute(clash)
    assert (library / "00.MODELS" / "ana" / "a.jpg").exists()
    (library / "00.MODELS-Inactive" / "ana").rmdir()

    assert not mover.can_move(library / "00.MODELS")  # a category stays where it is
    mover.execute(mover.plan_new_folder(library / "00.MODELS", "grp"))
    (library / "00.MODELS" / "grp" / "bea").mkdir()
    (library / "00.MODELS" / "grp" / "bea" / "b.jpg").write_bytes(b"y")
    connection.execute("INSERT INTO catalog_accounts (username, rel_path, status_id, created_at, updated_at)"
                       " VALUES ('bea', '00.MODELS\\grp\\bea', 1, '', '')")
    connection.commit()
    group = mover.folder_id(library / "00.MODELS" / "grp")
    assert mover.can_move(library / "00.MODELS" / "grp")
    moved = mover.plan_move(library / "00.MODELS" / "grp", inactive)  # a folder, with its accounts
    assert moved.plan.can_execute and moved.status == [("@bea", "INACTIVATE")]
    mover.execute(moved)
    assert (library / "00.MODELS-Inactive" / "grp" / "bea" / "b.jpg").exists()
    assert mover.folder_id(library / "00.MODELS-Inactive" / "grp") == group  # same row, new place
    assert _account_row(connection, "bea")[0] == "00.MODELS-Inactive\\grp\\bea"


def test_destinations_leave_out_the_folder_itself_and_no_change_is_a_conflict(connection, library) -> None:
    mover = LibraryMover(connection, library)
    assert [d.rel for d in mover.destinations(library / "00.MODELS")] == ["00.MODELS-Inactive"]
    models = mover.fs.folder_id_for_rel("00.MODELS")
    assert not mover.plan_move(library / "00.MODELS" / "ana", models).plan.can_execute  # already there
    with pytest.raises(MoveError) as caught:
        mover.plan_move(library / "nowhere", models)
    assert caught.value.code == NOT_CATALOG
    with pytest.raises(MoveError):
        LibraryMover(connection, library, running=lambda: True).plan_move(library / "00.MODELS" / "ana", models)


def test_hashes_of_a_moved_folder_are_forgotten(tmp_path) -> None:
    from ig_orchestrator.media_viewer.content import HashStore
    from ig_orchestrator.media_viewer.files import path_key

    store = HashStore(tmp_path / "h.sqlite")
    try:
        keys = [path_key(tmp_path / "ana" / "a.jpg"), path_key(tmp_path / "ana" / "story" / "b.jpg"),
                path_key(tmp_path / "ana2" / "c.jpg"), path_key(tmp_path / "zoe" / "d.jpg")]
        store.save([(k, 1, 1.0, "h", "f") for k in keys])
        store.forget_under([path_key(tmp_path / "ana")])
        assert set(store.lookup(keys)) == {keys[2], keys[3]}  # «ana2» is another folder
    finally:
        store.close()


def test_window_moves_with_the_picker_and_forgets_hashes(connection, library, tmp_path, monkeypatch) -> None:
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.content import HashStore
    from ig_orchestrator.media_viewer.files import path_key
    from ig_orchestrator.media_viewer.ui import window as window_module
    from ig_orchestrator.media_viewer.ui.window import ViewerWindow

    texts.load("es")
    QApplication.instance() or QApplication([])
    downloads = tmp_path / "Telegram_Desktop"
    downloads.mkdir()
    database = Path(connection.execute("PRAGMA database_list").fetchone()[2])
    window = ViewerWindow(downloads, tmp_path / "ui.ini", database)
    try:
        ana = library / "00.MODELS" / "ana"
        inactive = window.mover.fs.folder_id_for_rel("00.MODELS-Inactive")
        store = HashStore(window._hash_path)
        store.save([(path_key(ana / "a.jpg"), 1, 1.0, "h", "f")])
        store.close()
        shown = []
        monkeypatch.setattr(window_module, "pick_destination", lambda *a, **k: inactive)
        monkeypatch.setattr(window_module, "confirm_plan", lambda preview, parent: shown.append(preview) or True)
        assert window.library_movable(ana) and not window.library_movable(library / "00.MODELS")
        assert not window.library_movable(downloads)
        labels = [a.text() for a in window.folder_menu(ana).actions()]
        assert "Mover a…" in labels and not any(x.startswith("Nueva carpeta") for x in labels)

        window.move_to(ana)
        assert shown[0].status == [("@ana", "INACTIVATE")]
        assert (library / "00.MODELS-Inactive" / "ana").is_dir() and not ana.exists()
        store = HashStore(window._hash_path)
        assert store.lookup([path_key(ana / "a.jpg")]) == {}  # forgotten
        store.close()

        window.undo()
        assert ana.is_dir() and not (library / "00.MODELS-Inactive" / "ana").exists()
    finally:
        window.close()


def test_folder_picker_filters_and_creates(connection, library) -> None:
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.ui.folder_picker import FolderPicker

    texts.load("es")
    QApplication.instance() or QApplication([])
    mover = LibraryMover(connection, library)
    made: list[Path] = []

    def create(parent: Path) -> bool:
        made.append(parent)
        mover.execute(mover.plan_new_folder(parent, "nueva"))
        return True

    picker = FolderPicker("ana", lambda: mover.destinations(library / "00.MODELS" / "ana"), library, create)
    assert picker.chosen() is None and not picker.ok.isEnabled()
    top = [picker.tree.topLevelItem(i) for i in range(picker.tree.topLevelItemCount())]
    assert [i.text(0) for i in top] == ["00.MODELS", "00.MODELS-Inactive"]
    picker.tree.setCurrentItem(top[1])
    assert picker.chosen() == top[1].data(0, 256) and picker.ok.isEnabled()
    picker.search.setText("inactive")
    assert top[0].isHidden() and not top[1].isHidden()
    picker._new()  # «Nueva carpeta…» inside the chosen one; the tree is read again and selects the folder
    assert made == [library / "00.MODELS-Inactive"] and (library / "00.MODELS-Inactive" / "nueva").is_dir()
