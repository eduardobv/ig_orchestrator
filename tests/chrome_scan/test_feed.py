from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.feed import (
    already_by_account,
    FEED_JOB_SCHEMA,
    FEED_RESULT_SCHEMA,
    FeedError,
    FeedLimits,
    check_posts,
    controlled_usernames,
    parse_feed_result,
    plan_feed_job,
    save_candidates,
    save_feed_job_file,
    to_scan_result,
)
from ig_orchestrator.chrome_scan.job import JobOptions
from ig_orchestrator.chrome_scan.result import build_draft, parse_result, plan_import
from ig_orchestrator.db import connect, init_gui_database

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
ON_DISK = "DgfFo15IUf8"  # 4043975787280418812, on disk for ``ana``


def _code(media_id: int) -> str:
    chars = []
    for _ in range(11):
        media_id, rest = divmod(media_id, 64)
        chars.append(_ALPHABET[rest])
    return "".join(reversed(chars))


NEW_CODE = _code(4043975787280418812 + (1 << 44))  # a newer post of ``ana``


def _folder(conn, path, parent, depth):
    return conn.execute(
        "INSERT INTO catalog_folders (parent_id, name, full_path, depth, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, 'x', 'x')",
        (parent, path.split("\\")[-1], path, depth),
    ).lastrowid


def _account(conn, name, folder, status="ENABLED", ids=()):
    sid = conn.execute("SELECT id FROM catalog_account_statuses WHERE code = ?", (status,)).fetchone()[0]
    aid = conn.execute(
        "INSERT INTO catalog_accounts (username, folder_id, status_id, created_at, updated_at)"
        " VALUES (?, ?, ?, 'x', 'x')",
        (name, folder, sid),
    ).lastrowid
    for media_id in ids:
        conn.execute(
            "INSERT INTO media_index (account_id, kind, media_id, taken_at, owner_id, ext) VALUES (?, 0, ?, 0, 0, 0)",
            (aid, media_id),
        )
    return aid


@pytest.fixture()
def db(tmp_path: Path):
    path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(path)
    conn = connect(path)
    root = _folder(conn, "G:\\Lib", None, 0)
    models = _folder(conn, "G:\\Lib\\00.MODELS", root, 1)
    quarantine = _folder(conn, "G:\\Lib\\07.QUARANTINE", root, 1)
    _account(conn, "ana", models, ids=[4043975787280418812])
    _account(conn, "bea", models)  # controlled, nothing on disk
    _account(conn, "off", models, status="INACTIVE")
    _account(conn, "quar", quarantine)
    conn.commit()
    yield conn
    conn.close()


def test_controlled_usernames_follow_plan_job_rules(db):
    assert controlled_usernames(db) == ["ana", "bea"]


def test_job_contract(db, tmp_path):
    plan = plan_feed_job(
        db,
        FeedLimits(stories=999999, posts=15, new_accounts=-3, no_news_presses=0, max_steps=99999),
        JobOptions(speed_mode="fast"),
        now=NOW,
    )
    data = plan.to_dict()
    assert data["schema"] == FEED_JOB_SCHEMA
    assert data["job_id"].endswith("-feed")
    assert data["limits"] == {"stories": 500, "posts": 15, "new_accounts": 0}
    assert data["options"]["no_news_presses"] == 1
    assert data["options"]["max_steps"] == 2000
    assert data["options"]["skip_seen_stories"] is True
    assert data["options"]["speed_mode"] == "fast"
    assert data["known_accounts"] == ["ana", "bea"]
    path, text = save_feed_job_file(plan, tmp_path / "chrome_jobs")
    assert json.loads(text) == data and path.is_file()


def test_defaults_match_the_spike():
    limits = FeedLimits().clamped()
    assert (limits.no_news_presses, limits.max_steps, limits.wait_new_s) == (5, 200, 4)


def test_check_posts_states(db):
    save_candidates(
        db,
        parse_feed_result(json.dumps(_feed(new_accounts=[{"username": "known_cand"}]))),
        now=NOW,
    )
    answers = check_posts(
        db,
        [
            {"shortcode": ON_DISK, "username": "ana"},
            {"shortcode": NEW_CODE, "username": "ANA"},
            {"shortcode": NEW_CODE, "username": "bea"},
            {"shortcode": NEW_CODE, "username": "off"},
            {"shortcode": NEW_CODE, "username": "stranger"},
            {"shortcode": NEW_CODE, "username": "Known_Cand"},
            {"shortcode": "bad", "username": "ana"},
            {"shortcode": NEW_CODE, "username": "no spaces"},
        ],
    )
    assert [a["state"] for a in answers] == [
        "downloaded", "pending", "pending", "uncontrolled", "unknown_account", "unknown_account",
        "invalid", "invalid",
    ]
    assert answers[4]["candidate_known"] is False
    assert answers[5]["candidate_known"] is True


def test_check_posts_carousel_and_completed_batch(db):
    # A slide of the carousel is on disk 1 s below the post id: the post counts as downloaded.
    ana = db.execute("SELECT id FROM catalog_accounts WHERE username='ana'").fetchone()[0]
    post_id = 4043975787280418812 + (50_000 << 23)
    db.execute(
        "INSERT INTO media_index (account_id, kind, media_id, taken_at, owner_id, ext) VALUES (?, 0, ?, 0, 0, 0)",
        (ana, post_id - (1000 << 23)),
    )
    [answer] = check_posts(db, [{"shortcode": _code(post_id), "username": "ana"}])
    assert answer["state"] == "downloaded"
    [far] = check_posts(db, [{"shortcode": _code(post_id + (900_000 << 23)), "username": "ana"}])
    assert far["state"] == "pending"


def _feed(**extra):
    data = {
        "schema": FEED_RESULT_SCHEMA,
        "job_id": "20261218-1200-feed",
        "aborted": None,
        "stopped_by": "limits",
        "started_at": "2026-12-18T12:00:00",
        "finished_at": "2026-12-18T12:05:00",
        "steps": 12,
        "stories": [{"username": "ana", "downloaded": 3, "skipped": 1, "dir": "ana/story"}],
        "posts": [
            {"shortcode": NEW_CODE, "media_id": str(4043975787280418812 + (1 << 44)), "username": "ana"},
            {"shortcode": NEW_CODE, "media_id": str(4043975787280418812 + (1 << 44)), "username": "ana"},
        ],
        "new_accounts": [],
    }
    data.update(extra)
    return data


def test_parse_feed_result_validates():
    result = parse_feed_result(json.dumps(_feed()))
    assert len(result.posts) == 1  # duplicate shortcode folded
    assert result.stories[0].downloaded == 3 and result.steps == 12
    bad = _feed(posts=[{"shortcode": NEW_CODE, "media_id": 123, "username": "ana"}])
    with pytest.raises(FeedError, match="string"):
        parse_feed_result(json.dumps(bad))
    with pytest.raises(FeedError, match="Esquema"):
        parse_feed_result(json.dumps({**_feed(), "schema": "x"}))
    with pytest.raises(FeedError, match="username"):
        parse_feed_result(json.dumps(_feed(stories=[{"username": "a b"}])))
    with pytest.raises(FeedError, match="JSON"):
        parse_feed_result("{")


def test_to_scan_result_reuses_plan_import_and_draft(db):
    feed = parse_feed_result(
        json.dumps(
            _feed(
                stories=[
                    {"username": "ana", "downloaded": 2},
                    {"username": "bea", "downloaded": 1, "dir": "bea/story"},
                ],
                posts=[
                    {"shortcode": NEW_CODE, "media_id": str(4043975787280418812 + (1 << 44)), "username": "ana"},
                    {"shortcode": ON_DISK, "media_id": "4043975787280418812", "username": "ana"},
                ],
            )
        )
    )
    scan_dict = to_scan_result(feed)
    assert scan_dict["schema"] == "ig-scan-result/1"
    assert [a["username"] for a in scan_dict["accounts"]] == ["ana", "bea"]
    assert scan_dict["accounts"][0]["newest_media_id"] == str(4043975787280418812 + (1 << 44))
    scan = parse_result(json.dumps(scan_dict))
    plan = plan_import(db, scan)
    ana = next(a for a in plan.importable if a.result.username == "ana")
    assert ana.urls == [f"https://www.instagram.com/p/{NEW_CODE}/"]  # the on-disk one is dropped again
    assert ana.already_on_disk == 1
    assert plan.stories_downloaded == 3
    draft = build_draft(plan, "Feed_test", "2026-12-18")
    assert [a.username for a in draft.accounts] == ["ana"]  # bea has no URLs: not a batch row
    assert draft.accounts[0].download_stories is False


def test_already_downloaded_posts_are_reported_not_imported():
    feed = parse_feed_result(
        json.dumps(
            _feed(
                stories=[{"username": "ana", "downloaded": 2}],
                posts=[],
                already_downloaded=[
                    {"shortcode": ON_DISK, "username": "ana"},
                    {"shortcode": ON_DISK, "username": "ana"},  # duplicate folded
                    {"shortcode": NEW_CODE, "username": "bea"},
                ],
            )
        )
    )
    assert len(feed.already) == 2
    assert already_by_account(feed) == {"ana": ("ana", 1), "bea": ("bea", 1)}
    account = to_scan_result(feed)["accounts"][0]
    assert account["urls"] == [] and any("ya descargado" in n for n in account["notes"])


def test_to_scan_result_keeps_abort_reason():
    feed = parse_feed_result(json.dumps(_feed(aborted="user_stop", stopped_by="user_stop")))
    assert to_scan_result(feed)["aborted"] == "user_stop"


def test_save_candidates_p2_known_ones_never_change_state(db):
    first = parse_feed_result(
        json.dumps(
            _feed(
                new_accounts=[
                    {"username": "Nova", "example_shortcode": NEW_CODE, "follow": True, "posts_seen": 2},
                    {"username": "nova"},  # same account: folded
                    {"username": "otra"},
                ]
            )
        )
    )
    assert save_candidates(db, first, now=NOW) == ["Nova", "otra"]
    db.execute("UPDATE feed_candidate_accounts SET status='DISMISSED' WHERE username='nova'")
    again = parse_feed_result(
        json.dumps(_feed(new_accounts=[{"username": "NOVA", "example_shortcode": ON_DISK}, {"username": "tercera"}]))
    )
    assert save_candidates(db, again, now=NOW) == ["tercera"]
    row = db.execute(
        "SELECT status, times_seen, follow_seen, example_shortcode, example_url FROM feed_candidate_accounts"
        " WHERE username = 'nova'"
    ).fetchone()
    assert tuple(row) == ("DISMISSED", 3, 1, NEW_CODE, f"https://www.instagram.com/p/{NEW_CODE}/")
    assert db.execute("SELECT COUNT(*) FROM feed_candidate_accounts").fetchone()[0] == 3


def test_candidate_status_is_constrained(db):
    import sqlite3

    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO feed_candidate_accounts (username, status, first_seen_at, last_seen_at)"
            " VALUES ('x', 'WHAT', 'a', 'a')"
        )
