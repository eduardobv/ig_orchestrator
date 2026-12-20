from __future__ import annotations

import os
from pathlib import Path

from ig_orchestrator.media_viewer import launch, texts
from ig_orchestrator.media_viewer.files import Entry, list_folder, media_id_of
from ig_orchestrator.media_viewer.tree import build_tree
from ig_orchestrator.media_viewer.view import (
    filter_entries,
    human_duration,
    human_size,
    sort_entries,
)

MEDIA_ID = "3701122334455667788"


def _file(path: Path, size: int = 1) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return path


def test_media_id_from_download_and_library_names() -> None:
    assert media_id_of(f"{MEDIA_ID}.jpg") == MEDIA_ID
    assert media_id_of("2026-03-04 18.22.10 3588123_1234.jpg") == "3588123"
    assert media_id_of("foto.jpg") == ""


def test_listing_skips_system_leftovers(tmp_path) -> None:
    for name in ("Thumbs.db", "desktop.ini", ".DS_Store", "._a.jpg", "a.jpg"):
        _file(tmp_path / name)

    assert [e.name for e in list_folder(tmp_path)] == ["a.jpg"]


def test_listing_a_missing_folder_is_empty(tmp_path) -> None:
    assert list_folder(tmp_path / "no") == []


def test_together_merges_media_subfolders_with_origin(tmp_path) -> None:
    _file(tmp_path / "post.jpg")
    _file(tmp_path / "reels" / "reel.mp4")
    _file(tmp_path / "story" / "story.jpg")
    _file(tmp_path / "extra" / "other.jpg")

    merged = {e.name: e.origin for e in list_folder(tmp_path, together=True)}

    assert merged == {"post.jpg": "raíz", "extra": "raíz", "reel.mp4": "reels", "story.jpg": "story"}


def test_together_without_subfolders_has_no_origin(tmp_path) -> None:
    _file(tmp_path / "post.jpg")

    assert [e.origin for e in list_folder(tmp_path, together=True)] == [""]


def test_signature_changes_while_a_download_grows(tmp_path) -> None:
    path = _file(tmp_path / "a.mp4", 10)
    first = list_folder(tmp_path)[0].signature
    _file(path, 20)

    assert list_folder(tmp_path)[0].signature != first


def test_filter_keeps_folders_and_matches_name_or_origin() -> None:
    entries = [
        Entry(Path("cuenta"), is_dir=True),
        Entry(Path("uno.jpg"), origin="story"),
        Entry(Path("dos.mp4")),
    ]

    assert [e.name for e in filter_entries(entries, "video")] == ["cuenta", "dos.mp4"]
    assert [e.name for e in filter_entries(entries, text="STOR")] == ["uno.jpg"]


def test_sort_puts_folders_first_and_uses_the_date_in_the_name() -> None:
    entries = [
        Entry(Path("2024-01-01 10.00.00 1_2.jpg"), size=5, mtime=9e9),
        Entry(Path("2025-01-01 10.00.00 3_4.jpg"), size=1, mtime=0),
        Entry(Path("z"), is_dir=True),
    ]

    by_age = [e.name[:4] for e in sort_entries(entries, "age", descending=True)]
    by_size = [e.name[:4] for e in sort_entries(entries, "size", descending=False)]

    assert by_age == ["z", "2025", "2024"]
    assert by_size == ["z", "2025", "2024"]


def test_age_falls_back_from_media_id_to_file_date() -> None:
    assert Entry(Path(f"{MEDIA_ID}.jpg"), mtime=5).age > 1.7e9
    assert Entry(Path("foto.jpg"), mtime=5).age == 5


def test_human_formats() -> None:
    assert human_size(900) == "900 B"
    assert human_size(2048) == "2 KB"
    assert human_size(3 * 1024 * 1024) == "3,0 MB"
    assert human_duration(65_000) == "1:05"
    assert human_duration(None) == ""


def test_tree_counts_elements_without_leftovers(tmp_path) -> None:
    _file(tmp_path / "cuenta" / "reels" / "a.mp4")
    _file(tmp_path / "cuenta" / "b.jpg")
    _file(tmp_path / "cuenta" / "Thumbs.db")

    root = build_tree(tmp_path, "Descargas")

    account = root.children[0]
    assert (root.label, root.count, account.label, account.count) == ("Descargas", 1, "cuenta", 2)
    assert [(c.label, c.count) for c in account.children] == [("reels", 1)]


def test_viewer_texts_exist_in_both_languages() -> None:
    texts.load("en")
    assert texts.t("viewer.downloads") == "Downloads"
    texts.load("es")
    assert texts.t("viewer.status.items", count=3) == "3 elementos"


def test_launch_runs_the_viewer_module_with_its_log(tmp_path, monkeypatch) -> None:
    calls = {}
    monkeypatch.setattr(launch.subprocess, "Popen",
                        lambda command, **options: calls.update(command=command, **options))

    launch.launch(tmp_path, tmp_path / "ui.ini", "es", tmp_path / "logs" / "viewer.log",
                  tmp_path / "gui.sqlite")

    assert calls["command"][1:3] == ["-m", "ig_orchestrator.media_viewer"]
    assert str(tmp_path) in calls["command"]
    assert calls["env"]["PYTHONPATH"].split(os.pathsep)[0].endswith("src")
    assert (tmp_path / "logs" / "viewer.log").exists()


def test_missing_dependencies_are_reported(monkeypatch) -> None:
    monkeypatch.setattr(launch, "find_spec", lambda name: None if name == "PySide6" else object())

    assert launch.missing_dependencies() == ["PySide6"]
