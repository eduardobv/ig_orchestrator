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
        assert discards.media_of(["ana"]) == [("ana", "post", "3701122334455660002", "library")]
        assert library_publications(connection, "ana") == [3701122334455660002]
        assert [i.name for i in trash.items()] == [STORY, NEWER]

        trash.restore(result.refs)
        LibraryScanner(connection, root=str(library)).refresh_accounts(list(trash.affected))
        assert _counts(connection)[:2] == (2, 2) and trash.items() == []
        assert discards.media_of(["ana"]) == []
    finally:
        connection.close()


def test_only_files_of_an_account_and_emptied_folders_go(database, library) -> None:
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

        stories = [Entry(e.path) for e in scan_folder(ana / "story")]
        result = trash.delete(stories)
        assert result.pruned == [ana / "story"] and not (ana / "story").exists() and ana.is_dir()
    finally:
        connection.close()


def test_restore_follows_a_moved_account_and_never_invents_its_folder(database, library) -> None:
    connection = connect(database)
    ana = library / "00.MODELS" / "ana"
    try:
        trash = LibraryTrash(library, connection)
        (ana / "extra.jpg").write_bytes(b"x")
        _age(ana / "extra.jpg")
        first, second = (trash.delete([Entry(ana / name)]).refs for name in (POST, NEWER))

        (ana / "keep").mkdir()  # an unknown folder: the account folder is never removed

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
        window.delete([window.model.rows[0]])  # a folder with files
        assert (library / "00.MODELS" / "ana").is_dir() and len(asked) == 1

        # every file: the folders go with them, and undoing brings files and folders back
        ana = library / "00.MODELS" / "ana"
        window.open_folder(ana / "story")
        wait(lambda: len(window.model.rows) == 2)
        window.delete(list(window.model.rows))
        assert not (ana / "story").exists() and window.folder == ana
        assert "quedan vacías" in asked[-1].lower()
        window.undo()
        assert len(scan_folder(ana / "story")) == 2
        wait(lambda: _counts(connection)[1] == 2)

        (ana / "reels").mkdir()
        window.delete([Entry(ana / "reels", is_dir=True)])  # an empty folder, on its own
        assert not (ana / "reels").exists()
        window.undo()
        assert (ana / "reels").is_dir()
        connection.close()
    finally:
        window.close()


def _empty_account(connection, library, username: str) -> int:
    folder = library / "00.MODELS" / username
    for name in ("story", "tagged", ".thumb.stogram"):  # as 4K Stogram leaves them
        (folder / name).mkdir(parents=True)
    for name in (POST, "Thumbs.db", f"story/{STORY}"):
        (folder / name).write_bytes(b"x")
        _age(folder / name)
    account_id = connection.execute(
        "INSERT INTO catalog_accounts (username, rel_path, status_id, is_favorite, created_at, updated_at)"
        " VALUES (?, ?, 1, 1, '', '')", (username, f"00.MODELS\\{username}")).lastrowid
    connection.execute(
        "INSERT INTO account_usernames (catalog_account_id, username, reason, created_at) VALUES (?, ?, 'INITIAL', '')",
        (account_id, username))
    connection.commit()
    LibraryScanner(connection, root=str(library)).refresh_accounts([account_id])
    return account_id


def _card(connection, username: str):
    return connection.execute("SELECT * FROM catalog_accounts WHERE username = ?", (username,)).fetchone()


def _batch(connection, status: int) -> None:
    connection.execute(
        "INSERT INTO batches (id, name, schema_version, status_id, start_date, created_at, updated_at)"
        " VALUES (1, 'b', '1', ?, '', '', '')", (status,))


@pytest.mark.parametrize("in_batch", [False, True])
def test_emptied_account_loses_folder_and_card_unless_in_a_batch(database, library, in_batch) -> None:
    connection = connect(database)
    try:
        account_id = _empty_account(connection, library, "eva")
        folder = library / "00.MODELS" / "eva"
        if in_batch:
            status = connection.execute("SELECT id FROM batch_statuses WHERE code = 'COMPLETED'").fetchone()[0]
            row_status = connection.execute(
                "SELECT id FROM batch_account_statuses WHERE code = 'COMPLETED'").fetchone()[0]
            _batch(connection, status)
            connection.execute(
                "INSERT INTO batch_accounts (batch_id, catalog_account_id, status_id, sort_order, created_at,"
                " updated_at) VALUES (1, ?, ?, 0, '', '')", (account_id, row_status))
            connection.commit()
        before = dict(_card(connection, "eva"))
        trash = LibraryTrash(library, connection, DiscardedRepository(connection))
        trash.load_accounts()
        entries = [Entry(folder / POST), Entry(folder / "story" / STORY)]
        preview = trash.preview_prunes(entries)
        assert [p.card for p in preview] == ["keep" if in_batch else "delete"]
        assert folder.is_dir()  # the preview touches nothing

        result = trash.delete(entries)
        assert not folder.exists() and not trash.warnings and folder in result.pruned
        card = _card(connection, "eva")
        if in_batch:
            assert (card["rel_path"], card["posts_count"], card["previous_rel_path"]) == (
                None, 0, before["rel_path"])
        else:
            assert card is None

        assert len(trash.restore(result.refs).restored) == 2 and not trash.warnings
        card = _card(connection, "eva")
        assert card["id"] == account_id and card["rel_path"] == before["rel_path"] and card["is_favorite"] == 1
        assert (folder / POST).is_file() and (folder / "story" / STORY).is_file()
        assert connection.execute(
            "SELECT COUNT(*) FROM account_usernames WHERE catalog_account_id = ?", (account_id,)).fetchone()[0] == 1
    finally:
        connection.close()


def test_a_reused_card_id_never_receives_the_restored_files(database, library) -> None:
    connection = connect(database)
    try:
        account_id = _empty_account(connection, library, "eva")
        folder = library / "00.MODELS" / "eva"
        trash = LibraryTrash(library, connection)
        result = trash.delete([Entry(folder / POST), Entry(folder / "story" / STORY)])
        other = _empty_account(connection, library, "lia")
        assert other == account_id  # SQLite gave the id again

        assert sorted(trash.restore(result.refs).failed) == sorted([POST, STORY])
        assert not folder.exists() and trash.warnings and len(trash.items()) == 2
    finally:
        connection.close()


def test_pending_batch_keeps_the_account_folder(database, library) -> None:
    connection = connect(database)
    try:
        account_id = _empty_account(connection, library, "eva")
        status = connection.execute("SELECT id FROM batch_statuses WHERE code = 'DRAFT'").fetchone()[0]
        row_status = connection.execute("SELECT id FROM batch_account_statuses WHERE code = 'PENDING'").fetchone()[0]
        _batch(connection, status)
        connection.execute(
            "INSERT INTO batch_accounts (batch_id, catalog_account_id, status_id, sort_order, created_at, updated_at)"
            " VALUES (1, ?, ?, 0, '', '')", (account_id, row_status))
        connection.commit()
        folder = library / "00.MODELS" / "eva"
        trash = LibraryTrash(library, connection)
        trash.delete([Entry(folder / POST), Entry(folder / "story" / STORY)])
        assert folder.is_dir() and not (folder / "story").exists()
        assert _card(connection, "eva")["rel_path"]
    finally:
        connection.close()
