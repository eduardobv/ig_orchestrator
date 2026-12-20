from __future__ import annotations

import sqlite3
from types import SimpleNamespace

import pytest

from ig_orchestrator.gui.library import media_viewer_actions as actions


class _Root:
    def after(self, *_args) -> None:
        pass


@pytest.fixture()
def app(tmp_path, monkeypatch):
    shown: list[str] = []
    for name in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(actions.messagebox, name,
                            lambda *_a, _n=name, **_k: shown.append(_n))
    monkeypatch.setattr(actions.viewer_launch, "missing_dependencies", lambda: [])
    launched = []

    def fake_launch(folder, state_file, language, log_file, database, open_folder, requests):
        launched.append((folder, state_file, log_file))
        target.opened = (open_folder, requests)
        return SimpleNamespace(poll=lambda: None)

    monkeypatch.setattr(actions.viewer_launch, "launch", fake_launch)
    target = actions.MediaViewerMixin()
    target.root = _Root()
    target.settings = SimpleNamespace(
        telegram_desktop_download_folder=tmp_path,
        sqlite_gui_db_path=tmp_path / "data" / "gui.sqlite",
    )
    target.shown, target.launched = shown, launched
    return target


def test_opens_the_download_folder_once(app, tmp_path) -> None:
    (tmp_path / "data").mkdir()
    app._open_media_viewer()
    app._open_media_viewer(tmp_path / "ana")

    data = (tmp_path / "data").resolve()
    assert app.launched == [(tmp_path, data / "media_viewer_ui.ini", data / "media_viewer.log")]
    assert app.shown == []
    # the second call does not start another one: it asks the open viewer to go there
    assert app.opened == (None, data / "media_viewer_open.txt")
    assert (data / "media_viewer_open.txt").read_text(encoding="utf-8") == str(tmp_path / "ana")


def test_missing_dependency_or_folder_does_not_launch(app, tmp_path, monkeypatch) -> None:
    app.settings.telegram_desktop_download_folder = tmp_path / "no"
    app._open_media_viewer()
    monkeypatch.setattr(actions.viewer_launch, "missing_dependencies", lambda: ["PySide6"])
    app._open_media_viewer()

    assert app.launched == []
    assert app.shown == ["showwarning", "showwarning"]


def test_folders_of_an_account(app, tmp_path, monkeypatch) -> None:
    (tmp_path / "ana").mkdir()
    (tmp_path / "Library" / "00.MODELS" / "ana").mkdir(parents=True)
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(
        "CREATE TABLE catalog_accounts (username TEXT, rel_path TEXT);"
        "INSERT INTO catalog_accounts VALUES ('ana', '00.MODELS\\ana'), ('bea', NULL);"
        "CREATE TABLE path_roots (code TEXT, path TEXT);")
    connection.execute("INSERT INTO path_roots VALUES ('LIBRARY', ?)", (str(tmp_path / "Library"),))
    app.connection = connection
    app.settings.working_folder = tmp_path
    opened = []
    monkeypatch.setattr(app, "_open_media_viewer", opened.append)

    app._view_downloads_of("ana")
    app._view_library_of("Ana")
    assert opened == [tmp_path / "ana", tmp_path / "Library" / "00.MODELS" / "ana"]

    app._view_downloads_of("bea")
    app._view_library_of("bea")
    app.settings.working_folder = tmp_path / "Library" / "00.MODELS"
    app.settings.telegram_desktop_download_folder = tmp_path / "Telegram_Desktop"
    app._view_downloads_of("ana")  # outside the downloads folder
    assert len(opened) == 2 and app.shown == ["showinfo"] * 3
