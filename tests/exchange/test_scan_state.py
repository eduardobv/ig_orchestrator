"""What the main instance knows about each account travels to a worker (feat-uc4-12)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.result import shortcode_to_media_id
from ig_orchestrator.db import Instance, InstanceRepository, connect, init_gui_database
from ig_orchestrator.db.discarded import Discard, DiscardedRepository
from ig_orchestrator.exchange import scan_state as state
from ig_orchestrator.gui.exchange.scan_state_dialog import describe_scan_state, run_scan_state
from ig_orchestrator.gui.i18n import load_language

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)


def media(day: int, month: int = 12) -> int:
    millis = int(datetime(2026, month, day, 10, 0, tzinfo=timezone.utc).timestamp() * 1000)
    return (millis - 1314220021721) << 23


INDEXED = media(1, 10)
DOWNLOADED = media(2, 10)
OLD_STORY = media(1)
NEW_STORY = media(22)
NEW_STORY_DOWNLOADED = media(21)
CODE = "DAbcdEfghij"


def account(conn, username: str, owner: str = "", status: str = "ENABLED", folder: int | None = None) -> int:
    status_id = conn.execute("SELECT id FROM catalog_account_statuses WHERE code = ?", (status,)).fetchone()[0]
    return conn.execute(
        "INSERT INTO catalog_accounts (username, instagram_user_id, folder_id, status_id, created_at,"
        " updated_at) VALUES (?, ?, ?, ?, 'x', 'x')", (username, owner or None, folder, status_id)).lastrowid


def index(conn, account_id: int, media_id: int, kind: int = 0) -> None:
    conn.execute(
        "INSERT INTO media_index (account_id, kind, media_id, taken_at, owner_id, ext, suffix)"
        " VALUES (?, ?, ?, 0, 1, 0, '')", (account_id, kind, media_id))
    if kind in (0, 1):
        conn.execute(
            "INSERT OR REPLACE INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
            " VALUES (?, ?, 1, ?, ?, 'scanner')", (account_id, kind, media_id, NOW.isoformat()))


def completed_url(conn, account_id: int, url: str) -> None:
    def lookup(table: str, code: str) -> int:
        return conn.execute(f"SELECT id FROM {table} WHERE code = ?", (code,)).fetchone()[0]

    batch = conn.execute(
        "INSERT INTO batches (name, schema_version, status_id, start_date, created_at, updated_at)"
        " VALUES ('b', '1.0', ?, 'x', 'x', 'x')", (lookup("batch_statuses", "COMPLETED"),)).lastrowid
    row = conn.execute(
        "INSERT INTO batch_accounts (batch_id, catalog_account_id, download_stories, is_new_account,"
        " is_catalog_update, status_id, working_folder_rel, sort_order, priority, created_at, updated_at)"
        " VALUES (?, ?, 0, 0, 0, ?, 'x', 1, 0, 'x', 'x')",
        (batch, account_id, lookup("batch_account_statuses", "COMPLETED"))).lastrowid
    conn.execute(
        "INSERT INTO batch_urls (batch_account_id, url, publication_type_id, source_id, status_id, retries,"
        " non_retryable, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 0, 0, 'x', 'x')",
        (row, url, lookup("publication_types", "UNKNOWN"), lookup("url_sources", "INPUT_URL"),
         lookup("batch_url_statuses", "COMPLETED")))


@pytest.fixture()
def pair(tmp_path: Path):
    share = tmp_path / "shared"
    share.mkdir()
    connections = []
    for name, role in (("pc1", "MAIN"), ("inst1", "WORKER")):
        path = tmp_path / f"{name}.sqlite"
        init_gui_database(path)
        conn = connect(path)
        repo = InstanceRepository(conn)
        repo.save(Instance(None, name, role, True, exchange_local_path="" if role == "MAIN" else str(share)))
        if role == "MAIN":
            repo.save(Instance(None, "inst1", "WORKER", exchange_path=str(share)))
        connections.append(conn)
    downloads = tmp_path / "dw"
    downloads.mkdir()
    yield *connections, share, downloads
    for conn in connections:
        conn.close()


def fill_main(pc1, downloads: Path) -> None:
    ana = account(pc1, "ana", "111")
    index(pc1, ana, INDEXED)
    index(pc1, ana, OLD_STORY, kind=2)
    index(pc1, ana, NEW_STORY, kind=2)
    completed_url(pc1, ana, f"https://www.instagram.com/p/{CODE}/")
    for folder, media_id in (("ana", DOWNLOADED), ("ana/story", NEW_STORY_DOWNLOADED)):
        target = downloads / folder / f"{media_id}.jpg"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"x")
    account(pc1, "gone", status="DELETED")
    pc1.commit()


def test_snapshot_gathers_index_downloads_and_completed_urls(pair) -> None:
    pc1, _inst1, _share, downloads = pair
    fill_main(pc1, downloads)

    entries = state.build_snapshot(pc1, downloads, now=NOW)["accounts"]

    assert [e["username"] for e in entries] == ["ana"]
    entry = entries[0]
    assert entry["owner_id"] == "111"
    assert entry["cutoff"] == str(INDEXED)  # what is only in the download folder does not move it
    assert entry["known_ids"] == [str(DOWNLOADED), str(INDEXED)]
    assert entry["done_ids"] == [str(shortcode_to_media_id(CODE))]
    assert entry["story_ids"] == [str(NEW_STORY), str(NEW_STORY_DOWNLOADED)]  # the old one expired


def test_cutoff_follows_local_discards_and_an_account_without_files_has_none(pair) -> None:
    pc1, *_ = pair
    ana = account(pc1, "ana")
    account(pc1, "new")
    index(pc1, ana, INDEXED)
    DiscardedRepository(pc1).add([Discard("ana", "post", str(DOWNLOADED), "a.jpg", "op/1")])

    entries = {e["username"]: e for e in state.build_snapshot(pc1, None)["accounts"]}

    assert entries["ana"]["cutoff"] == str(DOWNLOADED)
    assert entries["new"]["cutoff"] is None


def test_worker_replaces_what_it_had_and_never_touches_index_or_catalog(pair) -> None:
    pc1, inst1, share, downloads = pair
    fill_main(pc1, downloads)
    account(pc1, "bea", "222")
    pc1.commit()
    account(inst1, "ana_old_name", "111")  # same person, found by Instagram id
    inst1.commit()

    sent = state.send_scan_state(pc1, downloads)
    assert (sent.count, sent.written, sent.errors) == (2, ["inst1"], [])
    assert [p.name for p in share.iterdir()] == ["scan_state_pc1.json"]

    first = state.apply_scan_state(inst1)[0]
    assert (first.status, first.accounts, first.known, first.indexed) == (state.NEW, 2, 1, 0)
    assert state.apply_scan_state(inst1)[0].status == state.SAME
    stored = inst1.execute("SELECT username, owner_id, payload FROM remote_scan_state ORDER BY username").fetchall()
    assert [(r[0], r[1]) for r in stored] == [("ana", "111"), ("bea", "222")]
    assert json.loads(stored[0][2])["cutoff"] == str(INDEXED)
    assert inst1.execute("SELECT COUNT(*) FROM media_index").fetchone()[0] == 0
    assert inst1.execute("SELECT COUNT(*) FROM catalog_accounts").fetchone()[0] == 1

    pc1.execute("UPDATE catalog_accounts SET status_id = (SELECT id FROM catalog_account_statuses"
                " WHERE code = 'DELETED') WHERE username = 'bea'")
    pc1.commit()
    state.send_scan_state(pc1, downloads)
    assert state.apply_scan_state(inst1)[0].status == state.NEW
    assert [r[0] for r in inst1.execute("SELECT username FROM remote_scan_state")] == ["ana"]


def test_older_broken_or_missing_file_changes_nothing(pair) -> None:
    pc1, inst1, share, downloads = pair
    fill_main(pc1, downloads)
    state.send_scan_state(pc1, downloads)
    state.apply_scan_state(inst1)
    path = share / "scan_state_pc1.json"

    data = json.loads(path.read_text(encoding="utf-8"))
    data.update(generated_at="2000-01-01T00:00:00+00:00", accounts=[])
    path.write_text(json.dumps(data), encoding="utf-8")
    assert state.apply_scan_state(inst1)[0].status == state.OLDER
    path.write_text("{", encoding="utf-8")
    assert state.apply_scan_state(inst1)[0].status == state.INVALID
    data["generated_at"] = "2999-01-01T00:00:00+00:00"
    data["accounts"] = [{"username": "ana", "cutoff": 5}]  # ids must be strings
    path.write_text(json.dumps(data), encoding="utf-8")
    assert state.apply_scan_state(inst1)[0].status == state.INVALID
    path.unlink()
    assert state.apply_scan_state(inst1) == []
    assert inst1.execute("SELECT COUNT(*) FROM remote_scan_state").fetchone()[0] == 1


def test_automatic_only_writes_when_something_changed(pair) -> None:
    pc1, inst1, _share, downloads = pair
    fill_main(pc1, downloads)

    assert state.auto_scan_state(pc1, downloads).sent.written == ["inst1"]
    assert state.auto_scan_state(pc1, downloads).sent.written == []
    assert [i.source for i in state.auto_scan_state(inst1, None).applied] == ["pc1"]
    assert state.auto_scan_state(inst1, None).applied == []


def test_window_texts_and_actions(pair) -> None:
    load_language("es")
    pc1, inst1, _share, downloads = pair
    fill_main(pc1, downloads)

    lines, action = describe_scan_state(pc1, downloads)
    assert action == "send" and "Cuentas que se enviarían: 1" in lines
    assert run_scan_state(pc1, downloads, action) == ["Estado de escaneo de 1 cuentas enviado a: inst1"]
    lines, action = describe_scan_state(inst1, downloads)
    assert action == "apply" and "    Sin aplicar." in lines
    assert run_scan_state(inst1, downloads, action)[0].startswith("Estado de escaneo recibido de pc1: 1")
    assert describe_scan_state(inst1, downloads)[1] == ""
