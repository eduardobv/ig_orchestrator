"""feat-uc2-39: duplicates by media id and by size and extension. Temporary folders only."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from ig_orchestrator.media_viewer.collect import Unit, collect, collect_units
from ig_orchestrator.media_viewer.duplicates import MEDIA_ID, SIZE, Finder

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


def test_window_shows_the_groups_and_deletes_nothing(tmp_path) -> None:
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
        window.grid.selectAll()
        window.delete_selected()
        assert not window.delete_button.isEnabled()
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
