from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.job import JobOptions, plan_job, save_job_file
from ig_orchestrator.chrome_scan.result import (
    ResultError,
    build_draft,
    parse_result,
    plan_import,
    publication_key,
    save_owner_ids,
    shortcode_to_media_id,
)
from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.batches.manage import create_empty_draft_batch
from ig_orchestrator.gui.draft.service import save_batch_draft

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
ROOT = "G:\\4K Stogram"


def _folder(conn, path: str, parent: int | None, depth: int) -> int:
    cur = conn.execute(
        "INSERT INTO catalog_folders (parent_id, name, full_path, depth, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, 'x', 'x')",
        (parent, path.split("\\")[-1], path, depth),
    )
    return int(cur.lastrowid)


def _account(conn, name, folder, *, status="ENABLED", owner="", fav=0, state=None, ids=()):
    sid = conn.execute("SELECT id FROM catalog_account_statuses WHERE code = ?", (status,)).fetchone()[0]
    aid = conn.execute(
        "INSERT INTO catalog_accounts (username, instagram_user_id, folder_id, status_id, is_favorite,"
        " created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'x', 'x')",
        (name, owner, folder, sid, fav),
    ).lastrowid
    for kind, max_id, indexed in state or ():
        conn.execute(
            "INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
            " VALUES (?, ?, 1, ?, ?, 't')",
            (aid, kind, max_id, indexed),
        )
    for media_id in ids:
        conn.execute(
            "INSERT INTO media_index (account_id, kind, media_id, taken_at, owner_id, ext) VALUES (?, 0, ?, 0, 0, 0)",
            (aid, media_id),
        )
    return int(aid)


@pytest.fixture()
def db(tmp_path: Path):
    path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(path)
    conn = connect(path)
    root = _folder(conn, ROOT, None, 0)
    infl = _folder(conn, f"{ROOT}\\00.MODELS-INFLU", root, 1)
    sub = _folder(conn, f"{ROOT}\\00.MODELS-INFLU\\Ana", infl, 2)
    quarantine = _folder(conn, f"{ROOT}\\07.QUARANTINE", root, 1)
    other = _folder(conn, f"{ROOT}\\00.FAVORITES", root, 1)
    fresh = NOW.isoformat()
    old = (NOW - timedelta(days=10)).isoformat()
    ids = {
        "murbovision": _account(conn, "murbovision", infl, owner="11205704550",
                                state=[(0, 4043975787280418812, fresh), (1, 3934664848486412050, fresh)],
                                ids=[3633219519706980772, 4043975787280418812]),
        "reels_only": _account(conn, "reels_only", sub, state=[(1, 3934664848486412050, old)]),
        "nofiles": _account(conn, "nofiles", infl, state=[]),
        "inactive": _account(conn, "inactive", infl, status="INACTIVE", state=[(0, 5, fresh)]),
        "quar": _account(conn, "quar", quarantine, state=[(0, 5, fresh)]),
        "fav": _account(conn, "fav", other, fav=1, state=[(0, 77, fresh)]),
    }
    conn.commit()
    yield conn, ids, infl, other
    conn.close()


def test_cutoff_is_max_of_posts_and_reels_as_string(db):
    conn, ids, infl, _ = db
    plan = plan_job(conn, folder_ids=[infl], now=NOW)
    data = plan.to_dict()
    by_name = {a["username"]: a for a in data["accounts"]}
    assert by_name["murbovision"]["cutoff_media_id"] == "4043975787280418812"
    assert by_name["murbovision"]["owner_id"] == "11205704550"
    assert by_name["murbovision"]["path"] == "00.MODELS-INFLU\\murbovision"
    assert by_name["murbovision"]["index_age_days"] == 0
    assert by_name["reels_only"]["cutoff_media_id"] == "3934664848486412050"
    assert by_name["reels_only"]["owner_id"] == ""
    assert by_name["reels_only"]["index_age_days"] == 10
    assert data["schema"] == "ig-scan-job/1"
    json.dumps(data)


def test_exclusions_and_no_files(db):
    conn, _, infl, _ = db
    plan = plan_job(conn, folder_ids=[infl], now=NOW)
    names = [c.username for c in plan.candidates]
    assert names == ["murbovision", "reels_only"]  # tree order, recursive
    assert plan.skipped_no_files == ["nofiles"]
    assert [c.username for c in plan.stale] == ["reels_only"]


def test_quarantine_folder_and_inactive_never_enter(db):
    conn, ids, _, _ = db
    plan = plan_job(conn, account_ids=[ids["quar"], ids["inactive"], ids["murbovision"]], now=NOW)
    assert [c.username for c in plan.candidates] == ["murbovision"]


def test_favorites_and_cap(db):
    conn, ids, _, _ = db
    plan = plan_job(conn, favorites=True, now=NOW)
    assert [c.username for c in plan.candidates] == ["fav"]
    both = plan_job(conn, account_ids=[ids["murbovision"], ids["reels_only"]],
                    options=JobOptions(max_accounts=1), now=NOW)
    assert len(both.selected) == 1 and len(both.left_out) == 1
    assert len(both.to_dict()["accounts"]) == 1
    assert JobOptions(max_accounts=999).clamped().max_accounts == 50
    assert JobOptions(max_accounts=0).clamped().max_accounts == 1


def test_favorites_job_has_no_50_cap(db):
    """feat-gui-48: every favorite goes in; the cap is the favorite count, not 50."""

    conn, _, _, other = db
    for n in range(72):
        _account(conn, f"fav{n:02d}", other, fav=1, state=[(0, 1000 + n, NOW.isoformat())])
    _account(conn, "fav_nofiles", other, fav=1, state=[])
    _account(conn, "fav_off", other, fav=1, status="INACTIVE", state=[(0, 5, NOW.isoformat())])
    _account(conn, "not_fav", other, state=[(0, 6, NOW.isoformat())])
    conn.commit()
    plan = plan_job(conn, favorites=True, options=JobOptions(max_accounts=10), now=NOW)
    assert plan.source_kind == "favorites"
    assert len(plan.candidates) == 73  # "fav" of the fixture + 72
    assert plan.account_limit == 73 and plan.options.max_accounts == 73
    assert len(plan.selected) == 73 and plan.left_out == []
    assert plan.skipped_no_files == ["fav_nofiles"]
    data = plan.to_dict()
    assert len(data["accounts"]) == 73 and data["options"]["max_accounts"] == 73
    assert data["source"]["kind"] == "favorites"
    # The dialog clamps with the plan's limit: lowering works, going over the favorites does not.
    assert JobOptions(max_accounts=500).clamped(plan.account_limit).max_accounts == 73
    assert JobOptions(max_accounts=20).clamped(plan.account_limit).max_accounts == 20


def test_folder_job_keeps_the_50_cap(db):
    conn, _, _, other = db
    for n in range(60):
        _account(conn, f"acc{n:02d}", other, state=[(0, 1000 + n, NOW.isoformat())])
    conn.commit()
    plan = plan_job(conn, folder_ids=[other], options=JobOptions(max_accounts=999), now=NOW)
    assert plan.account_limit == 50 and plan.options.max_accounts == 50
    assert len(plan.selected) == 50 and len(plan.left_out) == 11  # 60 + "fav"


def test_recent_check_serialises_known_ids_and_job_file(db, tmp_path):
    conn, ids, _, _ = db
    plan = plan_job(conn, account_ids=[ids["murbovision"]], options=JobOptions(recent_check=24), now=NOW)
    data = plan.to_dict(conn)
    assert data["accounts"][0]["known_recent_ids"] == ["4043975787280418812", "3633219519706980772"]
    path, text = save_job_file(plan, conn, tmp_path / "chrome_jobs")
    assert path.name == f"{plan.job_id}.json" and json.loads(text)["job_id"] == plan.job_id
    assert JobOptions(recent_check=7).clamped().recent_check == 0


def test_shortcode_to_media_id():
    assert shortcode_to_media_id("DJryedPJmGk") == 3633219519706980772
    assert shortcode_to_media_id("DgfFo15IUf8") == 4043975787280418812
    with pytest.raises(ValueError):
        shortcode_to_media_id("a b")


def test_publication_key_folds_carousel_and_kinds():
    assert publication_key("https://www.instagram.com/p/DJryedPJmGk/?img_index=2") == (
        3633219519706980772, "https://www.instagram.com/p/DJryedPJmGk/")
    assert publication_key("https://instagram.com/user/reel/DgfFo15IUf8/")[1].endswith("/reel/DgfFo15IUf8/")
    assert publication_key("https://www.instagram.com/murbovision/") is None


def _result(job_id, accounts, aborted=None):
    return json.dumps({"schema": "ig-scan-result/1", "job_id": job_id, "aborted": aborted,
                       "started_at": "a", "finished_at": "b", "accounts": accounts})


def test_parse_result_validation(tmp_path):
    with pytest.raises(ResultError):
        parse_result("nope")
    with pytest.raises(ResultError):
        parse_result(json.dumps({"schema": "other"}))
    with pytest.raises(ResultError):  # job id as number-ish int
        parse_result(_result("j", [{"username": "a", "status": "OK", "owner_id_seen": 11205704550}]))
    with pytest.raises(ResultError):  # unknown job
        parse_result(_result("ghost", []), jobs_directory=tmp_path)
    (tmp_path / "j1.json").write_text("{}")
    assert parse_result(_result("j1", []), jobs_directory=tmp_path).job_id == "j1"
    with pytest.raises(ResultError):
        parse_result(_result("../x", []))


def test_import_plan_dedupes_disk_carousels_and_status(db):
    conn, _, _, _ = db
    scan = parse_result(_result("j", [
        {"username": "murbovision", "status": "OK", "owner_id_seen": "11205704550",
         "urls": ["https://www.instagram.com/p/DJryedPJmGk/",          # on disk -> dropped
                  "https://www.instagram.com/p/DXXXXXXXXXX/",
                  "https://www.instagram.com/p/DXXXXXXXXXX/?img_index=2",  # carousel -> folded
                  "https://www.instagram.com/reel/DYYYYYYYYYY/"],
         "gaps": ["https://www.instagram.com/p/DZZZZZZZZZZ/"],
         "stories": {"downloaded": 4, "skipped": 0, "dir": "murbovision/story"}},
        {"username": "reels_only", "status": "OK", "owner_id_seen": "999", "urls": []},
        {"username": "fav", "status": "OWNER_MISMATCH", "urls": []},
        {"username": "x", "status": "CUTOFF_NOT_REACHED", "urls": ["https://www.instagram.com/p/DXXXXXXXXXX/"]},
    ], aborted="429"))
    plan = plan_import(conn, scan, job_usernames=["murbovision", "reels_only", "fav", "x", "later"])
    first = plan.accounts[0]
    assert first.urls == [
        "https://www.instagram.com/p/DXXXXXXXXXX/",
        "https://www.instagram.com/reel/DYYYYYYYYYY/",
        "https://www.instagram.com/p/DZZZZZZZZZZ/",
    ]
    assert first.already_on_disk == 1
    assert first.recovered == ["https://www.instagram.com/p/DZZZZZZZZZZ/"]
    assert first.owner_to_save == ""  # catalog already has it
    assert plan.accounts[1].owner_to_save == "999"
    assert [a.result.username for a in plan.rejected] == ["fav", "x"]
    assert plan.stories_downloaded == 4
    assert plan.pending == ["later"] and plan.scan.aborted == "429"
    assert plan.total_urls == 3


def test_apply_creates_saved_batch_with_stories_off_and_merges_repeats(db):
    conn, _, _, _ = db
    scan = parse_result(_result("j", [
        {"username": "murbovision", "status": "OK", "urls": ["https://www.instagram.com/p/DXXXXXXXXXX/"]},
        {"username": "Murbovision", "status": "OK",
         "urls": ["https://www.instagram.com/p/DXXXXXXXXXX/", "https://www.instagram.com/p/DYYYYYYYYYY/"]},
        {"username": "reels_only", "status": "OK", "owner_id_seen": "999", "urls": []},
    ]))
    plan = plan_import(conn, scan)
    draft = build_draft(plan, "Chrome_test", "2026-12-09")
    assert [a.username for a in draft.accounts] == ["murbovision"]
    assert draft.accounts[0].urls == [
        "https://www.instagram.com/p/DXXXXXXXXXX/", "https://www.instagram.com/p/DYYYYYYYYYY/"]
    assert not any(a.download_stories for a in draft.accounts)
    batch_id = create_empty_draft_batch(conn, "Chrome_test")
    save_batch_draft(draft, conn, batch_id=batch_id)
    row = conn.execute(
        "SELECT COUNT(*), SUM(download_stories) FROM batch_accounts WHERE batch_id = ?", (batch_id,)
    ).fetchone()
    assert row[0] == 1 and not row[1]
    assert save_owner_ids(conn, plan) == 1
    assert conn.execute(
        "SELECT instagram_user_id FROM catalog_accounts WHERE username = 'reels_only'"
    ).fetchone()[0] == "999"


def test_suggest_batch_name_and_load_job(tmp_path):
    from ig_orchestrator.chrome_scan.result import load_job, suggest_batch_name

    job = {"created_at": "2026-12-09T15:30:00", "source": {"kind": "folder", "path": "00.MODELS-INFLU"}}
    assert suggest_batch_name(job, "j", set()) == "Chrome_2026-12-09_00.MODELS-INFLU"
    assert suggest_batch_name(job, "j", {"chrome_2026-12-09_00.models-influ"}).endswith("_2")
    assert suggest_batch_name({}, "20261209-1530-x", set()) == "Chrome_20261209"
    assert load_job(tmp_path, "nope") == {}
    (tmp_path / "j.json").write_text(json.dumps(job))
    assert load_job(tmp_path, "j") == job


def test_gap_already_on_disk_is_dropped_and_recent_check_preselected(db):
    conn, _, _, _ = db
    scan = parse_result(_result("j", [
        {"username": "murbovision", "status": "OK", "urls": [],
         "gaps": ["https://www.instagram.com/p/DJryedPJmGk/",       # on disk (older than the window)
                  "https://www.instagram.com/reel/DWWWWWWWWWW/"]},
    ]))
    first = plan_import(conn, scan).accounts[0]
    assert first.already_on_disk == 1
    assert first.urls == ["https://www.instagram.com/reel/DWWWWWWWWWW/"]
    assert first.recovered == first.urls


def _shortcode(media_id: int) -> str:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    code = ""
    for _ in range(11):
        code = alphabet[media_id % 64] + code
        media_id //= 64
    return code


def test_carousel_posts_whose_slides_are_on_disk_are_not_new(db):
    """Real case (batch 373): pinned carousels carry the slides' ids on disk, a few seconds below the post id."""

    conn, ids, _, _ = db
    account = ids["murbovision"]
    seconds = lambda n: (n * 1000) << 23  # noqa: E731
    pinned = [3522359332369187473, 3439167245257287001, 3393288724081616509]
    for post in pinned:
        for slide in (seconds(1) + 1, seconds(2) + 7):  # slides allocated 1-2 s before the post id
            conn.execute(
                "INSERT INTO media_index (account_id, kind, media_id, taken_at, owner_id, ext) VALUES (?, 0, ?, 0, 0, 0)",
                (account, post - slide),
            )
    story = 3391922854143196226
    conn.execute(  # a story right below a post must NOT hide it
        "INSERT INTO media_index (account_id, kind, media_id, taken_at, owner_id, ext) VALUES (?, 2, ?, 0, 0, 0)",
        (account, story - seconds(5)),
    )
    far_post = 3883217147812259699  # nothing within the window
    conn.execute(
        "INSERT INTO media_index (account_id, kind, media_id, taken_at, owner_id, ext) VALUES (?, 0, ?, 0, 0, 0)",
        (account, far_post - seconds(600)),
    )
    conn.commit()
    urls = [f"https://www.instagram.com/p/{_shortcode(i)}/" for i in (*pinned, story, far_post)]
    scan = parse_result(_result("j", [{"username": "murbovision", "status": "OK", "urls": urls}]))
    first = plan_import(conn, scan).accounts[0]
    assert first.already_on_disk == 3
    assert first.urls == urls[3:]  # the story-adjacent post and the far one are new


def test_posts_completed_in_a_previous_batch_are_not_new(db):
    """Real case (batch 398): pinned carousels whose slide ids are far below the post id came back every scan."""

    conn, _, _, _ = db
    done = 4042460621241374238
    pending = 4038915297838832914
    failed = 3924301892360343269
    urls = [f"https://www.instagram.com/p/{_shortcode(i)}/" for i in (done, pending, failed)]
    scan = parse_result(_result("j", [{"username": "murbovision", "status": "OK", "urls": urls}]))
    batch_id = create_empty_draft_batch(conn, "previous")
    save_batch_draft(build_draft(plan_import(conn, scan), "previous", "2026-12-01"), conn, batch_id=batch_id)
    for url, status in ((urls[0], "COMPLETED"), (urls[2], "FAILED_FINAL")):
        conn.execute(
            "UPDATE batch_urls SET url = ?, status_id = (SELECT id FROM batch_url_statuses WHERE code = ?)"
            " WHERE url = ?",
            (url.replace("/p/", "/reel/"), status, url),  # /p/ and /reel/ are the same post
        )
    conn.commit()
    first = plan_import(conn, scan).accounts[0]
    assert first.urls == urls[1:]  # only the completed one is left out
    assert first.already_on_disk == 1
    other = parse_result(_result("j", [{"username": "reels_only", "status": "OK", "urls": urls[:1]}]))
    assert plan_import(conn, other).accounts[0].urls == urls[:1]  # the history is per account


def test_on_disk_window_is_below_the_post_only():
    from ig_orchestrator.chrome_scan.result import on_disk

    post = 3522359332369187473
    below = post - ((60 * 1000) << 23)
    above = post + ((60 * 1000) << 23)
    assert on_disk(post, set(), [below])
    assert not on_disk(post, set(), [above])  # a later post does not make an older one "downloaded"
    assert not on_disk(post, set(), [post - ((400 * 1000) << 23)])
    assert on_disk(post, {post}, [])
