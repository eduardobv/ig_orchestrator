from __future__ import annotations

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

    def fake_launch(folder, state_file, language, log_file, database):
        launched.append((folder, state_file, log_file))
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
    app._open_media_viewer()
    app._open_media_viewer()

    data = (tmp_path / "data").resolve()
    assert app.launched == [(tmp_path, data / "media_viewer_ui.ini", data / "media_viewer.log")]
    assert app.shown == ["showinfo"]


def test_missing_dependency_or_folder_does_not_launch(app, tmp_path, monkeypatch) -> None:
    app.settings.telegram_desktop_download_folder = tmp_path / "no"
    app._open_media_viewer()
    monkeypatch.setattr(actions.viewer_launch, "missing_dependencies", lambda: ["PySide6"])
    app._open_media_viewer()

    assert app.launched == []
    assert app.shown == ["showwarning", "showwarning"]
