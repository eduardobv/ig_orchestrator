"""The Qt window on a temporary folder (offscreen). Skipped without PySide6."""

from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ig_orchestrator.media_viewer import texts  # noqa: E402
from ig_orchestrator.media_viewer.ui.window import ViewerWindow  # noqa: E402


@pytest.fixture(scope="module")
def application():
    texts.load("es")
    return QApplication.instance() or QApplication([])


def _wait(application, condition, seconds: float = 10) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        application.processEvents()
        assert time.monotonic() < deadline, "timeout"
        time.sleep(0.01)


def _snapshot(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.fixture()
def downloads(tmp_path) -> Path:
    root = tmp_path / "Telegram_Desktop"
    (root / "cuenta" / "story").mkdir(parents=True)
    Image.new("RGB", (40, 80), "red").save(root / "3701122334455667788.jpg")
    Image.new("RGB", (80, 40), "blue").save(root / "cuenta" / "story" / "3701122334455667999.jpg")
    (root / "nota.txt").write_text("hola", encoding="utf-8")
    return root


def _names(window) -> list[str]:
    return [e.name for e in window.model.rows]


def test_browse_large_view_and_live_refresh_are_read_only(application, downloads, tmp_path) -> None:
    before = _snapshot(downloads)
    state = tmp_path / "ui.ini"
    window = ViewerWindow(downloads, state)
    try:
        window.show()
        _wait(application, lambda: len(window.model.rows) == 3)
        image_row = _names(window).index("3701122334455667788.jpg")
        image_key = window.model.rows[image_row].key
        _wait(application, lambda: window.thumbs.dims.get(image_key) == (40, 80))

        window.activate(image_row)
        _wait(application, lambda: window.large.pages.currentWidget() is window.large.image)
        window.large.close_view()
        assert window.pages.currentIndex() == 0

        window.open_folder(downloads / "cuenta")
        window.together_box.setChecked(True)
        _wait(application, lambda: _names(window) == ["3701122334455667999.jpg"])
        assert window.model.rows[0].origin == "story"
        assert _snapshot(downloads) == before

        # something else (a running batch) adds a file, then takes the folder away
        window.together_box.setChecked(False)
        _wait(application, lambda: _names(window) == ["story"])
        shutil.copy(downloads / "3701122334455667788.jpg", downloads / "cuenta" / "nuevo.jpg")
        _wait(application, lambda: _names(window) == ["story", "nuevo.jpg"])
        shutil.rmtree(downloads / "cuenta")
        _wait(application, lambda: window.folder == downloads and len(window.model.rows) == 2)
    finally:
        window.close()
    assert state.exists()


def test_refresh_keeps_the_selection(application, downloads, tmp_path) -> None:
    window = ViewerWindow(downloads, tmp_path / "ui.ini")
    try:
        window.show()
        _wait(application, lambda: len(window.model.rows) == 3)
        row = _names(window).index("nota.txt")
        window.current_view().setCurrentIndex(window.model.index(row, 0))

        (downloads / "otra.txt").write_text("x", encoding="utf-8")
        _wait(application, lambda: len(window.model.rows) == 4)

        assert [e.name for e in window.selected()] == ["nota.txt"]
    finally:
        window.close()


def test_delete_undo_and_trash(application, downloads, tmp_path, monkeypatch) -> None:
    from ig_orchestrator.media_viewer.ui.trash_dialog import TrashDialog

    for file in downloads.rglob("*.*"):
        os.utime(file, (time.time() - 60,) * 2)  # a fresh file is treated as still downloading
    before = _snapshot(downloads)
    window = ViewerWindow(downloads, tmp_path / "ui.ini")
    asked: list[str] = []
    monkeypatch.setattr(window, "ask", lambda text: asked.append(text) or True)
    try:
        window.show()
        _wait(application, lambda: len(window.model.rows) == 3)
        row = _names(window).index("3701122334455667788.jpg")
        window.current_view().setCurrentIndex(window.model.index(row, 0))
        assert window.delete_button.isEnabled()

        window.delete_selected()
        assert asked == []  # a photo with media id goes straight to the trash
        assert "3701122334455667788.jpg" not in _names(window)
        assert len(window.selected()) == 1  # stands on the next element
        window.undo()
        _wait(application, lambda: len(window.model.rows) == 3)
        assert _snapshot(downloads) == before

        # from the large view it moves on to the next file
        window.activate(_names(window).index("3701122334455667788.jpg"))
        window.large.delete_current()
        _wait(application, lambda: not (downloads / "3701122334455667788.jpg").exists())
        assert window.large.entry is not None and window.large.entry.name == "nota.txt"
        window.large.close_view()

        # a folder asks first; the trash dialog restores it
        _wait(application, lambda: "cuenta" in _names(window))
        window.delete([next(e for e in window.model.rows if e.name == "cuenta")])
        assert len(asked) == 1 and not (downloads / "cuenta").exists()
        dialog = TrashDialog(window)
        assert dialog.list.topLevelItemCount() == 2
        dialog.list.selectAll()
        dialog.restore_selected()
        assert dialog.list.topLevelItemCount() == 0
        assert _snapshot(downloads) == before

        window.select_box.setChecked(True)
        assert window.delegate.checks
    finally:
        window.close()


def test_show_only_mixes_accounts_deletes_and_goes_back(application, downloads, tmp_path) -> None:
    (downloads / "otra" / "story").mkdir(parents=True)
    Image.new("RGB", (40, 80), "green").save(downloads / "otra" / "story" / "3701122334455668111.jpg")
    for path in downloads.rglob("*.jpg"):  # not «still downloading»
        os.utime(path, (time.time() - 60,) * 2)
    window = ViewerWindow(downloads, tmp_path / "ui.ini")
    try:
        window.show()
        _wait(application, lambda: len(window.model.rows) == 4)

        window.show_only("story")
        _wait(application, lambda: not window._listing and len(window.model.rows) == 2)
        assert sorted(e.origin for e in window.model.rows) == ["cuenta", "otra"]
        assert window.account_sort.isVisible()
        window.set_sort("origin")
        window.search.setText("otra")
        assert [e.origin for e in window.model.rows] == ["otra"]

        window.delete(window.model.rows)
        window.search.clear()
        _wait(application, lambda: not window._listing and [e.origin for e in window.model.rows] == ["cuenta"])
        window.undo()
        _wait(application, lambda: not window._listing and len(window.model.rows) == 2)

        window.go_up()
        assert not window.category and window.model.sort_field == "age"
        _wait(application, lambda: len(window.model.rows) == 4)
    finally:
        window.close()


def test_the_app_can_send_it_to_a_folder(application, downloads, tmp_path) -> None:
    from ig_orchestrator.media_viewer import launch

    requests = tmp_path / "open.txt"
    window = ViewerWindow(downloads, tmp_path / "ui.ini")
    try:
        window.show()
        window.listen(requests)
        window.activate(_row_of_first_file(application, window))
        launch.request_folder(requests, downloads / "cuenta")
        _wait(application, lambda: window.folder == downloads / "cuenta" and not requests.exists())
        assert window.pages.currentIndex() == 0
        launch.request_folder(requests, None)  # only come to the front
        _wait(application, lambda: not requests.exists())
        assert window.folder == downloads / "cuenta"
    finally:
        window.close()


def _row_of_first_file(application, window) -> int:
    _wait(application, lambda: any(not e.is_dir for e in window.model.rows))
    return next(i for i, e in enumerate(window.model.rows) if not e.is_dir)
