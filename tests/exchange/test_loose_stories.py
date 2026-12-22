"""Stories that no batch carries travel to the main instance too (feat-uc4-14)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ig_orchestrator.db import Instance, InstanceRepository
from ig_orchestrator.exchange import loose_stories
from ig_orchestrator.exchange.manifest import read_package
from ig_orchestrator.exchange.publish import publish_batches
from ig_orchestrator.exchange.result_import import import_package

from test_publish_import import NOW, add_batch, code_id, make_db, write_files


@pytest.fixture()
def worker(tmp_path: Path):
    conn = make_db(tmp_path / "inst1.sqlite")
    InstanceRepository(conn).save(Instance(None, "inst1", "WORKER", True))
    work, share = tmp_path / "dw", tmp_path / "shared"
    work.mkdir()
    share.mkdir()
    for name in ("ana", "bea"):
        conn.execute("INSERT INTO catalog_accounts (username, status_id, created_at, updated_at)"
                     " VALUES (?, ?, ?, ?)", (name, code_id(conn, "catalog_account_statuses", "ENABLED"), NOW, NOW))
    conn.commit()
    yield conn, work, share
    conn.close()


def settle(work: Path) -> None:
    for path in work.rglob("*"):
        if path.is_file():
            os.utime(path, (1_000_000, 1_000_000))


def publish(conn, work: Path, share: Path, ids: list[int] = [], mode: str = "MOVE"):
    return publish_batches(conn, ids, work, share, instance="inst1", mode=mode)


def test_stories_alone_make_a_package_the_main_instance_imports(worker, tmp_path: Path) -> None:
    conn, work, share = worker
    write_files(work, {"ana": {"story/1.jpg": b"a", "story/2.mp4": b"b", "3.jpg": b"post", "story/x.crdownload": b"c"},
                       "not_an_account": {"story/4.jpg": b"d"}})
    settle(work)

    result = publish(conn, work, share)

    assert (result.ok, result.accounts, result.loose_accounts, result.files) == (True, 1, 1, 2)
    assert sorted(p.relative_to(work).as_posix() for p in work.rglob("*") if p.is_file()) == [
        "ana/3.jpg", "ana/story/x.crdownload", "not_an_account/story/4.jpg"]
    package = read_package(result.path)
    assert (package.problem, package.batch_names, package.accounts, package.loose_stories) == ("", [], 1, 1)

    main = make_db(tmp_path / "pc1.sqlite")
    dest = tmp_path / "pc1_dw"
    dest.mkdir()
    imported = import_package(main, package, dest)
    assert imported.ok and imported.batch_ids == [] and imported.files == 2
    assert sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()) == [
        "ana/story/1.jpg", "ana/story/2.mp4"]
    assert import_package(main, read_package(result.path), dest).skipped_duplicate
    main.close()


def test_a_batch_publication_takes_the_other_stories_with_it(worker) -> None:
    conn, work, share = worker
    batch = add_batch(conn, "b1", "COMPLETED", {"ana": [("https://www.instagram.com/p/AAA/", "POST", "COMPLETED", None, 0)]})
    write_files(work, {"ana": {"1.jpg": b"a", "story/2.jpg": b"b"}, "bea": {"story/3.jpg": b"c"}})
    settle(work)

    result = publish(conn, work, share, [batch])

    assert (result.ok, result.accounts, result.loose_accounts, result.files) == (True, 2, 1, 3)
    package = read_package(result.path)
    assert (package.accounts, package.loose_stories) == (2, 1)


def test_what_is_left_alone(worker) -> None:
    conn, work, share = worker
    write_files(work, {"ana": {"story/1.jpg": b"a"}, "bea": {"story/2.jpg": b"b"}})
    # ana's stories belong to a batch that still downloads them; bea's file is being written
    add_batch(conn, "running", "IMPORTED", {"ana": []})
    os.utime(work / "ana" / "story" / "1.jpg", (1_000_000, 1_000_000))

    assert loose_stories.find_loose_stories(conn, work) == []
    assert not publish(conn, work, share).ok

    settle(work)
    assert [i.username for i in loose_stories.find_loose_stories(conn, work)] == ["bea"]
    conn.execute("UPDATE instances SET role = 'MAIN'")
    assert loose_stories.find_loose_stories(conn, work) == []  # MAIN reviews in that folder


def test_copy_mode_does_not_send_the_same_story_twice(worker) -> None:
    conn, work, share = worker
    write_files(work, {"ana": {"story/1.jpg": b"a"}})
    settle(work)
    assert publish(conn, work, share, mode="COPY").files == 1
    assert (work / "ana" / "story" / "1.jpg").is_file()
    assert loose_stories.find_loose_stories(conn, work) == []

    write_files(work, {"ana": {"story/2.jpg": b"b"}})
    settle(work)
    assert publish(conn, work, share, mode="COPY").files == 1

    (work / "ana" / "story" / "1.jpg").unlink()
    write_files(work, {"ana": {"story/3.jpg": b"c"}})
    settle(work)
    publish(conn, work, share, mode="COPY")
    assert loose_stories.copied_paths(conn) == {"ana/story/2.jpg", "ana/story/3.jpg"}
