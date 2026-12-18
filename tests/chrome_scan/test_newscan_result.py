"""feat-gui-67: ``ig-newscan-result/1`` (parse, typing, verification, store) and the bridge."""

from __future__ import annotations

import http.client
import json
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.bridge import EVENT_PROGRESS, EVENT_RESULT, ScanBridge
from ig_orchestrator.chrome_scan.feed import CandidateAccount
from ig_orchestrator.chrome_scan.newaccounts import (
    NEWSCAN_RESULT_SCHEMA,
    NewScanAccountResult,
    NewScanResultError,
    create_newscan_run,
    load_newscan_accounts,
    parse_newscan_account,
    parse_newscan_result,
    plan_from_candidates,
    record_newscan_account,
    record_newscan_result,
    save_newscan_job_file,
    verify_account,
)
from ig_orchestrator.db import connect, init_gui_database

A, B, C = "DgfFo15IUf8", "DJryedPJmGk", "DNAAAAAAAAA"  # newest, oldest, in between
OWNER = "971004016"


def raw_account(**extra) -> dict:
    base = {
        "username": "linadiaaa",
        "status": "OK",
        "owner_id": OWNER,
        "current_username": None,
        "first_post_date": "2014-06-26",
        "first_post_media_id": "3633219519706980772",
        "path": r"G:\4K Stogram\02.NEWS",
        "posts": [f"https://www.instagram.com/p/{A}/", f"https://www.instagram.com/p/{C}/"],
        "reels": [f"https://www.instagram.com/reel/{B}/"],
        "highlights": ["https://www.instagram.com/stories/highlights/17991234567890123/"],
        "private": False,
        "pages_scanned": 12,
        "notes": [],
    }
    base.update(extra)
    return base


def result_text(job_id: str, accounts: list[dict], aborted=None) -> str:
    return json.dumps({
        "schema": NEWSCAN_RESULT_SCHEMA, "job_id": job_id, "aborted": aborted,
        "started_at": "2026-12-18T10:00:00", "finished_at": "2026-12-18T10:05:00", "accounts": accounts,
    })


def cand(name: str) -> CandidateAccount:
    return CandidateAccount(name, "APPROVED", 1, False, "", "x", "x", "")


@pytest.fixture()
def conn(tmp_path):
    path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(path)
    connection = connect(path)
    yield connection
    connection.close()


def test_parse_valid_account_keeps_everything_as_strings() -> None:
    account = parse_newscan_account(raw_account())
    assert account.owner_id == OWNER and account.first_post_media_id == "3633219519706980772"
    assert account.posts == [f"https://www.instagram.com/p/{A}/", f"https://www.instagram.com/p/{C}/"]
    assert account.reels == [f"https://www.instagram.com/reel/{B}/"]
    assert account.url_count == 4 and account.status == "OK"


def test_ids_must_be_strings_and_numeric() -> None:
    with pytest.raises(NewScanResultError):
        parse_newscan_account(raw_account(owner_id=971004016))
    with pytest.raises(NewScanResultError):
        parse_newscan_account(raw_account(first_post_media_id="12ab"))


def test_unknown_status_and_bad_date_are_rejected() -> None:
    with pytest.raises(NewScanResultError):
        parse_newscan_account(raw_account(status="WEIRD"))
    with pytest.raises(NewScanResultError):
        parse_newscan_account(raw_account(first_post_date="26/06/2014"))
    with pytest.raises(NewScanResultError):
        parse_newscan_account(raw_account(first_post_date="2014-02-31"))
    with pytest.raises(NewScanResultError):
        parse_newscan_account({"status": "OK"})


def test_typing_reel_wins_and_no_duplicates() -> None:
    account = parse_newscan_account(raw_account(
        posts=[f"https://www.instagram.com/p/{A}/", f"https://www.instagram.com/p/{B}/", f"https://www.instagram.com/p/{A}/"],
        reels=[f"https://www.instagram.com/reel/{B}/", f"https://www.instagram.com/reel/{C}/"],
    ))
    assert account.posts == [f"https://www.instagram.com/p/{A}/"]
    assert account.reels == [f"https://www.instagram.com/reel/{B}/", f"https://www.instagram.com/reel/{C}/"]
    assert not set(u.rsplit("/", 2)[1] for u in account.posts) & set(u.rsplit("/", 2)[1] for u in account.reels)


def test_a_reel_link_in_the_posts_list_is_a_reel() -> None:
    account = parse_newscan_account(raw_account(posts=[f"https://www.instagram.com/reel/{A}/"], reels=[]))
    assert account.posts == [] and account.reels == [f"https://www.instagram.com/reel/{A}/"]


def test_urls_of_another_user_and_garbage_are_dropped_with_a_note() -> None:
    account = parse_newscan_account(raw_account(
        posts=[f"https://www.instagram.com/otra/p/{A}/", f"https://www.instagram.com/LinaDiaaa/p/{C}/",
               "https://www.instagram.com/explore/", "nada"],
        reels=[],
    ))
    assert account.posts == [f"https://www.instagram.com/p/{C}/"]  # own profile prefix (any case) is fine
    assert any("otro usuario" in n for n in account.notes) and any("no válida" in n for n in account.notes)


def test_long_codes_of_private_accounts_use_their_first_11_characters_as_key() -> None:
    long_code = A + "AAAAAAAAAAAAAAAA"
    account = parse_newscan_account(raw_account(posts=[f"https://www.instagram.com/p/{A}/", f"https://www.instagram.com/p/{long_code}/"], reels=[]))
    assert account.posts == [f"https://www.instagram.com/p/{long_code}/"]  # one URL, the long form kept


def test_highlights_are_normalised_and_unique() -> None:
    account = parse_newscan_account(raw_account(highlights=[
        "https://www.instagram.com/stories/highlights/17991234567890123/",
        "/stories/highlights/17991234567890123/?x=1", "/stories/highlights/18001234567890123/", "https://x/y",
    ]))
    assert account.highlights == [
        "https://www.instagram.com/stories/highlights/17991234567890123/",
        "https://www.instagram.com/stories/highlights/18001234567890123/",
    ]


def test_parse_result_needs_known_job_and_accounts_of_the_job(tmp_path: Path) -> None:
    plan = plan_from_candidates([cand("linadiaaa")])
    directory = tmp_path / "chrome_jobs"
    save_newscan_job_file(plan, directory)
    result = parse_newscan_result(result_text(plan.job_id, [raw_account()]), jobs_directory=directory)
    assert result.job_id == plan.job_id and result.aborted is None and len(result.accounts) == 1
    with pytest.raises(NewScanResultError):
        parse_newscan_result(result_text("otro-job", [raw_account()]), jobs_directory=directory)
    with pytest.raises(NewScanResultError):
        parse_newscan_result(result_text(plan.job_id, [raw_account(username="intrusa")]), jobs_directory=directory)
    with pytest.raises(NewScanResultError):
        parse_newscan_result(result_text("../x", []))
    with pytest.raises(NewScanResultError):
        parse_newscan_result('{"schema": "ig-scan-result/1", "job_id": "x", "accounts": []}')
    with pytest.raises(NewScanResultError):
        parse_newscan_result("no json")
    partial = parse_newscan_result(result_text(plan.job_id, [raw_account()], aborted="user_stop"))
    assert partial.aborted == "user_stop"


def test_verify_complete_account_has_no_problems() -> None:
    assert verify_account(parse_newscan_account(raw_account())) == []


def test_verify_lists_what_is_missing() -> None:
    def problems(**extra):
        return verify_account(parse_newscan_account(raw_account(**extra)))

    assert problems(status="CUTOFF_NOT_REACHED", first_post_date="", first_post_media_id="") == [
        "status:CUTOFF_NOT_REACHED", "first_post_date"]
    assert problems(owner_id="") == ["owner_id"]
    edited = parse_newscan_account(raw_account())
    edited.owner_id = "12 ab"  # typed by hand in the verification window
    assert verify_account(edited)[0].startswith("owner_id:")  # not a valid owner id
    assert problems(path="  ") == ["path"]
    assert problems(posts=[], reels=[], highlights=[]) == ["no_urls"]
    assert problems(private=True) == ["private"]
    assert problems(status="NOT_FOUND", owner_id="", first_post_date="", path="", posts=[], reels=[], highlights=[]) == [
        "status:NOT_FOUND", "owner_id", "first_post_date", "path", "no_urls"]


def test_store_roundtrip_and_replacement(conn) -> None:
    plan = plan_from_candidates([cand("linadiaaa"), cand("otra")])
    create_newscan_run(conn, plan)
    create_newscan_run(conn, plan)  # idempotent
    first = parse_newscan_account(raw_account())
    record_newscan_account(conn, plan.job_id, first)
    loaded = load_newscan_accounts(conn, plan.job_id)
    assert [a.to_dict() for a in loaded] == [first.to_dict()]
    again = parse_newscan_account(raw_account(owner_id="123456789"))
    record_newscan_account(conn, plan.job_id, again)  # re-scan replaces the row
    assert [a.owner_id for a in load_newscan_accounts(conn, plan.job_id)] == ["123456789"]
    result = parse_newscan_result(result_text(plan.job_id, [raw_account(), raw_account(username="otra", status="NOT_FOUND")], aborted="user_stop"))
    record_newscan_result(conn, result)
    assert [a.username for a in load_newscan_accounts(conn, plan.job_id)] == ["linadiaaa", "otra"]
    row = conn.execute("SELECT aborted, finished_at, accounts_planned FROM chrome_newscan_runs WHERE job_id = ?", (plan.job_id,)).fetchone()
    assert tuple(row) == ("user_stop", "2026-12-18T10:05:00", 2)
    count = conn.execute("SELECT posts, reels, highlights FROM chrome_newscan_accounts WHERE username = 'linadiaaa'").fetchone()
    assert tuple(count) == (2, 1, 1)


def test_store_progress_without_a_run_creates_it(conn) -> None:
    record_newscan_account(conn, "sin-run", parse_newscan_account(raw_account()))
    assert len(load_newscan_accounts(conn, "sin-run")) == 1


def test_account_dict_is_the_contract() -> None:
    account = NewScanAccountResult("a", "OK")
    assert set(account.to_dict()) == {
        "username", "status", "owner_id", "current_username", "first_post_date", "first_post_media_id", "path",
        "posts", "reels", "highlights", "private", "pages_scanned", "notes"}


# ------------------------------------------------------------------ bridge


def _call(bridge, method, path, body=None):
    http_conn = http.client.HTTPConnection("127.0.0.1", bridge.port, timeout=5)
    http_conn.request(method, path, body=json.dumps(body) if body is not None else None,
                      headers={"X-Token": bridge.token, "Content-Type": "application/json"})
    response = http_conn.getresponse()
    data = response.read()
    http_conn.close()
    return response.status, (json.loads(data) if data else {})


def test_bridge_serves_the_newscan_job_and_takes_progress_and_result() -> None:
    plan = plan_from_candidates([cand("linadiaaa")])
    bridge = ScanBridge(plan.to_dict()).start()
    try:
        assert not bridge.is_feed and bridge.is_newscan
        status, job = _call(bridge, "GET", "/job")
        assert status == 200 and job["schema"] == "ig-newscan-job/1"
        status, _ = _call(bridge, "POST", "/progress", {"job_id": plan.job_id, "account": raw_account()})
        assert status == 200
        seen = [bridge.events.get(timeout=2) for _ in range(2)]  # connected, progress
        assert seen[1].kind == EVENT_PROGRESS and seen[1].data["account"]["username"] == "linadiaaa"
        # a feed-style result or a scan result is refused for this job
        status, _ = _call(bridge, "POST", "/result", {"schema": "ig-scan-result/1", "job_id": plan.job_id, "accounts": []})
        assert status == 400
        status, _ = _call(bridge, "POST", "/check", {"job_id": plan.job_id, "posts": []})
        assert status == 404
        good = json.loads(result_text(plan.job_id, [raw_account()]))
        status, _ = _call(bridge, "POST", "/result", good)
        assert status == 200
        kinds = []
        while not bridge.events.empty():
            kinds.append(bridge.events.get_nowait().kind)
        assert EVENT_RESULT in kinds and bridge.finished
    finally:
        bridge.stop()


def test_bridge_still_refuses_unknown_job_schema() -> None:
    with pytest.raises(ValueError):
        ScanBridge({"schema": "ig-other/1", "job_id": "x"})
