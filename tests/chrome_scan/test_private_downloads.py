"""feat-gui-51: posts/reels of private accounts downloaded by Chrome during the scan."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.job import JobOptions, plan_job
from ig_orchestrator.chrome_scan.private_downloads import (
    chrome_downloaded_job_ids,
    record_chrome_downloads,
)
from ig_orchestrator.chrome_scan.result import build_draft, parse_result, plan_import, publication_key
from ig_orchestrator.chrome_scan.store import _account_json
from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.batches.manage import create_empty_draft_batch
from ig_orchestrator.gui.draft.service import save_batch_draft
from ig_orchestrator.library.account_card import set_account_private

ROOT = "G:\\4K Stogram"
NEW_POST = "https://www.instagram.com/p/DVrVbqHDT_Gd25OuRolNqzR9IJ4QSvS70Dim4Y0/"  # 3849264566136291270
NEW_REEL = "https://www.instagram.com/reel/DVrVbqHDT_Hd25OuRolNqzR9IJ4QSvS70Dim4Y1/"
FAILED_POST = "https://www.instagram.com/p/DVrVbqHDT_Id25OuRolNqzR9IJ4QSvS70Dim4Y2/"
CUTOFF = 3_000_000_000_000_000_000


@pytest.fixture()
def env(tmp_path: Path):
    path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(path)
    conn = connect(path)
    root = conn.execute(
        "INSERT INTO catalog_folders (parent_id, name, full_path, depth, created_at, updated_at)"
        " VALUES (NULL, '4K Stogram', ?, 0, 'x', 'x')", (ROOT,)).lastrowid
    folder = conn.execute(
        "INSERT INTO catalog_folders (parent_id, name, full_path, depth, created_at, updated_at)"
        " VALUES (?, '00.MODELS-IG', ?, 1, 'x', 'x')", (root, f"{ROOT}\\00.MODELS-IG")).lastrowid
    sid = conn.execute("SELECT id FROM catalog_account_statuses WHERE code = 'ENABLED'").fetchone()[0]
    for name in ("irene_fit14", "publica"):
        aid = conn.execute(
            "INSERT INTO catalog_accounts (username, instagram_user_id, folder_id, status_id, is_favorite,"
            " created_at, updated_at) VALUES (?, '', ?, ?, 0, 'x', 'x')", (name, folder, sid)).lastrowid
        conn.execute(
            "INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
            " VALUES (?, 0, 1, ?, '2026-12-11T00:00:00+00:00', 't')", (aid, CUTOFF))
    conn.commit()
    set_account_private(conn, "irene_fit14", True)
    working = tmp_path / "Telegram_Desktop"
    yield conn, folder, working


def _scan(files_post=("irene_fit14/3849264566136291270.jpg",)):
    return parse_result(json.dumps({
        "schema": "ig-scan-result/1", "job_id": "j", "accounts": [{
            "username": "irene_fit14", "status": "OK", "urls": [NEW_POST, NEW_REEL, FAILED_POST],
            "private_downloads": {
                "downloaded": [
                    {"url": NEW_POST, "files": list(files_post)},
                    {"url": NEW_REEL, "files": ["irene_fit14/reels/3849264566136291271.mp4"]},
                ],
                "failed": [{"url": FAILED_POST, "error": "HTTP 404"}],
            },
        }],
    }))


def _write(working: Path, *relative: str) -> None:
    for rel in relative:
        target = working.joinpath(*rel.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"media")


def test_job_marks_private_accounts(env) -> None:
    conn, folder, _ = env
    job = plan_job(conn, folder_ids=[folder], options=JobOptions()).to_dict(conn)
    assert {a["username"]: a["private"] for a in job["accounts"]} == {"irene_fit14": True, "publica": False}


def test_long_private_codes_decode_to_the_real_media_id() -> None:
    media_id, canonical = publication_key(NEW_POST + "?img_index=1")
    assert media_id == 3849264566136291270 and canonical == NEW_POST


def test_parse_keeps_safe_files_and_turns_suspicious_ones_into_failed() -> None:
    account = _scan(files_post=("../evil/1.jpg",)).accounts[0]
    assert NEW_POST in account.private_failed and FAILED_POST in account.private_failed
    assert list(account.private_downloaded) == [NEW_REEL]
    # saved scans keep the field (feat-gui-50 stores the entry and re-parses it)
    again = parse_result(json.dumps({"schema": "ig-scan-result/1", "job_id": "j",
                                     "accounts": [_account_json(_scan().accounts[0])]})).accounts[0]
    assert again.private_downloaded == _scan().accounts[0].private_downloaded
    assert again.private_failed == [FAILED_POST]


def test_downloaded_urls_enter_the_batch_completed_with_their_files(env) -> None:
    conn, _, working = env
    _write(working, "irene_fit14/3849264566136291270.jpg", "irene_fit14/reels/3849264566136291271.mp4")
    plan = plan_import(conn, _scan())
    item = plan.importable[0]
    assert item.urls == [NEW_POST, NEW_REEL, FAILED_POST]  # all go to the batch…
    assert set(item.chrome_files) == {NEW_POST, NEW_REEL} and plan.chrome_downloaded == 2
    batch_id = create_empty_draft_batch(conn, "Chrome_priv")
    save_batch_draft(build_draft(plan, "Chrome_priv", "2026-12-11"), conn, batch_id=batch_id)

    outcome = record_chrome_downloads(conn, batch_id, plan, working)

    assert outcome.completed == 2 and outcome.missing == []
    rows = conn.execute(
        "SELECT j.id, j.url, j.status FROM url_jobs j JOIN accounts a ON a.id = j.account_id"
        " WHERE a.batch_id = ? ORDER BY j.id", (batch_id,)).fetchall()
    status = {r[1]: r[2] for r in rows}
    assert status == {NEW_POST: "COMPLETED", NEW_REEL: "COMPLETED", FAILED_POST: "PENDING"}  # …only the failed one runs
    files = conn.execute(
        "SELECT df.working_relative_path, s.code FROM downloaded_files df"
        " JOIN downloaded_file_statuses s ON s.id = df.status_id ORDER BY df.id").fetchall()
    paths = [Path(r[0]).as_posix() for r in files]
    assert paths[0].endswith("irene_fit14/3849264566136291270.jpg")
    assert paths[1].endswith("irene_fit14/reels/3849264566136291271.mp4")
    assert {r[1] for r in files} == {"CLASSIFIED"}  # the v2 lookup folds post/reel/story
    assert chrome_downloaded_job_ids(conn, [r[0] for r in rows]) == {rows[0][0], rows[1][0]}
    # idempotent: recording again changes nothing
    assert record_chrome_downloads(conn, batch_id, plan, working).completed == 0


def test_files_not_on_disk_leave_the_url_pending(env) -> None:
    conn, _, working = env
    _write(working, "irene_fit14/reels/3849264566136291271.mp4")  # the post file is missing
    plan = plan_import(conn, _scan())
    batch_id = create_empty_draft_batch(conn, "Chrome_priv2")
    save_batch_draft(build_draft(plan, "Chrome_priv2", "2026-12-11"), conn, batch_id=batch_id)

    outcome = record_chrome_downloads(conn, batch_id, plan, working)

    assert outcome.completed == 1 and outcome.missing == [NEW_POST]
    assert record_chrome_downloads(conn, batch_id, plan, None).missing == [NEW_POST, NEW_REEL]
