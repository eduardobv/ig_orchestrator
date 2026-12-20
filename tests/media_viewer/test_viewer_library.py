"""The library in the viewer (feat-gui-72): catalog tree and read-only browsing."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from ig_orchestrator.db.connection import connect
from ig_orchestrator.db.gui_migrations import init_gui_database
from ig_orchestrator.media_viewer.library import (hidden_keys, library_root, library_tree, library_units, load_library,
                                                  section_entries, section_path, visible)
from ig_orchestrator.media_viewer.files import scan_folder

PHOTO = "2026-01-02 10.00.00 3701122334455667788_555.jpg"


@pytest.fixture()
def library(tmp_path) -> Path:
    root = tmp_path / "Library"
    for folder in ("00.MODELS\\ana\\story", "00.MODELS-Deleted\\bea", "07.QUARANTINE\\zoe", ".trash"):
        (root / Path(folder.replace("\\", os.sep))).mkdir(parents=True)
    (root / "00.MODELS" / "ana" / "story" / PHOTO).write_bytes(b"x")
    return root


@pytest.fixture()
def database(tmp_path, library) -> Path:
    path = tmp_path / "gui.sqlite"
    init_gui_database(path)
    connection = connect(path)
    now = "2026-01-01"
    connection.execute("DELETE FROM path_roots WHERE code = 'LIBRARY'")
    connection.execute(
        "INSERT INTO path_roots (code, path, updated_at) VALUES ('LIBRARY', ?, ?)", (str(library), now))
    rows = [  # username, rel_path, status, favorite, posts, story, deleted_at
        ("ana", "00.MODELS\\ana", "ENABLED", 1, 0, 1, None),
        ("bea", "00.MODELS-Deleted\\bea", "DELETED", 0, 2, 0, now),
        ("zoe", "07.QUARANTINE\\zoe", "ENABLED", 0, 0, 0, None),
    ]
    for username, rel, status, favorite, posts, story, deleted_at in rows:
        connection.execute(
            "INSERT INTO catalog_accounts (username, rel_path, status_id, is_favorite, posts_count,"
            " story_count, deleted_at, created_at, updated_at) VALUES (?, ?,"
            " (SELECT id FROM catalog_account_statuses WHERE code = ?), ?, ?, ?, ?, ?, ?)",
            (username, rel, status, favorite, posts, story, deleted_at, now, now))
    connection.commit()
    connection.close()
    return path


def test_tree_comes_from_the_catalog(database, library) -> None:
    connection = connect(database)
    try:
        assert library_root(connection) == library
        index = load_library(connection, library)
        tree = library_tree(index, "Biblioteca")
        offline = library_tree(load_library(connection, library / "no"), "Biblioteca")
    finally:
        connection.close()

    assert [(n.label, n.count, n.tone) for n in tree.children] == [
        ("00.MODELS", 1, ""), ("00.MODELS-Deleted", 1, "deleted")]
    assert tree.count == 2  # quarantine is not part of the catalog tree
    ana = tree.children[0].children[0]
    assert (ana.label, ana.count, ana.tone) == ("ana", 1, "favorite")
    assert [(n.label, n.count) for n in ana.children] == [("story", 1)]
    bea = tree.children[1].children[0]
    assert (bea.label, bea.count, bea.tone) == ("bea", 2, "deleted")  # with deleted_at
    assert not offline.enabled and offline.children == []
    assert ".trash" not in [e.name for e in visible(scan_folder(library))]


def test_sections_filter_and_what_show_only_reads(database, library) -> None:
    connection = connect(database)
    try:
        index = load_library(connection, library)
    finally:
        connection.close()

    def names(mode: str) -> list[str]:
        return [n.label for n in library_tree(index, "", mode).children]

    assert names("normal") == ["00.MODELS"]
    assert names("only_deleted") == ["00.MODELS-Deleted"]
    assert names("only_inactive") == []
    assert [e.name for e in section_entries(index, "favorite", "normal")] == ["ana"]
    assert [(e.name, e.origin) for e in section_entries(index, "deleted", "normal")] == [
        ("bea", "00.MODELS-Deleted")]  # the group ignores the filter
    assert [e.name for e in visible(scan_folder(library), hidden_keys(index, "normal"))] == [
        "00.MODELS", "07.QUARANTINE"]

    def units(folder, mode="both") -> list[str]:
        return [u.account for u in library_units(index, [folder], mode)]

    assert units(library) == ["ana", "bea"]  # quarantine and .trash are not read
    assert units(library, "normal") == ["ana"]
    assert units(library / "00.MODELS-Deleted", "normal") == ["bea"]  # picked on purpose
    assert units(section_path("deleted"), "normal") == ["bea"]
    story = library_units(index, [library / "00.MODELS" / "ana" / "story"])[0]
    assert (story.account, story.category) == ("ana", "story")


def test_window_browses_the_library_read_only(database, library, tmp_path) -> None:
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
    before = sorted(str(p) for p in library.rglob("*"))
    window = ViewerWindow(downloads, tmp_path / "ui.ini", database)
    try:
        window.ask = lambda _: pytest.fail("the library must not reach a confirmation")
        assert window.tree_panel.tree.topLevelItemCount() >= 1
        wait(lambda: window.tree_panel.tree.topLevelItemCount() == 5)
        assert window.tree_panel.tree.topLevelItem(0).data(0, 256) == downloads

        window.open_folder(library)
        wait(lambda: len(window.model.rows) == 3)  # without .trash
        window.open_folder(library / "00.MODELS" / "ana" / "story")
        wait(lambda: [e.name for e in window.model.rows] == [PHOTO])
        window.grid.selectAll()
        window._on_selection()
        assert not window.delete_button.isEnabled()
        window.delete_selected()
        window.delete([window.model.rows[0]])  # the Supr key of the large view
        window.open_folder(library)
        window.show_only("story")
        wait(lambda: not window._listing)
        assert [(e.name, e.origin) for e in window.model.rows] == [(PHOTO, "ana")]
        window.grid.selectAll()
        window._on_selection()
        assert not window.delete_button.isEnabled()
        window.delete_selected()

        window.open_folder(section_path("deleted"))
        assert [e.name for e in window.model.rows] == ["bea"]
        window.tree_panel.set_mode("normal")
        assert [e.name for e in window.model.rows] == ["bea"]
        window.open_folder(library)
        wait(lambda: sorted(e.name for e in window.model.rows) == ["00.MODELS", "07.QUARANTINE"])
        window.open_folder(library / "00.MODELS" / "ana" / "story")
        wait(lambda: len(window.model.rows) == 1)
        assert [a.text() for a in window.file_menu(window.model.rows).actions()
                if "Eliminar" in a.text()] == []

        for _ in range(3):
            window.go_up()
        window.go_up()  # stops at the library root
        assert window.folder == library

        window.open_folder(downloads)
        assert window.writable()
        assert window.model.sort_field == "age"  # given back after «Mostrar solo»
    finally:
        window.close()
    assert sorted(str(p) for p in library.rglob("*")) == before
