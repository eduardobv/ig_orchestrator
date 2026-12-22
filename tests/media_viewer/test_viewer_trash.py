from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path

import pytest

from ig_orchestrator.db.discarded import DiscardedRepository, ensure_discarded_schema
from ig_orchestrator.filesystem.run_lock import execution_mark, execution_running
from ig_orchestrator.media_viewer import trash as trash_module
from ig_orchestrator.media_viewer.files import Entry
from ig_orchestrator.media_viewer.trash import TrashService

PHOTO = "3512345678901234567.jpg"
VIDEO = "3512345678901234568_99.mp4"


def write(path: Path, data: bytes = b"x", age: int = 60) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    os.utime(path, (time.time() - age,) * 2)
    return path


@pytest.fixture
def env(tmp_path):
    root = tmp_path / "DW" / "Telegram_Desktop"
    root.mkdir(parents=True)
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE instances (name TEXT, is_local INTEGER)")
    connection.execute("INSERT INTO instances VALUES ('pc1', 1)")
    ensure_discarded_schema(connection)
    state = {"running": False}
    service = TrashService(root, discards=DiscardedRepository(connection), running=lambda: state["running"])
    return root, service, connection, state


def rows(connection):
    return connection.execute(
        "SELECT username, kind, media_id, origin, instance FROM media_discarded ORDER BY media_id"
    ).fetchall()


def test_delete_records_the_discard_prunes_and_restores(env):
    root, service, connection, _ = env
    photo = write(root / "ana" / PHOTO)
    video = write(root / "ana" / "reels" / VIDEO, b"yy")
    write(root / "ana" / "reels" / "Thumbs.db")

    result = service.delete([Entry(video)])
    assert not video.exists() and result.pruned == [root / "ana" / "reels"]
    result2 = service.delete([Entry(photo)])
    assert result2.pruned == [root / "ana"] and root.is_dir()
    assert rows(connection) == [
        ("ana", "post", "3512345678901234567", "downloads", "pc1"),
        ("ana", "reel", "3512345678901234568", "downloads", "pc1"),
    ]
    assert [(i.original, i.size) for i in service.items()] in (
        [(f"ana/{PHOTO}", 1), (f"ana/reels/{VIDEO}", 2)], [(f"ana/reels/{VIDEO}", 2), (f"ana/{PHOTO}", 1)])

    restored = service.restore(result.refs + result2.refs)
    assert photo.read_bytes() == b"x" and video.read_bytes() == b"yy"
    assert not restored.failed and rows(connection) == [] and service.items() == []


def test_restore_never_overwrites(env):
    root, service, _, _ = env
    photo = write(root / "ana" / PHOTO, b"old")
    refs = service.delete([Entry(photo)]).refs
    write(photo, b"new")
    result = service.restore(refs)
    assert photo.read_bytes() == b"new"
    assert result.restored[0].name == "3512345678901234567 (1).jpg"
    assert result.restored[0].read_bytes() == b"old"


def test_delete_folder_and_merge_on_restore(env):
    root, service, connection, _ = env
    write(root / "ana" / "story" / PHOTO)
    refs = service.delete([Entry(root / "ana", is_dir=True)]).refs
    assert not (root / "ana").exists() and rows(connection)[0][:2] == ("ana", "story")
    other = write(root / "ana" / "new.txt")
    service.restore(refs)
    assert other.exists() and (root / "ana" / "story" / PHOTO).exists()


def test_refuses_root_outside_and_recent_files(env, tmp_path):
    root, service, _, _ = env
    outside = write(tmp_path / "elsewhere" / PHOTO)
    recent = write(root / "ana" / VIDEO, age=0)
    result = service.delete([Entry(root, is_dir=True), Entry(outside), Entry(recent)])
    assert [reason for _, reason in result.skipped] == ["outside", "outside", "writing"]
    assert outside.exists() and recent.exists() and service.items() == []


def test_while_running_the_root_is_read_only_and_account_folders_stay(env):
    root, service, _, state = env
    loose = write(root / PHOTO)
    inside = write(root / "ana" / VIDEO)
    partial = write(root / "ben" / "clip.mp4.part")
    state["running"] = True
    result = service.delete([Entry(loose), Entry(inside), Entry(partial)])
    assert [reason for _, reason in result.skipped] == ["protected", "writing"]
    assert not inside.exists() and (root / "ana").is_dir()


def test_locked_file_is_reported_and_nothing_is_recorded(env, monkeypatch):
    root, service, connection, _ = env
    photo = write(root / "ana" / PHOTO)

    def busy(source, target):
        raise PermissionError("busy")

    monkeypatch.setattr(trash_module, "_move", busy)
    result = service.delete([Entry(photo)])
    assert result.skipped == [(PHOTO, "in_use")] and photo.exists()
    assert rows(connection) == [] and not list(service.trash.iterdir())


def test_empty_keeps_the_discard_and_foreign_folders(env):
    root, service, connection, _ = env
    service.delete([Entry(write(root / "ana" / PHOTO))])
    foreign = write(service.trash / "mine" / "keep.txt")
    assert service.empty() == 1
    assert service.items() == [] and foreign.exists() and len(rows(connection)) == 1


def test_warns_about_media_without_id(env):
    root, service, _, _ = env
    named = write(root / "ana" / "ana_20260101.jpg")
    write(root / "ana" / PHOTO)
    write(root / "ana" / "notes.txt")
    assert service.without_media_id([Entry(root / "ana", is_dir=True)]) == [named]


def test_execution_mark(tmp_path):
    folder = tmp_path / "marks"
    assert not execution_running(folder)
    with execution_mark(folder):
        assert execution_running(folder)
    assert not execution_running(folder) and not list(folder.glob("*.lock"))
    write(folder / "999999.lock")  # left by a dead process
    assert not execution_running(folder) and not list(folder.glob("*.lock"))
    with execution_mark(None):
        pass


def test_a_copy_that_stays_is_not_discarded(env):
    root, service, connection, _ = env
    photo = write(root / "ana" / PHOTO)
    copy = write(root / "ana" / "story" / "3512345678901234567 (1).jpg")
    write(root / "ben" / PHOTO)  # another account does not count

    service.delete([Entry(photo)])
    assert rows(connection) == []
    service.delete([Entry(copy)])  # the last one of this account
    assert [r[:3] for r in rows(connection)] == [("ana", "story", "3512345678901234567")]


def test_deleting_every_copy_at_once_and_arrivals_are_still_noted(env):
    root, service, connection, _ = env
    loose = write(root / PHOTO)
    other = write(root / "3512345678901234567 (1).jpg")
    service.delete([Entry(loose), Entry(other)])
    assert len(rows(connection)) == 2

    write(root / "ana" / VIDEO)
    service.delete([Entry(write(root / "ana" / "story" / VIDEO))], arrival=True)
    assert [r[3] for r in rows(connection)].count("arrived") == 1
