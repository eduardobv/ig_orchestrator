"""feat-uc2-37: delete files of the library to its own trash. A fake library in ``tmp_path``."""

from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.discards import library_publications
from ig_orchestrator.db.connection import connect
from ig_orchestrator.db.discarded import DiscardedRepository, ensure_discarded_schema
from ig_orchestrator.db.gui_migrations import init_gui_database
from ig_orchestrator.filesystem.run_lock import execution_mark, execution_running, library_lock_folder, marks_library
from ig_orchestrator.library.scanner import LibraryScanner
from ig_orchestrator.media_viewer.files import Entry, scan_folder
from ig_orchestrator.media_viewer.library_trash import BUSY, FOLDER, LibraryTrash
from ig_orchestrator.media_viewer.trash import MISSING, OUTSIDE

POST = "2026-01-02 10.00.00 3701122334455660001_555.jpg"
NEWER = "2026-01-03 10.00.00 3701122334455660002_555.jpg"
STORY = "2026-01-04 10.00.00 3701122334455660003_555.jpg"
COPY = "2026-01-04 10.00.00 3701122334455660003_555 (1).jpg"


def _age(path: Path) -> None:
    old = time.time() - 3600
    os.utime(path, (old, old))


@pytest.fixture()
def library(tmp_path) -> Path:
    root = tmp_path / "Library"
    for rel in (f"00.MODELS/ana/{POST}", f"00.MODELS/ana/{NEWER}", f"00.MODELS/ana/story/{STORY}",
                f"00.MODELS/ana/story/{COPY}", "accounts.sqlite", f"07.QUARANTINE/zoe/{POST}"):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
        _age(path)
    return root


@pytest.fixture()
def database(tmp_path, library) -> Path:
    path = tmp_path / "gui.sqlite"
    init_gui_database(path)
    connection = connect(path)
    ensure_discarded_schema(connection)
    connection.execute("DELETE FROM path_roots WHERE code IN ('LIBRARY', 'TELEGRAM_DESKTOP')")
    connection.execute("INSERT INTO path_roots (code, path, updated_at) VALUES ('LIBRARY', ?, '')", (str(library),))
    for username, rel in (("ana", "00.MODELS\\ana"), ("zoe", "07.QUARANTINE\\zoe")):
        connection.execute(
            "INSERT INTO catalog_accounts (username, rel_path, status_id, created_at, updated_at)"
            " VALUES (?, ?, 1, '', '')", (username, rel))
    connection.commit()
    LibraryScanner(connection, root=str(library)).refresh_accounts([1])
    connection.close()
    return path


def _counts(connection) -> tuple:
    row = connection.execute(
        "SELECT posts_count, story_count, last_media_at FROM catalog_accounts WHERE username = 'ana'").fetchone()
    index = connection.execute("SELECT COUNT(*) FROM media_index WHERE account_id = 1").fetchone()[0]
    return row[0], row[1], row[2], index


def test_delete_restore_index_and_discards(database, library) -> None:
    connection = connect(database)
    ana = library / "00.MODELS" / "ana"
    try:
        discards = DiscardedRepository(connection)
        trash = LibraryTrash(library, connection, discards)
        assert _counts(connection)[:2] == (2, 2)

        chosen = [Entry(ana / NEWER), Entry(ana / "story" / STORY)]
        assert trash.plan(chosen)[2] == {"ana": 2}
        result = trash.delete(chosen)
        LibraryScanner(connection, root=str(library)).refresh_accounts(list(trash.affected))

        assert [p.name for p in result.deleted] == [NEWER, STORY] and not result.skipped
        assert (library / ".trash" / "files").is_dir()
        assert _counts(connection) == (1, 1, "2026-01-04 10:00:00", 2)  # the copy of the story stays
        # the story still has another copy: only the post counts as discarded
        assert discards.media_of(["ana"]) == [("ana", "post", "3701122334455660002")]
        assert library_publications(connection, "ana") == [3701122334455660002]
        assert [i.name for i in trash.items()] == [STORY, NEWER]

        trash.restore(result.refs)
        LibraryScanner(connection, root=str(library)).refresh_accounts(list(trash.affected))
        assert _counts(connection)[:2] == (2, 2) and trash.items() == []
        assert discards.media_of(["ana"]) == []
    finally:
        connection.close()


def test_only_files_of_an_account_and_nothing_is_pruned(database, library) -> None:
    connection = connect(database)
    ana = library / "00.MODELS" / "ana"
    try:
        trash = LibraryTrash(library, connection, DiscardedRepository(connection))
        refused = [Entry(library / "accounts.sqlite"), Entry(ana, is_dir=True), Entry(ana / "story", is_dir=True),
                   Entry(library / "07.QUARANTINE" / "zoe" / POST), Entry(library.parent / "gui.sqlite"),
                   Entry(ana / "no.jpg")]
        allowed, skipped, _ = trash.plan(refused)
        assert allowed == [] and [r for _, r in skipped] == [OUTSIDE, FOLDER, FOLDER, OUTSIDE, OUTSIDE, MISSING]
        assert trash.delete(refused).refs == []

        busy = LibraryTrash(library, connection, running=lambda: True)
        assert busy.plan([Entry(ana / POST)])[1] == [(POST, BUSY)]

        everything = [Entry(e.path) for folder in (ana, ana / "story") for e in scan_folder(folder) if not e.is_dir]
        assert len(trash.delete(everything).refs) == 4
        assert (ana / "story").is_dir() and scan_folder(ana / "story") == []
        LibraryScanner(connection, root=str(library)).refresh_accounts([1])
        assert _counts(connection) == (0, 0, None, 0)
    finally:
        connection.close()


def test_restore_follows_a_moved_account_and_never_invents_its_folder(database, library) -> None:
    connection = connect(database)
    ana = library / "00.MODELS" / "ana"
    try:
        trash = LibraryTrash(library, connection)
        first, second = (trash.delete([Entry(ana / name)]).refs for name in (POST, NEWER))

        moved = library / "09.DELETED" / "ana"
        moved.parent.mkdir()
        shutil.move(ana, moved)
        connection.execute("UPDATE catalog_accounts SET rel_path = '09.DELETED\\ana' WHERE id = 1")
        connection.commit()
        assert trash.restore(first).restored == [moved / POST]

        connection.execute("UPDATE catalog_accounts SET rel_path = NULL WHERE id = 1")
        connection.commit()
        assert trash.restore(second).failed == [NEWER]
        assert not ana.exists() and len(trash.items()) == 1
    finally:
        connection.close()


def test_the_scanner_does_not_walk_into_the_trash(database, library) -> None:
    connection = connect(database)
    try:
        lost = library / ".trash" / "files" / "op" / "1"
        lost.mkdir(parents=True)
        (lost / POST).write_bytes(b"x")
        report = LibraryScanner(connection, root=str(library)).scan()
        assert not [f for f in report.findings if ".trash" in f.rel_path]
        assert connection.execute(
            "SELECT COUNT(*) FROM catalog_accounts WHERE rel_path LIKE '.trash%'").fetchone()[0] == 0
    finally:
        connection.close()


def test_moving_library_folders_holds_the_mark(database, tmp_path) -> None:
    connection = connect(database)
    downloads = tmp_path / "Telegram_Desktop"
    downloads.mkdir()
    connection.execute("INSERT INTO path_roots (code, path, updated_at) VALUES ('TELEGRAM_DESKTOP', ?, '')",
                       (str(downloads),))
    marks = library_lock_folder(downloads)

    class Mover:
        conn = connection

        @marks_library("-move")
        def run(self) -> bool:
            return execution_running(marks)

    try:
        assert Mover().run() and not execution_running(marks)
        with execution_mark(tmp_path / ".ig_ejecuciones"):
            assert not execution_running(marks)  # a batch does not stop library deletions
    finally:
        connection.close()


def test_window_deletes_in_the_library_after_confirming(database, library, tmp_path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.ui.window import ViewerWindow

    texts.load("es")
    application = QApplication.instance() or QApplication([])

    def wait(condition) -> None:
        deadline = time.monotonic() + 10
        while not condition():
            application.processEvents()
            assert time.monotonic() < deadline, "timeout"
            time.sleep(0.01)

    downloads = tmp_path / "Telegram_Desktop"
    downloads.mkdir()
    story = library / "00.MODELS" / "ana" / "story"
    window = ViewerWindow(downloads, tmp_path / "ui.ini", database)
    try:
        asked: list[str] = []
        window.ask = lambda text: asked.append(text) or False
        window.open_folder(story)
        wait(lambda: len(window.model.rows) == 2)
        window.grid.selectAll()
        window._on_selection()
        assert window.delete_button.isEnabled()
        window.delete_selected()  # says no
        assert "@ana: 2" in asked[0] and len(scan_folder(story)) == 2

        window.ask = lambda text: True
        window.delete([window.model.rows[0]])
        assert len(window.model.rows) == 1 and len(scan_folder(story)) == 1
        assert [i.place for i in window.trash_items()] == ["Biblioteca"]
        connection = connect(database)
        wait(lambda: _counts(connection)[1] == 1)

        window.undo()
        wait(lambda: len(window.model.rows) == 2)
        wait(lambda: _counts(connection)[1] == 2)

        window.open_folder(library / "00.MODELS")
        wait(lambda: len(window.model.rows) == 1)
        window.delete([window.model.rows[0]])  # a folder
        assert (library / "00.MODELS" / "ana").is_dir() and len(asked) == 1
        connection.close()
    finally:
        window.close()
