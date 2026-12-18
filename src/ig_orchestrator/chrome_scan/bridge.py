"""Local HTTP bridge between the GUI and the Tampermonkey runner (feat-gui-44; no Tk).

* Binds **127.0.0.1 only**, on an ephemeral port, with a random per-job token required in ``X-Token``.
* Endpoints: ``GET /health`` (no token, no data), ``GET /job``, ``POST /progress``, ``POST /result``
  (the job may be an ``ig-scan-job/1``, ``ig-feed-job/1`` or, since feat-gui-67, ``ig-newscan-job/1``)
  and, for an ``ig-feed-job/1`` only, ``POST /check`` (state of the posts the «Para ti» feed shows,
  answered by the ``checker`` the GUI gives; feat-gui-60).
* Data only: bodies are size-capped, parsed as JSON and validated; nothing received is ever executed.
* The server thread never touches Tk: it puts :class:`BridgeEvent` items on ``events`` (a ``queue.Queue``)
  and the window drains them with ``after()``.
* It shuts itself down after the final result, on ``stop()`` or after ``ttl_seconds`` (12 h by default).
"""

from __future__ import annotations

import hmac
import json
import queue
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ig_orchestrator.chrome_scan.feed import FEED_JOB_SCHEMA, FeedError, parse_feed_result
from ig_orchestrator.chrome_scan.job import JOB_SCHEMA
from ig_orchestrator.chrome_scan.newaccounts import NEWSCAN_JOB_SCHEMA, NEWSCAN_RESULT_SCHEMA
from ig_orchestrator.chrome_scan.result import RESULT_SCHEMA

HOST = "127.0.0.1"
MAX_BODY_BYTES = 5 * 1024 * 1024
DEFAULT_TTL_SECONDS = 12 * 60 * 60
MAX_CHECK_POSTS = 100  # posts per ``POST /check`` (a PageDown step shows 4–9)

Checker = Callable[[list[dict]], list[dict]]  # ``feed.check_posts`` bound to a database (own connection)

EVENT_CONNECTED = "connected"  # the script fetched the job
EVENT_PROGRESS = "progress"
EVENT_RESULT = "result"  # final result (full or aborted); the bridge stops afterwards
EVENT_STOPPED = "stopped"  # stop() / cancel
EVENT_EXPIRED = "expired"  # ttl reached


@dataclass(frozen=True, slots=True)
class BridgeEvent:
    kind: str
    data: dict = field(default_factory=dict)
    raw: str = ""  # original JSON text of a result (what ``parse_result`` expects)


def link_code(port: int, token: str) -> str:
    """``port:token``, what the user pastes into «Conectar»."""

    return f"{port}:{token}"


class ScanBridge:
    def __init__(
        self,
        job: dict,
        *,
        token: str | None = None,
        port: int = 0,
        max_body: int = MAX_BODY_BYTES,
        ttl_seconds: float = DEFAULT_TTL_SECONDS,
        checker: Checker | None = None,
    ) -> None:
        if job.get("schema") not in (JOB_SCHEMA, FEED_JOB_SCHEMA, NEWSCAN_JOB_SCHEMA) or not job.get("job_id"):
            raise ValueError("The bridge needs a valid ig-scan-job/1, ig-feed-job/1 or ig-newscan-job/1")
        if job["schema"] == FEED_JOB_SCHEMA and checker is None:
            raise ValueError("A feed job needs a checker for POST /check")
        self.job = job
        self.is_feed = job["schema"] == FEED_JOB_SCHEMA
        self.is_newscan = job["schema"] == NEWSCAN_JOB_SCHEMA  # feat-gui-67: same endpoints as a scan job
        self.checker = checker
        self._check_lock = threading.Lock()  # one check at a time: the checker uses the database
        self.job_id = str(job["job_id"])
        self.token = token or secrets.token_urlsafe(24)
        self.events: queue.Queue[BridgeEvent] = queue.Queue()
        self.max_body = max_body
        self.ttl_seconds = ttl_seconds
        self._requested_port = port
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()
        self._closed = False
        self.finished = False  # a final result arrived

    # ------------------------------------------------------------ lifecycle
    @property
    def port(self) -> int:
        return self._server.server_address[1] if self._server else 0

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.port}"

    @property
    def link_code(self) -> str:
        return link_code(self.port, self.token)

    @property
    def running(self) -> bool:
        return self._server is not None and not self._closed

    def start(self) -> "ScanBridge":
        bridge = self

        class Handler(_Handler):
            owner = bridge

        self._server = ThreadingHTTPServer((HOST, self._requested_port), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, name="chrome-scan-bridge", daemon=True)
        self._thread.start()
        self._timer = threading.Timer(self.ttl_seconds, self._expire)
        self._timer.daemon = True
        self._timer.start()
        return self

    def stop(self, *, notify: bool = True) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
        if self._timer is not None:
            self._timer.cancel()
        server = self._server
        if server is not None:
            # ``shutdown`` waits for serve_forever, so it must not run on a request thread.
            threading.Thread(target=self._close_server, args=(server,), daemon=True).start()
        if notify:
            self.events.put(BridgeEvent(EVENT_STOPPED))

    @staticmethod
    def _close_server(server: ThreadingHTTPServer) -> None:
        server.shutdown()
        server.server_close()

    def _expire(self) -> None:
        if not self._closed:
            self.stop(notify=False)
            self.events.put(BridgeEvent(EVENT_EXPIRED))

    # ----------------------------------------------------------- request API
    def check_token(self, supplied: str | None) -> bool:
        return bool(supplied) and hmac.compare_digest(str(supplied), self.token)

    def check(self, posts: list[dict]) -> list[dict]:
        with self._check_lock:
            assert self.checker is not None
            return self.checker(posts)

    def accept_progress(self, data: dict) -> None:
        self.events.put(BridgeEvent(EVENT_PROGRESS, data))

    def accept_result(self, data: dict, raw: str) -> None:
        self.finished = True
        self.events.put(BridgeEvent(EVENT_RESULT, data, raw))
        self.stop(notify=False)


class _Handler(BaseHTTPRequestHandler):
    owner: ScanBridge
    server_version = "IGScanBridge/1"
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args: object) -> None:  # silent: no tokens in logs
        return

    # ------------------------------------------------------------- helpers
    def _send(self, code: int, payload: dict | None = None) -> None:
        body = json.dumps(payload if payload is not None else {}).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _authorised(self) -> bool:
        if self.owner.check_token(self.headers.get("X-Token")):
            return True
        self._send(401, {"error": "token"})
        return False

    def _read_json(self) -> tuple[dict, str] | None:
        """Body as ``(object, raw text)``; sends the error response and returns None when invalid."""

        try:
            length = int(self.headers.get("Content-Length") or "")
        except ValueError:
            self._send(411, {"error": "content-length required"})
            self.close_connection = True
            return None
        if length < 0:
            self._send(400, {"error": "bad length"})
            self.close_connection = True
            return None
        if length > self.owner.max_body:
            self._send(413, {"error": "body too large"})
            self.close_connection = True  # the oversized body is not read
            return None
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        try:
            data = json.loads(raw)
        except ValueError:
            self._send(400, {"error": "invalid json"})
            return None
        if not isinstance(data, dict):
            self._send(400, {"error": "json object expected"})
            return None
        return data, raw

    # ------------------------------------------------------------ endpoints
    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/health":
            self._send(200, {"ok": True})
        elif path == "/job":
            if not self._authorised():
                return
            self.owner.events.put(BridgeEvent(EVENT_CONNECTED, {"job_id": self.owner.job_id}))
            self._send(200, self.owner.job)
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        allowed = {"/progress", "/result"} | ({"/check"} if self.owner.is_feed else set())
        if path not in allowed:
            self._send(404, {"error": "not found"})
            self.close_connection = True
            return
        if not self._authorised():
            self.close_connection = True
            return
        parsed = self._read_json()
        if parsed is None:
            return
        data, raw = parsed
        if str(data.get("job_id") or "") != self.owner.job_id:
            self._send(400, {"error": "unknown job_id"})
            return
        if path == "/check":
            self._check(data)
            return
        if path == "/result":
            if not self._valid_result(data, raw):
                self._send(400, {"error": "invalid result"})
                return
            self.owner.accept_result(data, raw)
        else:
            self.owner.accept_progress(data)
        self._send(200, {"ok": True})

    def _valid_result(self, data: dict, raw: str) -> bool:
        if self.owner.is_newscan:
            return data.get("schema") == NEWSCAN_RESULT_SCHEMA and isinstance(data.get("accounts"), list)
        if not self.owner.is_feed:
            return data.get("schema") == RESULT_SCHEMA and isinstance(data.get("accounts"), list)
        try:
            parse_feed_result(raw)
        except FeedError:
            return False
        return True

    def _check(self, data: dict) -> None:
        posts = data.get("posts")
        if (
            not isinstance(posts, list)
            or len(posts) > MAX_CHECK_POSTS
            or not all(isinstance(p, dict) for p in posts)
        ):
            self._send(400, {"error": "posts: list of objects expected"})
            return
        wanted = [{"shortcode": str(p.get("shortcode") or ""), "username": str(p.get("username") or "")} for p in posts]
        try:
            results = self.owner.check(wanted)
        except Exception:  # noqa: BLE001 - the script only needs to know it failed; no details leave the app
            self._send(500, {"error": "check failed"})
            return
        self._send(200, {"results": results})
