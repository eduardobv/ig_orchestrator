from __future__ import annotations

import http.client
import json
import queue

import pytest

from ig_orchestrator.chrome_scan.bridge import (
    EVENT_CONNECTED,
    EVENT_EXPIRED,
    EVENT_PROGRESS,
    EVENT_RESULT,
    EVENT_STOPPED,
    ScanBridge,
)

JOB = {
    "schema": "ig-scan-job/1",
    "job_id": "20261209-1530-test",
    "accounts": [{"username": "a", "cutoff_media_id": "4043975787280418812"}],
}
RESULT = {"schema": "ig-scan-result/1", "job_id": JOB["job_id"], "aborted": None, "accounts": []}


@pytest.fixture
def bridge():
    server = ScanBridge(JOB, max_body=2048).start()
    yield server
    server.stop()


def call(bridge, method, path, body=None, token="auto", raw=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", bridge.port, timeout=5)
    head = dict(headers or {})
    if token == "auto":
        head["X-Token"] = bridge.token
    elif token:
        head["X-Token"] = token
    payload = raw if raw is not None else (json.dumps(body) if body is not None else None)
    if payload is not None:
        head["Content-Type"] = "application/json"
    conn.request(method, path, body=payload, headers=head)
    response = conn.getresponse()
    data = response.read()
    conn.close()
    return response.status, (json.loads(data) if data else {})


def test_binds_loopback_only_and_link_code(bridge):
    assert bridge._server.server_address[0] == "127.0.0.1"
    assert bridge.port > 0
    assert bridge.link_code == f"{bridge.port}:{bridge.token}"


def test_health_needs_no_token_and_leaks_nothing(bridge):
    status, data = call(bridge, "GET", "/health", token=None)
    assert (status, data) == (200, {"ok": True})


def test_wrong_or_missing_token_is_401(bridge):
    assert call(bridge, "GET", "/job", token="nope")[0] == 401
    assert call(bridge, "GET", "/job", token=None)[0] == 401
    assert call(bridge, "POST", "/result", RESULT, token="nope")[0] == 401
    assert bridge.events.empty()


def test_get_job_returns_job_and_queues_connected(bridge):
    status, data = call(bridge, "GET", "/job")
    assert status == 200
    assert data["accounts"][0]["cutoff_media_id"] == "4043975787280418812"
    assert bridge.events.get_nowait().kind == EVENT_CONNECTED


def test_oversized_body_is_413(bridge):
    status, _ = call(bridge, "POST", "/progress", raw="x" * 5000)
    assert status == 413
    assert bridge.events.empty()


def test_invalid_json_is_400(bridge):
    assert call(bridge, "POST", "/progress", raw="{no json")[0] == 400
    assert call(bridge, "POST", "/progress", raw="[1, 2]")[0] == 400


def test_unknown_job_id_and_bad_result_are_400(bridge):
    assert call(bridge, "POST", "/progress", {"job_id": "other"})[0] == 400
    assert call(bridge, "POST", "/result", {"job_id": JOB["job_id"], "schema": "x", "accounts": []})[0] == 400
    assert bridge.events.empty()


def test_unknown_path_is_404(bridge):
    assert call(bridge, "GET", "/nope")[0] == 404


def test_progress_reaches_queue(bridge):
    assert call(bridge, "POST", "/progress", {"job_id": JOB["job_id"], "index": 1, "total": 3})[0] == 200
    event = bridge.events.get_nowait()
    assert event.kind == EVENT_PROGRESS and event.data["index"] == 1
    assert bridge.running


def test_valid_result_reaches_queue_and_stops_bridge(bridge):
    assert call(bridge, "POST", "/result", RESULT)[0] == 200
    event = bridge.events.get(timeout=2)
    assert event.kind == EVENT_RESULT
    assert json.loads(event.raw)["job_id"] == JOB["job_id"]
    assert bridge.finished and not bridge.running


def test_stop_queues_event_once():
    server = ScanBridge(JOB).start()
    server.stop()
    server.stop()
    assert server.events.get(timeout=1).kind == EVENT_STOPPED
    with pytest.raises(queue.Empty):
        server.events.get_nowait()


def test_ttl_expires():
    server = ScanBridge(JOB, ttl_seconds=0.1).start()
    assert server.events.get(timeout=3).kind == EVENT_EXPIRED
    assert not server.running


def test_rejects_invalid_job():
    with pytest.raises(ValueError):
        ScanBridge({"schema": "x"})
