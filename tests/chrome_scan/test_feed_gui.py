"""feat-gui-62: settings, hand-over plan and the «Escanear Para ti…» window."""

from __future__ import annotations

import http.client
import json
import tkinter as tk
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.feed import (
    FEED_RESULT_SCHEMA,
    FeedLimits,
    feed_scan_plan,
    load_feed_settings,
    parse_feed_result,
    save_feed_settings,
)
from ig_orchestrator.chrome_scan.job import FEED_KIND, JobOptions
from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.chrome_scan.feed_dialog import FeedScanDialog
from ig_orchestrator.gui.chrome_scan.mixin import ChromeScanMixin
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.settings import Settings

CODE = "DgfFo15IUf8"


def _db(tmp_path: Path):
    path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(path)
    conn = connect(path)
    root = conn.execute(
        "INSERT INTO catalog_folders (parent_id, name, full_path, depth, created_at, updated_at)"
        " VALUES (NULL, 'Lib', 'G:\\Lib', 0, 'x', 'x')"
    ).lastrowid
    models = conn.execute(
        "INSERT INTO catalog_folders (parent_id, name, full_path, depth, created_at, updated_at)"
        " VALUES (?, 'M', 'G:\\Lib\\00.MODELS', 1, 'x', 'x')",
        (root,),
    ).lastrowid
    ids = {}
    for name, files in (("ana", True), ("bea", False)):
        aid = conn.execute(
            "INSERT INTO catalog_accounts (username, folder_id, status_id, created_at, updated_at)"
            " VALUES (?, ?, 1, 'x', 'x')",
            (name, models),
        ).lastrowid
        if files:
            conn.execute(
                "INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
                " VALUES (?, 0, 1, 1000, '2030-01-01T00:00:00', 't')",
                (aid,),
            )
        ids[name] = int(aid)
    conn.commit()
    return path, conn, ids


def _feed_raw(job_id="20261218-1200-feed", **extra) -> str:
    data = {
        "schema": FEED_RESULT_SCHEMA,
        "job_id": job_id,
        "aborted": None,
        "stopped_by": "limits",
        "steps": 7,
        "stories": [{"username": "ana", "downloaded": 2, "dir": "ana/story"}],
        "posts": [
            {"shortcode": CODE, "media_id": "4043975787280418812", "username": "ana"},
            {"shortcode": "DJryedPJmGk", "media_id": "3633219519706980772", "username": "bea"},
        ],
        "new_accounts": [{"username": "nova", "example_shortcode": CODE, "follow": True}],
    }
    data.update(extra)
    return json.dumps(data)


def test_settings_roundtrip_and_fallbacks(tmp_path: Path) -> None:
    _path, conn, _ids = _db(tmp_path)
    assert load_feed_settings(conn) == FeedLimits()
    save_feed_settings(conn, FeedLimits(stories=3, posts=40, new_accounts=0, skip_seen_stories=False,
                                        no_news_presses=9, max_steps=77, wait_new_s=6))
    loaded = load_feed_settings(conn)
    assert (loaded.stories, loaded.posts, loaded.new_accounts, loaded.skip_seen_stories) == (3, 40, 0, False)
    assert (loaded.no_news_presses, loaded.max_steps, loaded.wait_new_s) == (9, 77, 6)
    conn.execute("UPDATE app_settings SET value = 'x' WHERE key = 'chrome.feed.posts'")
    assert load_feed_settings(conn).posts == 20  # invalid stored value -> default
    conn.close()


def test_feed_scan_plan_includes_accounts_without_files_and_has_no_cap(tmp_path: Path) -> None:
    _path, conn, ids = _db(tmp_path)
    feed = parse_feed_result(_feed_raw())
    plan = feed_scan_plan(conn, feed, options=JobOptions(speed_mode="moderate"))
    assert plan.source_kind == FEED_KIND and plan.job_id == "20261218-1200-feed-scan"
    assert {c.username for c in plan.candidates} == {"ana", "bea"}
    bea = next(c for c in plan.candidates if c.username == "bea")
    assert bea.cutoff_media_id == 0 and bea.rel_path.endswith("bea")
    assert plan.account_limit == 2 and plan.options.speed_mode == "moderate"
    assert "bea" not in plan.skipped_no_files
    # 60 accounts: the 50 cap does not apply to a feed plan
    for i in range(60):
        conn.execute(
            "INSERT INTO catalog_accounts (username, status_id, created_at, updated_at) VALUES (?, 1, 'x', 'x')",
            (f"user{i}",),
        )
    big = parse_feed_result(_feed_raw(stories=[{"username": f"user{i}", "downloaded": 1} for i in range(60)], posts=[]))
    plan = feed_scan_plan(conn, big)
    plan.chosen = [c.account_id for c in plan.candidates]
    assert len(plan.selected) == 60
    empty = parse_feed_result(_feed_raw(stories=[], posts=[]))
    assert feed_scan_plan(conn, empty).candidates == []
    conn.close()


class _App(ChromeScanMixin):
    def __init__(self, conn, db: Path, root: tk.Tk) -> None:
        self.connection = conn
        self.root = root
        self.settings = Settings(
            telegram_api_id=1,
            telegram_api_hash="hash",
            telethon_session_name="session",
            telegram_download_bot_username="@bot",
            telegram_desktop_download_folder=db.parent / "telegram",
            working_folder=db.parent / "work",
            reports_folder=db.parent / "reports",
            sqlite_db_path=db,
            sqlite_gui_db_path=db,
            max_retries=3,
            retry_base_seconds=90,
            retry_max_seconds=900,
            download_wait_timeout_seconds=300,
            download_stable_seconds=10,
        )
        self.console: list[str] = []

    def _write_console(self, text: str) -> None:
        self.console.append(text)

    def _scan_mode_register_batch(self, _batch_id: int) -> None:
        pass


@pytest.fixture()
def tk_root():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk is not available")
    root.withdraw()
    yield root
    root.destroy()


def test_window_hands_the_result_to_the_scan_window(tmp_path: Path, tk_root) -> None:
    path, conn, _ids = _db(tmp_path)
    app = _App(conn, path, tk_root)
    dialog = FeedScanDialog(app)
    dialog.job_options = JobOptions()
    dialog.on_result(_feed_raw())

    # candidate account saved, window closed, scan window open with the two controlled accounts
    assert [r[0] for r in conn.execute("SELECT username FROM feed_candidate_accounts")] == ["nova"]
    assert not dialog.alive()
    scan = app._chrome_scan_window
    assert scan is not None and scan.alive()
    assert {r.username for r in scan.rows} == {"ana", "bea"}
    assert {r.username: r.status for r in scan.rows} == {"ana": "OK", "bea": "OK"}
    assert t("feed.candidates_saved", count=1) in scan.status.get()
    run = conn.execute("SELECT mode, accounts FROM chrome_scan_runs").fetchone()
    assert tuple(run) == ("feed", 2)
    scan.window.destroy()
    conn.close()


def test_window_runs_bridge_end_to_end(tmp_path: Path, tk_root) -> None:
    path, conn, _ids = _db(tmp_path)
    app = _App(conn, path, tk_root)
    dialog = FeedScanDialog(app)
    dialog.stories_var.set("2")
    dialog.posts_var.set("5")
    dialog.new_var.set("1")
    dialog.start_bridge()
    bridge = dialog.bridge
    assert bridge is not None and dialog.running and app._chrome_bridge is bridge
    assert bridge.job["limits"] == {"stories": 2, "posts": 5, "new_accounts": 1}
    assert load_feed_settings(conn).posts == 5  # the limits are remembered

    def post(route: str, body: dict) -> tuple[int, dict]:
        c = http.client.HTTPConnection("127.0.0.1", bridge.port, timeout=5)
        c.request("POST", route, body=json.dumps(body),
                  headers={"X-Token": bridge.token, "Content-Type": "application/json"})
        r = c.getresponse()
        data = json.loads(r.read() or b"{}")
        c.close()
        return r.status, data

    job_id = bridge.job_id
    status, data = post("/check", {"job_id": job_id, "posts": [
        {"shortcode": CODE, "username": "ana"}, {"shortcode": CODE, "username": "stranger"}]})
    assert status == 200 and [x["state"] for x in data["results"]] == ["pending", "unknown_account"]
    post("/progress", {"job_id": job_id, "phase": "posts", "counters": {"stories": 1, "posts": 2, "new_accounts": 0},
                       "limits": {"stories": 2, "posts": 5, "new_accounts": 1}, "steps": 3})
    dialog.window.update()
    dialog.poll()
    assert "2/5" in dialog.status.get()
    assert post("/result", json.loads(_feed_raw(job_id=job_id)))[0] == 200
    for _ in range(20):  # the result event is queued by the server thread
        dialog.window.update()
        dialog.poll()
        if not dialog.alive():
            break
    assert not dialog.alive() and app._chrome_bridge is None
    assert app._chrome_scan_window is not None and app._chrome_scan_window.alive()
    app._chrome_scan_window.window.destroy()
    conn.close()


def test_automatic_flow_creates_the_batch_and_runs_it(tmp_path: Path, tk_root) -> None:
    path, conn, _ids = _db(tmp_path)
    app = _App(conn, path, tk_root)
    started: list[int] = []
    app._load_persisted_draft = lambda batch_id, draft: None
    app._start_batch = lambda batch_id: started.append(batch_id)
    app.process_runner = None
    dialog = FeedScanDialog(app)
    dialog.job_options = JobOptions()
    dialog.auto_run = True
    dialog.on_result(_feed_raw())
    assert len(started) == 1
    names = [r[0] for r in conn.execute("SELECT name FROM batches")]
    assert names and names[0].startswith("Chrome_")
    urls = [r[0] for r in conn.execute("SELECT url FROM batch_urls")]
    assert any(CODE in u for u in urls)  # ana's pending post is in the batch
    assert any("DJryedPJmGk" in u for u in urls)  # bea has no files on disk but is controlled: also in
    assert app._chrome_scan_window is None or not app._chrome_scan_window.alive()
    conn.close()


def test_new_texts_exist_in_both_languages() -> None:
    import json as _json

    base = Path(__file__).resolve().parents[2] / "src" / "ig_orchestrator" / "gui" / "shared" / "locales"
    es = _json.loads((base / "es.json").read_text(encoding="utf-8"))
    en = _json.loads((base / "en.json").read_text(encoding="utf-8"))
    used = {k for k in es if k.startswith("feed.") or k.startswith("settings.chrome_feed")}
    assert used and used == {k for k in en if k.startswith("feed.") or k.startswith("settings.chrome_feed")}
