"""feat-uc2-48: move files between folders. Fake trees in ``tmp_path``."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from ig_orchestrator.db.connection import connect
from ig_orchestrator.db.discarded import ensure_discarded_schema
from ig_orchestrator.db.gui_migrations import init_gui_database
from ig_orchestrator.media_viewer import file_move as moves
from ig_orchestrator.media_viewer import file_ops as ops
from ig_orchestrator.media_viewer.library_trash import LibraryTrash
from ig_orchestrator.media_viewer.trash import TrashService

ID = "3701122334455660001"
NAME = f"2026-01-02 10.00.00 {ID}_555.jpg"


def _file(path: Path, data: bytes = b"x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    stamp = time.time() - 3600
    os.utime(path, (stamp, stamp))
    return path


def _downloads(tmp_path, running=lambda: False) -> moves.FileMover:
    root = tmp_path / "TD"
    root.mkdir(exist_ok=True)
    renamer = ops.FileRenamer(root, tmp_path / ops.DOWNLOADS_JOURNAL, running=running)
    return moves.FileMover(renamer, TrashService(root, running=running))


def test_downloads_creates_the_subfolder_prunes_and_undoes(tmp_path) -> None:
    mover = _downloads(tmp_path)
    ana, bea = mover.root / "ana", mover.root / "bea"
    a = _file(ana / "story" / "a.jpg")
    b = _file(bea / "b.jpg", b"keep")
    plans = mover.plan([a], bea / "reels")
    assert plans[0].can_run and plans[0].warnings == (moves.OTHER_ACCOUNT,)
    assert mover.emptied(plans) == [ana / "story", ana]

    moved = mover.execute(plans)
    assert (bea / "reels" / "a.jpg").exists() and not ana.exists()
    assert moved.pruned == (ana / "story", ana)

    undone = mover.undo(moved.operation)
    assert not undone.failed and a.exists() and b.read_bytes() == b"keep"
    assert not (bea / "reels").exists()  # the folder it created goes too
    with pytest.raises(ops.RenameError):
        mover.undo(moved.operation)


def test_downloads_never_overwrites_and_guards(tmp_path) -> None:
    running = [False]
    mover = _downloads(tmp_path, lambda: running[0])
    a = _file(mover.root / "ana" / "a.jpg")
    other = _file(mover.root / "bea" / "a.jpg", b"other")
    assert mover.plan([a], mover.root / "bea")[0].problems == (ops.EXISTS,)
    assert mover.plan([a], mover.root / "ana")[0].problems == (ops.NO_CHANGE,)
    assert mover.plan([a], tmp_path)[0].problems == (ops.OUTSIDE,)
    assert mover.plan([a], mover.root / "nada")[0].problems == (ops.MISSING,)
    running[0] = True
    assert mover.plan([a], mover.root)[0].problems == (ops.PROTECTED,)
    assert mover.execute([]).operation == "" and other.read_bytes() == b"other" and a.exists()


@pytest.fixture()
def library(tmp_path):
    root = tmp_path / "Library"
    _file(root / "00.MODELS" / "ana" / "story" / NAME)
    _file(root / "00.MODELS" / "bea" / NAME, b"other")
    database = tmp_path / "gui.sqlite"
    init_gui_database(database)
    connection = connect(database)
    ensure_discarded_schema(connection)
    connection.execute("DELETE FROM path_roots WHERE code IN ('LIBRARY', 'TELEGRAM_DESKTOP')")
    connection.execute("INSERT INTO path_roots (code, path, updated_at) VALUES ('LIBRARY', ?, '')", (str(root),))
    for username in ("ana", "bea"):
        connection.execute(
            "INSERT INTO catalog_accounts (username, rel_path, status_id, created_at, updated_at)"
            " VALUES (?, ?, 1, '', '')", (username, f"00.MODELS\\{username}"))
    connection.commit()
    trash = LibraryTrash(root, connection)
    trash.load_accounts()
    renamer = ops.FileRenamer(root, root / ops.LIBRARY_JOURNAL, account_of=trash.account_of)
    yield root, connection, moves.FileMover(renamer, trash)
    connection.close()


def _cards(connection) -> list[str]:
    return [r[0] for r in connection.execute("SELECT username FROM catalog_accounts ORDER BY username")]


def test_library_move_removes_the_empty_account_and_undo_brings_it_back(library) -> None:
    root, connection, mover = library
    ana, bea = root / "00.MODELS" / "ana", root / "00.MODELS" / "bea"
    assert mover.plan([ana / "story" / NAME], root / "00.MODELS")[0].problems == (ops.OUTSIDE,)
    plans = mover.plan([ana / "story" / NAME], bea)
    assert plans[0].target.name == NAME.replace(".jpg", " (1).jpg")
    assert set(plans[0].warnings) == {ops.SUFFIXED, moves.OTHER_ACCOUNT} and plans[0].accounts == (1, 2)

    moved = mover.execute(plans)
    assert not ana.exists() and plans[0].target.exists() and (bea / NAME).read_bytes() == b"other"
    assert _cards(connection) == ["bea"]

    undone = mover.undo(moved.operation)
    assert not undone.failed and (ana / "story" / NAME).exists() and _cards(connection) == ["ana", "bea"]


def test_library_creates_a_media_subfolder_and_undo_removes_only_that(library) -> None:
    root, connection, mover = library
    ana = root / "00.MODELS" / "ana"
    moved = mover.execute(mover.plan([ana / "story" / NAME], ana / "reels"))
    assert (ana / "reels" / NAME).exists() and not (ana / "story").exists()
    assert _cards(connection) == ["ana", "bea"]
    assert not mover.undo(moved.operation).failed
    assert (ana / "story" / NAME).exists() and not (ana / "reels").exists()


def test_window_moves_from_the_menu_and_by_dropping(tmp_path, monkeypatch) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.ui import window as module
    from ig_orchestrator.media_viewer.ui.move_dialog import MoveDialog

    texts.load("es")
    application = QApplication.instance() or QApplication([])
    root = tmp_path / "Telegram_Desktop"
    _file(root / "a.jpg")
    _file(root / "bea" / "b.jpg")

    def accept(count, plan, notes, folders, destination, relative, parent):
        dialog = MoveDialog(count, plan, notes, folders, destination, relative, parent)
        if destination is None:
            assert not dialog.run.isEnabled()  # nothing chosen yet
            row = [dialog.folders.item(i).text() for i in range(dialog.folders.count())].index("bea")
            dialog.folders.setCurrentRow(row)
        assert dialog.run.isEnabled()
        return dialog.plans

    monkeypatch.setattr(module, "ask_move", accept)
    window = module.ViewerWindow(root, tmp_path / "ui.ini")

    def wait(condition) -> None:
        deadline = time.monotonic() + 10
        while not condition():
            application.processEvents()
            assert time.monotonic() < deadline, "timeout"
            time.sleep(0.01)

    try:
        wait(lambda: len(window.model.rows) == 2)
        row = [e.name for e in window.model.rows].index("a.jpg")
        window.current_view().setCurrentIndex(window.model.index(row, 0))
        assert window.move_button.isEnabled()
        next(a for a in window.file_menu(window.selected()).actions() if a.text() == "Mover a…").trigger()
        assert (root / "bea" / "a.jpg").exists() and not (root / "a.jpg").exists()
        wait(lambda: [e.name for e in window.model.rows] == ["bea"])
        window.undo()
        wait(lambda: sorted(e.name for e in window.model.rows) == ["a.jpg", "bea"])

        assert window.drop_target_ok(root / "bea", [root / "a.jpg"])
        assert not window.drop_target_ok(root, [root / "a.jpg"])  # already there
        window.drop_on([root / "a.jpg"], root / "bea")
        assert (root / "bea" / "a.jpg").exists()
    finally:
        window.close()
