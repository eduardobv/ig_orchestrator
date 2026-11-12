import os

from ig_orchestrator.library.last_media import KIND_POST, KIND_REEL, find_last_media


def _touch(path, mtime=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * 10)
    if mtime is not None:
        os.utime(path, (mtime, mtime))


def test_post_picks_newest_name_stamp_not_mtime(tmp_path):
    _touch(tmp_path / "2024-01-02 10.00.00 111_9.jpg", mtime=9_000_000_000)
    _touch(tmp_path / "2024-03-05 08.30.15 222_9.mp4", mtime=1_000_000_000)
    _touch(tmp_path / "reels" / "2025-01-01 00.00.00 333_9.mp4")
    found = find_last_media(tmp_path, KIND_POST)
    assert found.path.name == "2024-03-05 08.30.15 222_9.mp4"
    assert found.is_video and found.from_name and found.size == 10
    assert found.taken_at.strftime("%Y-%m-%d %H:%M:%S") == "2024-03-05 08:30:15"


def test_reel_reads_reels_subfolder(tmp_path):
    _touch(tmp_path / "2024-03-05 08.30.15 222_9.jpg")
    _touch(tmp_path / "reels" / "2025-01-01 00.00.00 333_9.mp4")
    assert find_last_media(tmp_path, KIND_REEL).path.name == "2025-01-01 00.00.00 333_9.mp4"


def test_falls_back_to_newest_mtime_when_no_name_matches(tmp_path):
    _touch(tmp_path / "old.jpg", mtime=1_000_000_000)
    _touch(tmp_path / "new.mp4", mtime=1_500_000_000)
    _touch(tmp_path / "notes.txt", mtime=1_900_000_000)
    found = find_last_media(tmp_path, KIND_POST)
    assert found.path.name == "new.mp4" and not found.from_name


def test_named_files_win_over_unnamed(tmp_path):
    _touch(tmp_path / "recent.jpg", mtime=1_900_000_000)
    _touch(tmp_path / "2020-01-01 00.00.00 1_2.jpg", mtime=1_000_000_000)
    assert find_last_media(tmp_path, KIND_POST).path.name.startswith("2020-01-01")


def test_none_when_empty_or_missing(tmp_path):
    assert find_last_media(tmp_path, KIND_REEL) is None
    assert find_last_media(tmp_path / "nope", KIND_POST) is None


def test_app_class_exposes_preview_action():
    from ig_orchestrator.gui.shell.app import InstagramOrchestratorApp

    assert callable(getattr(InstagramOrchestratorApp, "_catalog_preview", None))


def test_list_media_orders_by_name_stamp_oldest_first(tmp_path):
    _touch(tmp_path / "2024-03-05 08.30.15 222_9.jpg")
    _touch(tmp_path / "2023-12-31 23.59.59 100_9.mp4")
    _touch(tmp_path / "2024-03-05 08.30.15 223_9.jpg")  # same second: media id breaks the tie
    _touch(tmp_path / "loose.jpg")  # no stamp: not part of the navigation
    from ig_orchestrator.library.last_media import list_media

    names = [item.path.name for item in list_media(tmp_path, KIND_POST)]
    assert names == [
        "2023-12-31 23.59.59 100_9.mp4",
        "2024-03-05 08.30.15 222_9.jpg",
        "2024-03-05 08.30.15 223_9.jpg",
    ]
    assert find_last_media(tmp_path, KIND_POST).path.name == names[-1]


def test_list_media_unnamed_ordered_by_mtime(tmp_path):
    _touch(tmp_path / "b.jpg", mtime=1_500_000_000)
    _touch(tmp_path / "a.jpg", mtime=1_000_000_000)
    from ig_orchestrator.library.last_media import list_media

    assert [i.path.name for i in list_media(tmp_path, KIND_POST)] == ["a.jpg", "b.jpg"]
    assert list_media(tmp_path / "nope", KIND_POST) == []
