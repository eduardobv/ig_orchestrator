"""A worker tells the main instance what it downloaded (feat-uc4-15)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.result import AccountResult, ScanResult, plan_import
from ig_orchestrator.db import Instance, InstanceRepository, connect, init_gui_database
from ig_orchestrator.db.remote_downloaded import downloaded_elsewhere
from ig_orchestrator.exchange import downloaded

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
URL = "https://www.instagram.com/p/DJryedPJmGk/"
OTHER = "https://www.instagram.com/reel/DhHE8aou9xx/"


def _db(path: Path, instances: list[Instance]):
    init_gui_database(path)
    conn = connect(path)
    for instance in instances:
        InstanceRepository(conn).save(instance)
    status = conn.execute("SELECT id FROM catalog_account_statuses WHERE code = 'ENABLED'").fetchone()[0]
    conn.execute("INSERT INTO catalog_accounts (username, status_id, created_at, updated_at)"
                 " VALUES ('ana', ?, 'x', 'x')", (status,))
    conn.commit()
    return conn


def _completed(conn, url: str, when: datetime) -> None:
    def code(table: str, value: str) -> int:
        return conn.execute(f"SELECT id FROM {table} WHERE code = ?", (value,)).fetchone()[0]

    batch = conn.execute(
        "INSERT INTO batches (name, schema_version, status_id, start_date, created_at, updated_at)"
        " VALUES (?, '1.0', ?, 'x', 'x', 'x')", (url, code("batch_statuses", "COMPLETED"))).lastrowid
    row = conn.execute(
        "INSERT INTO batch_accounts (batch_id, catalog_account_id, download_stories, is_new_account,"
        " is_catalog_update, status_id, working_folder_rel, sort_order, priority, created_at, updated_at)"
        " VALUES (?, 1, 0, 0, 0, ?, 'x', 1, 0, 'x', 'x')",
        (batch, code("batch_account_statuses", "COMPLETED"))).lastrowid
    conn.execute(
        "INSERT INTO batch_urls (batch_account_id, url, publication_type_id, source_id, status_id, retries,"
        " non_retryable, finished_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 0, 0, ?, 'x', 'x')",
        (row, url, code("publication_types", "UNKNOWN"), code("url_sources", "INPUT_URL"),
         code("batch_url_statuses", "COMPLETED"), when.isoformat()))
    conn.commit()


@pytest.fixture()
def pair(tmp_path: Path):
    share = tmp_path / "share"
    share.mkdir()
    worker = _db(tmp_path / "w.sqlite", [Instance(None, "inst1", "WORKER", True, exchange_local_path=str(share))])
    main = _db(tmp_path / "m.sqlite", [Instance(None, "pc1", "MAIN", True),
                                       Instance(None, "inst1", "WORKER", False, exchange_path=str(share))])
    yield worker, main, share
    worker.close()
    main.close()


def _scan() -> ScanResult:
    return ScanResult("j", None, "", "", [AccountResult(username="ana", status="OK", urls=[URL, OTHER])])


def test_the_main_instance_leaves_out_what_the_worker_downloaded(pair) -> None:
    worker, main, _share = pair
    _completed(worker, URL, NOW)
    _completed(worker, OTHER, NOW - timedelta(days=downloaded.DAYS + 1))  # too old to be sent
    assert downloaded.send_downloaded(worker, now=NOW) == 1
    assert downloaded.send_downloaded(worker, now=NOW) is None  # nothing new

    assert downloaded.auto_downloaded(main) == (None, [("inst1", 1)])
    assert downloaded.auto_downloaded(main) == (None, [])  # same file
    account = plan_import(main, _scan()).accounts[0]
    assert account.urls == [OTHER] and account.elsewhere == 1
    everything = plan_import(main, _scan(), include_elsewhere=True).accounts[0]
    assert everything.urls == [URL, OTHER] and everything.elsewhere == 0


def test_what_chrome_downloaded_here_stays(pair) -> None:
    worker, main, _share = pair
    _completed(worker, URL, NOW)
    downloaded.send_downloaded(worker, now=NOW)
    downloaded.apply_downloaded(main)
    media_id = next(iter(downloaded_elsewhere(main, "ANA")))
    scan = _scan()
    scan.accounts[0].private_downloaded = {URL: [f"ana/{media_id}.jpg"]}
    account = plan_import(main, scan).accounts[0]
    assert URL in account.urls and account.elsewhere == 0


def test_a_newer_list_replaces_and_a_broken_one_changes_nothing(pair) -> None:
    worker, main, share = pair
    _completed(worker, URL, NOW)
    downloaded.send_downloaded(worker, now=NOW)
    downloaded.apply_downloaded(main)
    path = share / "downloaded_inst1.json"
    path.write_text("{broken", encoding="utf-8")
    assert downloaded.apply_downloaded(main) == [] and downloaded_elsewhere(main, "ana")
    data = {"format": downloaded.FORMAT, "format_version": "1", "source": "inst1",
            "generated_at": (NOW + timedelta(hours=1)).isoformat(), "accounts": {}}
    path.write_text(json.dumps(data), encoding="utf-8")
    assert downloaded.apply_downloaded(main) == [("inst1", 0)] and not downloaded_elsewhere(main, "ana")


def test_only_the_right_role_acts(pair) -> None:
    worker, main, share = pair
    assert downloaded.send_downloaded(main) is None
    assert downloaded.apply_downloaded(worker) == []
    assert not list(share.iterdir())
