"""feat-uc2-39: duplicates by media id and by size and extension. Temporary folders only."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from ig_orchestrator.media_viewer.collect import Unit, collect, collect_units
from ig_orchestrator.media_viewer import content
from ig_orchestrator.media_viewer.duplicates import (CHANGED, CONTENT, KEEPER_GONE, MEDIA_ID, SAME_FILE, SIZE,
                                                  Finder, review)

ID = "3701122334455660001"
OTHER = "3701122334455660002"


def _write(root: Path, rel: str, size: int) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    old = time.time() - 3600
    os.utime(path, (old, old))
    return path


def _find(root: Path, criterion: str, kind: str | None = None):
    finder = Finder(criterion, root)
    for _, _, found in collect([root], kind, root):
        finder.add(found)
    return finder.result()


def test_same_media_id_keeps_the_largest_and_ignores_video_covers(tmp_path) -> None:
    _write(tmp_path, f"ana/2026-01-02 17.00.00 {ID}_555.jpg", 10)
    _write(tmp_path, f"ana/story/2026-01-02 10.00.00 {ID}_555.jpg", 30)
    _write(tmp_path, f"ana/reels/2026-01-02 10.00.00 {ID}_555.mp4", 99)  # the video of that cover
    _write(tmp_path, f"ana/{OTHER}.jpg", 10)
    _write(tmp_path, "ana/foto.jpg", 10)
    _write(tmp_path, "ana/nota.txt", 10)

    result = _find(tmp_path, MEDIA_ID)

    (group,) = result.groups
    assert [e.place for e in group.entries] == [os.path.join("ana", "story"), "ana"]
    assert [e.keeper for e in group.entries] == [True, False]
    assert not group.cross and result.spare == [group.entries[1]]
    assert (result.files, result.without_id) == (5, 1)


def test_equal_sizes_keep_the_oldest(tmp_path) -> None:
    _write(tmp_path, f"ana/2026-01-03 10.00.00 {ID}_555.jpg", 10)
    old = _write(tmp_path, f"ana/2026-01-02 10.00.00 {ID}_555.jpg", 10)

    assert _find(tmp_path, MEDIA_ID).groups[0].entries[0].path == old


def test_groups_across_accounts_propose_nothing(tmp_path) -> None:
    _write(tmp_path, f"ana/{ID}.jpg", 10)
    _write(tmp_path, f"eva/{ID}.jpg", 10)

    result = _find(tmp_path, MEDIA_ID)

    assert result.cross_groups == 1 and not result.spare
    assert not any(e.keeper for e in result.entries)
    assert sorted(e.origin for e in result.entries) == ["ana", "eva"]


def test_size_and_extension(tmp_path) -> None:
    _write(tmp_path, "ana/uno.jpg", 10)
    _write(tmp_path, "ana/dos.jpg", 10)
    _write(tmp_path, "ana/tres.mp4", 10)
    _write(tmp_path, "ana/vacio.jpg", 0)
    _write(tmp_path, "ana/nada.jpg", 0)

    result = _find(tmp_path, SIZE)

    assert sorted(e.name for e in result.entries) == ["dos.jpg", "uno.jpg"]
    assert result.without_id == 0


def test_a_file_reached_twice_is_not_its_own_duplicate(tmp_path) -> None:
    _write(tmp_path, f"ana/story/{ID}.jpg", 10)
    units = [Unit(tmp_path / "ana", "ana"), Unit(tmp_path / "ana" / "story", "ana", "story")]
    finder = Finder(MEDIA_ID, tmp_path)
    for _, _, found in collect_units(units, None):
        finder.add(found)

    result = finder.result()

    assert result.files == 1 and not result.groups


def test_narrowed_to_one_kind(tmp_path) -> None:
    _write(tmp_path, f"ana/{ID}.jpg", 10)
    _write(tmp_path, f"ana/story/{ID}.jpg", 10)

    assert not _find(tmp_path, MEDIA_ID, "story").groups
    assert len(_find(tmp_path, MEDIA_ID).groups) == 1


def test_window_shows_the_groups_and_leaving_them(tmp_path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.ui.window import ViewerWindow

    texts.load("es")
    application = QApplication.instance() or QApplication([])
    root = tmp_path / "Telegram_Desktop"
    _write(root, f"ana/{ID}.jpg", 10)
    _write(root, f"ana/story/{ID}.jpg", 30)
    _write(root, f"ana/{OTHER}.jpg", 5)

    def wait(condition) -> None:
        deadline = time.monotonic() + 10
        while not condition():
            application.processEvents()
            assert time.monotonic() < deadline, "timeout"
            time.sleep(0.01)

    window = ViewerWindow(root, tmp_path / "ui.ini")
    try:
        window.show()
        wait(lambda: len(window.model.rows) == 1)
        before = (window.model.sort_field, window.model.descending)

        window.find_duplicates(MEDIA_ID)
        wait(lambda: not window._listing and len(window.model.rows) == 2)
        assert [e.keeper for e in window.model.rows] == [True, False]
        assert not window.details.isColumnHidden(8)
        assert "1 grupos" in window.status.text()
        assert sum(1 for p in root.rglob("*.jpg")) == 3
        window.set_view(1)
        window.set_view(0)

        window.show_only("story")  # from the results to «Mostrar solo» and back
        wait(lambda: not window._listing and len(window.model.rows) == 1)
        assert window.model.sort_field == "origin" and window.details.isColumnHidden(8)
        window.find_duplicates(MEDIA_ID)  # over what is shown: only the story
        wait(lambda: not window._listing)
        assert not window.model.rows

        window.find_duplicates(MEDIA_ID)
        window.cancel_search()
        assert not window.criterion and window.cancel_button.isHidden()
        assert (window.model.sort_field, window.model.descending) == before
        wait(lambda: len(window.model.rows) == 1)
    finally:
        window.close()


# -- feat-uc2-40: mark and delete -------------------------------------------


def test_review_needs_the_copy_that_stays(tmp_path) -> None:
    keeper = _write(tmp_path, f"ana/{ID}.jpg", 30)
    small = _write(tmp_path, f"ana/story/{ID}.jpg", 10)
    result = _find(tmp_path, MEDIA_ID)
    keys = {e.path: e.key for e in result.entries}

    checked = review(result, {keys[small]})
    assert [e.path for e in checked.allowed] == [small]
    assert checked.kept == {(ID, "image")} and not checked.emptied

    both = review(result, set(keys.values()))
    assert len(both.allowed) == 2 and both.emptied == 1 and not both.kept

    keeper.write_bytes(b"x")  # changed since the search
    assert review(result, {keys[small]}).refused == [(small.name, KEEPER_GONE)]
    small.write_bytes(b"xx")
    assert review(result, set(keys.values())).refused == [(keeper.name, CHANGED), (small.name, CHANGED)]


def test_review_does_not_take_a_link_for_a_copy(tmp_path) -> None:
    keeper = _write(tmp_path, f"ana/{ID}.jpg", 10)
    linked = tmp_path / "ana" / "story" / f"{ID}.jpg"
    linked.parent.mkdir()
    os.link(keeper, linked)
    result = _find(tmp_path, MEDIA_ID)

    spare = {e.key for e in result.spare}

    assert [reason for _, reason in review(result, spare).refused] == [SAME_FILE]


def test_without_drops_lone_files_and_names_a_new_keeper(tmp_path) -> None:
    for size, sub in ((30, ""), (20, "story/"), (10, "reels/")):
        _write(tmp_path, f"ana/{sub}{ID}.jpg", size)
    result = _find(tmp_path, MEDIA_ID)
    first, second, third = result.entries

    left = result.without({first.key})
    assert [(e.path, e.keeper) for e in left.entries] == [(second.path, True), (third.path, False)]
    assert not result.without({first.key, second.key}).groups
    assert result.without(set()).entries[0].keeper


def test_window_marks_deletes_and_undoes(tmp_path, monkeypatch) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.db.connection import connect
    from ig_orchestrator.db.gui_migrations import init_gui_database
    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.ui.window import ViewerWindow

    texts.load("es")
    application = QApplication.instance() or QApplication([])
    root = tmp_path / "Telegram_Desktop"
    keeper = _write(root, f"ana/{ID}.jpg", 30)
    spare = _write(root, f"ana/story/{ID}.jpg", 10)
    other = _write(root, f"eva/{OTHER}.jpg", 5)
    shared = _write(root, f"ana/{OTHER}.jpg", 5)  # two accounts: never marked
    database = tmp_path / "gui.sqlite"
    init_gui_database(database)

    def wait(condition) -> None:
        deadline = time.monotonic() + 10
        while not condition():
            application.processEvents()
            assert time.monotonic() < deadline, "timeout"
            time.sleep(0.01)

    def discarded() -> list[str]:
        connection = connect(database)
        try:
            return [r[0] for r in connection.execute("SELECT media_id FROM media_discarded")]
        finally:
            connection.close()

    window = ViewerWindow(root, tmp_path / "ui.ini", database=database)
    asked: list[str] = []
    monkeypatch.setattr(window, "ask", lambda text: asked.append(text) or True)
    try:
        window.show()
        wait(lambda: len(window.model.rows) == 2)
        window.find_duplicates(MEDIA_ID)
        wait(lambda: not window._listing and len(window.model.rows) == 4)

        assert not window.mark_button.isHidden()
        window.mark_spare()
        assert [e.path for e in window.selected()] == [spare] and window.select_box.isChecked()
        window.delete_selected()

        assert not spare.exists() and keeper.exists() and other.exists() and shared.exists()
        assert not discarded()  # a copy with the same id stays
        assert sorted(e.path for e in window.model.rows) == sorted([other, shared])
        assert window.mark_button.isHidden()

        window.undo()
        assert spare.exists() and len(window.model.rows) == 4

        window.select_box.setChecked(False)
        window._select_keys({e.key for e in window.model.rows if e.path in (keeper, spare)})
        window.delete_selected()  # both copies: warns, and now it is discarded
        assert "SIN NINGUNA" in asked[-1]
        assert not keeper.exists() and set(discarded()) == {ID}

        window.find_duplicates("size")
        wait(lambda: not window._listing)
        assert window.mark_button.isHidden()
    finally:
        window.close()


def test_library_delete_from_the_results_does_not_discard_the_copy_that_stays(tmp_path) -> None:
    from ig_orchestrator.db.connection import connect
    from ig_orchestrator.db.discarded import DiscardedRepository, ensure_discarded_schema
    from ig_orchestrator.db.gui_migrations import init_gui_database
    from ig_orchestrator.media_viewer.library_trash import LibraryTrash

    library = tmp_path / "Library"
    _write(library, f"00.MODELS/ana/2026-01-02 10.00.00 {ID}_555.jpg", 30)
    spare = _write(library, f"00.MODELS/eva/2026-01-02 10.00.00 {ID}_555.jpg", 10)
    database = tmp_path / "gui.sqlite"
    init_gui_database(database)
    connection = connect(database)
    try:
        ensure_discarded_schema(connection)
        for username in ("ana", "eva"):
            connection.execute(
                "INSERT INTO catalog_accounts (username, rel_path, status_id, created_at, updated_at)"
                " VALUES (?, ?, 1, '', '')", (username, f"00.MODELS\\{username}"))
        connection.commit()
        result = _find(library, MEDIA_ID)
        entry = next(e for e in result.entries if e.path == spare)
        checked = review(result, {entry.key})  # the user's choice across accounts

        done = LibraryTrash(library, connection, DiscardedRepository(connection)).delete(
            checked.allowed, kept=checked.kept)

        assert not spare.exists() and done.refs
        assert connection.execute("SELECT COUNT(*) FROM media_discarded").fetchone()[0] == 0
    finally:
        connection.close()
