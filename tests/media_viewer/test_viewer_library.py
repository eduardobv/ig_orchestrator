"""The library in the viewer (feat-gui-72): catalog tree and read-only browsing."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from ig_orchestrator.db.connection import connect
from ig_orchestrator.db.gui_migrations import init_gui_database
from ig_orchestrator.media_viewer.library import build_library_tree, library_root, visible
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
        tree = build_library_tree(connection, library, "Biblioteca")
        offline = build_library_tree(connection, library / "no", "Biblioteca")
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
        wait(lambda: window.tree_panel.tree.topLevelItemCount() == 2)
        assert window.tree_panel.tree.topLevelItem(0).data(0, 256) == downloads

        window.open_folder(library)
        wait(lambda: len(window.model.rows) == 3)  # without .trash
        window.open_folder(library / "00.MODELS" / "ana" / "story")
        wait(lambda: [e.name for e in window.model.rows] == [PHOTO])
        window.grid.selectAll()
        window._on_selection()
        assert not window.delete_button.isEnabled()
        assert not window.show_button.isEnabled()
        window.delete_selected()
        window.delete([window.model.rows[0]])  # the Supr key of the large view
        window.show_only("story")
        assert window.category == ""
        assert [a.text() for a in window.file_menu(window.model.rows).actions()
                if "Eliminar" in a.text()] == []

        for _ in range(3):
            window.go_up()
        window.go_up()  # stops at the library root
        assert window.folder == library

        window.open_folder(downloads)
        assert window.show_button.isEnabled()
    finally:
        window.close()
    assert sorted(str(p) for p in library.rglob("*")) == before
