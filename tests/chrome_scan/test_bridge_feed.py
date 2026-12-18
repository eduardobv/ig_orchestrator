from __future__ import annotations

import http.client
import json
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.bridge import (
    EVENT_PROGRESS,
    EVENT_RESULT,
    MAX_CHECK_POSTS,
    ScanBridge,
)
from ig_orchestrator.chrome_scan.feed import FEED_JOB_SCHEMA, FEED_RESULT_SCHEMA, database_checker
from ig_orchestrator.db import connect, init_gui_database

JOB = {"schema": FEED_JOB_SCHEMA, "job_id": "20261218-1200-feed", "limits": {}, "known_accounts": ["ana"]}
RESULT = {
    "schema": FEED_RESULT_SCHEMA,
    "job_id": JOB["job_id"],
    "aborted": None,
    "stopped_by": "limits",
    "stories": [],
    "posts": [],
    "new_accounts": [],
}
CODE = "DgfFo15IUf8"


def call(bridge, method, path, body=None, token="auto"):
    conn = http.client.HTTPConnection("127.0.0.1", bridge.port, timeout=5)
    head = {"Content-Type": "application/json"}
    if token == "auto":
        head["X-Token"] = bridge.token
    elif token:
        head["X-Token"] = token
    conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=head)
    response = conn.getresponse()
    data = response.read()
    conn.close()
    return response.status, (json.loads(data) if data else {})


@pytest.fixture
def seen():
    return []


@pytest.fixture
def bridge(seen):
    def checker(posts):
        seen.append(posts)
        return [{"shortcode": p["shortcode"], "state": "pending"} for p in posts]

    server = ScanBridge(JOB, checker=checker).start()
    yield server
    server.stop()


def test_feed_job_needs_a_checker():
    with pytest.raises(ValueError, match="checker"):
        ScanBridge(JOB)


def test_check_answers_and_cleans_the_posts(bridge, seen):
    body = {"job_id": JOB["job_id"], "posts": [{"shortcode": CODE, "username": "ana", "evil": "x"}, {"shortcode": 5}]}
    status, data = call(bridge, "POST", "/check", body)
    assert status == 200
    assert data == {"results": [{"shortcode": CODE, "state": "pending"}, {"shortcode": "5", "state": "pending"}]}
    assert seen == [[{"shortcode": CODE, "username": "ana"}, {"shortcode": "5", "username": ""}]]


def test_check_requires_token_job_id_and_a_valid_list(bridge, seen):
    assert call(bridge, "POST", "/check", {"job_id": JOB["job_id"], "posts": []}, token="nope")[0] == 401
    assert call(bridge, "POST", "/check", {"job_id": "other", "posts": []})[0] == 400
    assert call(bridge, "POST", "/check", {"job_id": JOB["job_id"]})[0] == 400
    assert call(bridge, "POST", "/check", {"job_id": JOB["job_id"], "posts": ["x"]})[0] == 400
    too_many = [{"shortcode": CODE, "username": "ana"}] * (MAX_CHECK_POSTS + 1)
    assert call(bridge, "POST", "/check", {"job_id": JOB["job_id"], "posts": too_many})[0] == 400
    assert seen == []


def test_check_failure_is_500_without_details():
    def boom(_posts):
        raise RuntimeError("secret path C:\\data")

    server = ScanBridge(JOB, checker=boom).start()
    try:
        status, data = call(server, "POST", "/check", {"job_id": JOB["job_id"], "posts": []})
    finally:
        server.stop()
    assert (status, data) == (500, {"error": "check failed"})


def test_check_does_not_exist_for_a_scan_job():
    scan = {"schema": "ig-scan-job/1", "job_id": "j", "accounts": []}
    server = ScanBridge(scan).start()
    try:
        assert call(server, "POST", "/check", {"job_id": "j", "posts": []})[0] == 404
    finally:
        server.stop()


def test_feed_progress_and_result(bridge):
    assert call(bridge, "POST", "/progress", {"job_id": JOB["job_id"], "phase": "posts", "counters": {"posts": 2}})[0] == 200
    assert bridge.events.get_nowait().kind == EVENT_PROGRESS
    # a scan result (or a malformed feed result) is not accepted by a feed job
    assert call(bridge, "POST", "/result", {"job_id": JOB["job_id"], "schema": "ig-scan-result/1", "accounts": []})[0] == 400
    bad = {**RESULT, "posts": [{"shortcode": CODE, "media_id": 5, "username": "ana"}]}
    assert call(bridge, "POST", "/result", bad)[0] == 400
    assert bridge.events.empty()
    assert call(bridge, "POST", "/result", RESULT)[0] == 200
    event = bridge.events.get(timeout=2)
    assert event.kind == EVENT_RESULT and json.loads(event.raw)["stopped_by"] == "limits"
    assert bridge.finished


def test_database_checker_uses_its_own_connection(tmp_path: Path):
    path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(path)
    conn = connect(path)
    sid = conn.execute("SELECT id FROM catalog_account_statuses WHERE code = 'ENABLED'").fetchone()[0]
    conn.execute(
        "INSERT INTO catalog_accounts (username, status_id, created_at, updated_at) VALUES ('ana', ?, 'x', 'x')",
        (sid,),
    )
    conn.commit()
    conn.close()
    server = ScanBridge(JOB, checker=database_checker(path)).start()
    try:
        status, data = call(
            server,
            "POST",
            "/check",
            {"job_id": JOB["job_id"], "posts": [{"shortcode": CODE, "username": "ana"}, {"shortcode": CODE, "username": "zed"}]},
        )
    finally:
        server.stop()
    assert status == 200
    assert [r["state"] for r in data["results"]] == ["pending", "unknown_account"]
