"""Discards travel from the main instance to a worker (feat-uc4-10)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.job import JobOptions, plan_job
from ig_orchestrator.db import Instance, InstanceRepository, connect, init_gui_database
from ig_orchestrator.db.discarded import Discard, DiscardedRepository
from ig_orchestrator.exchange import discard_sync as sync
from ig_orchestrator.media_viewer.arrivals import trash_arrivals
from ig_orchestrator.media_viewer.trash import TrashService

MEDIA = 3_512_345_678_901_234_567
OTHER = MEDIA + 10
INDEX_MAX = 3_000_000_000_000_000_000


def account(conn, username: str, owner: str = "", folder: int | None = None) -> int:
    status = conn.execute("SELECT id FROM catalog_account_statuses WHERE code = 'ENABLED'").fetchone()[0]
    return conn.execute(
        "INSERT INTO catalog_accounts (username, instagram_user_id, folder_id, status_id, created_at,"
        " updated_at) VALUES (?, ?, ?, ?, 'x', 'x')", (username, owner or None, folder, status)).lastrowid


def alias(conn, account_id: int, username: str) -> None:
    conn.execute("INSERT INTO account_usernames (catalog_account_id, username, reason, created_at)"
                 " VALUES (?, ?, 'RENAMED', 'x')", (account_id, username))


def instance(tmp_path: Path, name: str, local_name: str, role: str, share: Path):
    path = tmp_path / f"{name}.sqlite"
    init_gui_database(path)
    conn = connect(path)
    repo = InstanceRepository(conn)
    repo.save(Instance(None, local_name, role, True, exchange_local_path="" if role == "MAIN" else str(share)))
    if role == "MAIN":
        repo.save(Instance(None, "inst1", "WORKER", exchange_path=str(share)))
    return conn


@pytest.fixture()
def pair(tmp_path: Path):
    share = tmp_path / "shared"
    share.mkdir()
    pc1 = instance(tmp_path, "pc1", "pc1", "MAIN", share)
    inst1 = instance(tmp_path, "inst1", "inst1", "WORKER", share)
    downloads = tmp_path / "pc1_dw"
    work = tmp_path / "inst1_dw"
    downloads.mkdir()
    work.mkdir()
    yield pc1, inst1, share, downloads, work
    pc1.close()
    inst1.close()


def mark(conn, media: int = MEDIA, username: str = "ana", ref: str = "op/1", origin: str = "downloads") -> None:
    DiscardedRepository(conn).add([Discard(username, "post", str(media), f"{media}.jpg", ref, origin)])


def remote_rows(conn):
    return [tuple(r) for r in conn.execute(
        "SELECT username, media_id, origin, instance FROM media_discarded ORDER BY media_id, origin")]


def arrive(conn, work: Path, folder: str, media: int = MEDIA):
    target = work / folder / f"{media}.jpg" if folder else work / f"{media}.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"x")
    return trash_arrivals(conn, [target], work), target


def test_send_apply_twice_and_restore(pair) -> None:
    pc1, inst1, share, downloads, work = pair
    mark(pc1)
    mark(pc1, OTHER, ref="op/2")

    sent = sync.send_discards(pc1, downloads)
    assert (sent.count, sent.written, sent.errors) == (2, ["inst1"], [])
    assert [p.name for p in share.iterdir()] == ["discards_pc1.json"]

    first = sync.apply_discards(inst1)[0]
    assert (first.status, first.added, first.removed) == (sync.NEW, 2, 0)
    again = sync.apply_discards(inst1)[0]
    assert (again.status, again.added, again.removed) == (sync.SAME, 0, 0)
    assert remote_rows(inst1) == [("ana", str(MEDIA), "remote", "pc1"), ("ana", str(OTHER), "remote", "pc1")]
    moved, _ = arrive(inst1, work, "ana")
    assert moved  # and the arrival is noted
    assert len(remote_rows(inst1)) == 3

    DiscardedRepository(pc1).remove("op/1")  # restored on the main instance
    sync.send_discards(pc1, downloads)
    third = sync.apply_discards(inst1)[0]
    assert (third.added, third.removed) == (0, 1)
    assert remote_rows(inst1) == [("ana", str(OTHER), "remote", "pc1")]
    assert arrive(inst1, work, "ana")[0] == []


def test_older_or_broken_files_change_nothing(pair) -> None:
    pc1, inst1, share, downloads, _ = pair
    mark(pc1)
    sync.send_discards(pc1, downloads)
    sync.apply_discards(inst1)
    path = share / "discards_pc1.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**old, "generated_at": "2000-01-01T00:00:00+00:00", "discards": []}),
                    encoding="utf-8")
    assert sync.apply_discards(inst1)[0].status == sync.OLDER
    for broken in ("{", json.dumps({**old, "discards": [{"username": "ana", "media_id": "x"}]})):
        path.write_text(broken, encoding="utf-8")
        assert sync.apply_discards(inst1)[0].status == sync.INVALID
    path.unlink()
    assert sync.apply_discards(inst1) == []
    assert len(remote_rows(inst1)) == 1


def test_marks_of_media_still_here_are_not_sent(pair) -> None:
    pc1, _, _, downloads, _ = pair
    ana = account(pc1, "ana")
    alias(pc1, ana, "ana_old")
    mark(pc1)
    mark(pc1, OTHER, ref="op/2")
    (downloads / "ana_old").mkdir()
    (downloads / "ana_old" / f"{MEDIA}.jpg").write_bytes(b"x")
    pc1.execute("INSERT INTO media_index (account_id, kind, media_id, taken_at, owner_id, ext) VALUES (?, 0, ?, 0, 0, 0)", (ana, OTHER))

    snapshot = sync.build_snapshot(pc1, downloads)

    assert (snapshot.count, snapshot.present) == (0, 2)


def test_accounts_renamed_reused_or_unknown(pair) -> None:
    pc1, inst1, _, downloads, work = pair
    renamed = account(pc1, "new_name", "11")
    alias(pc1, renamed, "old_name")
    account(pc1, "taken", "22")
    account(pc1, "aliased")
    alias(pc1, pc1.execute("SELECT id FROM catalog_accounts WHERE username = 'aliased'").fetchone()[0], "before")
    account(inst1, "old_name", "11")  # not renamed there yet
    account(inst1, "taken", "99")  # another person has that name there
    account(inst1, "before")
    mark(pc1, MEDIA, "new_name")
    mark(pc1, OTHER, "taken", "op/2")
    mark(pc1, OTHER + 1, "aliased", "op/3")
    mark(pc1, OTHER + 2, "nobody", "op/4")
    sync.send_discards(pc1, downloads)

    item = sync.apply_discards(inst1)[0]

    assert item.unassigned == 1
    assert [r[0] for r in remote_rows(inst1)] == ["old_name", "", "before", "nobody"]
    assert inst1.execute("SELECT COUNT(*) FROM catalog_accounts").fetchone()[0] == 3


def test_a_received_mark_only_acts_in_the_folder_of_its_account(pair) -> None:
    pc1, inst1, _, downloads, work = pair
    ana = account(inst1, "ana")
    alias(inst1, ana, "ana_old")
    mark(pc1)
    sync.send_discards(pc1, downloads)
    sync.apply_discards(inst1)

    assert arrive(inst1, work, "ben")[0] == []
    assert arrive(inst1, work, "")[0] == []
    assert arrive(inst1, work, "ANA_OLD")[0]
    assert arrive(inst1, work, "ben", MEDIA)[0] == []  # the arrival noted above does not widen it
    trash = TrashService(work, discards=DiscardedRepository(inst1))
    assert trash.items()


def test_received_marks_never_move_the_cutoff(pair) -> None:
    pc1, inst1, _, downloads, _ = pair
    folder = inst1.execute(
        "INSERT INTO catalog_folders (parent_id, name, full_path, depth, created_at, updated_at)"
        " VALUES (NULL, '4K Stogram', 'G:\\4K Stogram', 0, 'x', 'x')").lastrowid
    ana = account(inst1, "ana", folder=folder)
    inst1.execute("INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
                  " VALUES (?, 0, 1, ?, '2026-12-11T00:00:00+00:00', 't')", (ana, INDEX_MAX))
    mark(pc1, origin="library")
    sync.send_discards(pc1, downloads)
    sync.apply_discards(inst1)
    mark(inst1, origin="arrived", ref="op/9")

    entry = plan_job(inst1, folder_ids=[folder], options=JobOptions(recent_check=24)).to_dict(inst1)["accounts"][0]

    assert entry["cutoff_media_id"] == str(INDEX_MAX)
    assert entry["known_recent_ids"] == [str(MEDIA)]


def test_who_can_send(pair) -> None:
    pc1, inst1, share, downloads, _ = pair
    with pytest.raises(sync.DiscardSyncError, match="not_main"):
        sync.send_discards(inst1, downloads)
    share.rmdir()
    result = sync.send_discards(pc1, downloads)
    assert not result.written and result.errors
    with pytest.raises(sync.DiscardSyncError, match="no_exchange"):
        sync.apply_discards(inst1)


def test_automatic_sends_only_changes_and_applies(pair) -> None:
    pc1, inst1, share, downloads, _ = pair
    mark(pc1)

    first = sync.auto_sync(pc1, downloads)
    assert first.sent.written == ["inst1"]
    path = share / "discards_pc1.json"
    written = path.read_text(encoding="utf-8")
    assert sync.auto_sync(pc1, downloads).sent.written == []  # nothing new
    assert path.read_text(encoding="utf-8") == written
    path.unlink()
    assert sync.auto_sync(pc1, downloads).sent.written == ["inst1"]  # the file was gone

    assert [(i.added, i.removed) for i in sync.auto_sync(inst1, None).applied] == [(1, 0)]
    assert sync.auto_sync(inst1, None).applied == []
    DiscardedRepository(pc1).remove("op/1")
    sync.auto_sync(pc1, downloads)
    assert [(i.added, i.removed) for i in sync.auto_sync(inst1, None, send=False).applied] == [(0, 1)]
    assert sync.auto_sync(pc1, downloads, send=False).sent is None


def test_automatic_never_raises(pair, tmp_path: Path) -> None:
    pc1, inst1, share, downloads, _ = pair
    share.rmdir()
    assert sync.auto_sync(pc1, downloads).sent.errors
    assert sync.auto_sync(inst1, None).applied == []
    inst1.execute("DELETE FROM instances")
    assert sync.auto_sync(inst1, None) == sync.AutoResult()
    old = sqlite3.connect(":memory:")
    assert sync.auto_sync(old, None) == sync.AutoResult()
