"""feat-uc2-36: media discarded in the viewer counts as present."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.feed import check_posts
from ig_orchestrator.chrome_scan.job import JobOptions, plan_job
from ig_orchestrator.chrome_scan.result import parse_result, plan_import, publication_key
from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.db.discarded import Discard, DiscardedRepository
from ig_orchestrator.gui.batches.manage import create_empty_draft_batch
from ig_orchestrator.gui.draft.models import AccountDraft, BatchDraft
from ig_orchestrator.gui.draft.service import save_batch_draft
from ig_orchestrator.media_viewer.arrivals import sweep_accounts, trash_arrivals
from ig_orchestrator.media_viewer.trash import TrashService

POST_URL = "https://www.instagram.com/p/DVrVbqHDT_Gd25OuRolNqzR9IJ4QSvS70Dim4Y0/"
POST_ID = publication_key(POST_URL)[0]
INDEX_MAX = 3_000_000_000_000_000_000


@pytest.fixture()
def env(tmp_path: Path):
    path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(path)
    conn = connect(path)
    folder = conn.execute(
        "INSERT INTO catalog_folders (parent_id, name, full_path, depth, created_at, updated_at)"
        " VALUES (NULL, '4K Stogram', 'G:\\4K Stogram', 0, 'x', 'x')").lastrowid
    sid = conn.execute("SELECT id FROM catalog_account_statuses WHERE code = 'ENABLED'").fetchone()[0]
    account = conn.execute(
        "INSERT INTO catalog_accounts (username, instagram_user_id, folder_id, status_id, is_favorite,"
        " created_at, updated_at) VALUES ('ana', '', ?, ?, 0, 'x', 'x')", (folder, sid)).lastrowid
    conn.execute(
        "INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
        " VALUES (?, 0, 1, ?, '2026-12-11T00:00:00+00:00', 't')", (account, INDEX_MAX))
    conn.commit()
    root = tmp_path / "DW" / "Telegram_Desktop"
    root.mkdir(parents=True)
    yield conn, folder, root
    conn.close()


def discard(conn, media_id: int, kind: str = "post", username: str = "ana", ref: str = "op/1") -> None:
    DiscardedRepository(conn).add([Discard(username, kind, str(media_id), f"{media_id}.jpg", ref)])


def job_account(conn, folder) -> dict:
    return plan_job(conn, folder_ids=[folder], options=JobOptions(recent_check=24)).to_dict(conn)["accounts"][0]


def scan(urls, files=None):
    account = {"username": "ana", "status": "OK", "urls": urls}
    if files:
        account["private_downloads"] = {"downloaded": [{"url": urls[0], "files": files}], "failed": []}
    return parse_result(json.dumps({"schema": "ig-scan-result/1", "job_id": "j", "accounts": [account]}))


def add_url(conn, url: str) -> None:
    batch = create_empty_draft_batch(conn, "b1")
    draft = BatchDraft(batch_name="b1", default_start_now_date="2026-12-20")
    draft.accounts.append(AccountDraft(username="ana", download_stories=False, urls=[url]))
    save_batch_draft(draft, conn, settings=None, batch_id=batch)


def test_cutoff_and_known_ids_count_posts_and_reels_only(env) -> None:
    conn, folder, _ = env
    discard(conn, INDEX_MAX + 10)
    discard(conn, INDEX_MAX + 20, "story")
    account = job_account(conn, folder)
    assert account["cutoff_media_id"] == str(INDEX_MAX + 10)
    assert account["known_recent_ids"] == [str(INDEX_MAX + 10)]


def test_cutoff_never_passes_a_url_still_to_download(env) -> None:
    conn, folder, _ = env
    add_url(conn, POST_URL)
    discard(conn, POST_ID - 10_000_000_000_000)
    discard(conn, POST_ID + 1_000_000_000_000, ref="op/2")
    assert job_account(conn, folder)["cutoff_media_id"] == str(POST_ID - 10_000_000_000_000)


def test_import_and_feed_treat_it_as_present(env) -> None:
    conn, _, _ = env
    assert plan_import(conn, scan([POST_URL])).total_urls == 1
    discard(conn, POST_ID - 5)  # a slide of the carousel
    item = plan_import(conn, scan([POST_URL])).accounts[0]
    assert (item.urls, item.already_on_disk) == ([], 1)
    post = {"shortcode": "DVrVbqHDT_G", "username": "ana"}
    assert check_posts(conn, [post])[0]["state"] == "downloaded"


def test_partly_discarded_chrome_carousel_keeps_the_rest(env) -> None:
    conn, _, _ = env
    discard(conn, POST_ID - 5)
    files = [f"ana/{POST_ID - 5}.jpg", f"ana/{POST_ID - 4}.jpg"]
    item = plan_import(conn, scan([POST_URL], files)).accounts[0]
    assert item.chrome_files == {item.urls[0]: [files[1]]}
    discard(conn, POST_ID - 4, ref="op/2")
    assert plan_import(conn, scan([POST_URL], files)).total_urls == 0


def test_arrivals_go_to_the_trash_and_restore_forgets_every_copy(env) -> None:
    conn, _, root = env
    media = str(POST_ID)
    discard(conn, POST_ID, ref="old/1")
    story = root / "ana" / "story" / f"{media}.mp4"
    other = root / "ana" / f"{POST_ID + 1}.jpg"
    for path in (story, other):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")  # just written: the guard for half downloads must not apply

    assert sweep_accounts(conn, ["ana", "nobody"], root) == [story]
    assert other.exists() and not story.exists()
    origins = [r[0] for r in conn.execute("SELECT origin FROM media_discarded ORDER BY id")]
    assert origins == ["downloads", "arrived"]

    service = TrashService(root, discards=DiscardedRepository(conn))
    service.restore([service.items()[0].ref])
    assert story.exists()
    assert not DiscardedRepository(conn).is_discarded(media)
    assert trash_arrivals(conn, [story], root) == []


def test_database_without_the_table_is_left_alone(tmp_path: Path) -> None:
    import sqlite3

    conn = sqlite3.connect(":memory:")
    photo = tmp_path / f"{POST_ID}.jpg"
    photo.write_bytes(b"x")
    assert trash_arrivals(conn, [photo], tmp_path) == []
    assert conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0] == 0
