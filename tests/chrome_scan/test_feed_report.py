"""feat-gui-64: report of the «Para ti» feed scan (everything seen, with verdict and reason)."""

from __future__ import annotations

import json
import tkinter as tk
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.feed import FeedError, parse_feed_result
from ig_orchestrator.chrome_scan.feed_report import (
    OUTCOME_ALREADY,
    OUTCOME_DONE,
    OUTCOME_NOT,
    list_reports,
    load_report,
    load_report_result,
    mark_unknown_accounts,
    report_counts,
    save_report,
)
from ig_orchestrator.chrome_scan.job import JobOptions
from ig_orchestrator.gui.chrome_scan.feed_dialog import FeedScanDialog
from ig_orchestrator.gui.chrome_scan.feed_report_dialog import FeedReportDialog
from ig_orchestrator.gui.i18n import t

from tests.chrome_scan.test_feed_gui import CODE, _App, _db, _feed_raw

SEEN = [
    {"kind": "story", "username": "ana", "verdict": "story_downloaded", "count": 2},
    {"kind": "story", "username": "zed", "verdict": "story_uncontrolled"},  # not in the catalog at all
    {"kind": "story", "username": "off", "verdict": "story_uncontrolled"},  # in the catalog, not controlled
    {"kind": "story", "username": "bea", "verdict": "story_seen"},
    {"kind": "post", "username": "ana", "verdict": "post_downloaded", "shortcode": "AAAAAAAAAAA"},
    {"kind": "post", "username": "ana", "verdict": "post_added", "shortcode": CODE},
    {"kind": "post", "username": "nova", "verdict": "post_unknown_saved", "shortcode": "BBBBBBBBBBB"},
    {"kind": "post", "username": "otra", "verdict": "post_unknown_over_limit", "shortcode": "CCCCCCCCCCC"},
]


def _raw(**extra) -> str:
    return _feed_raw(seen=SEEN, **extra)


def _with_off_account(conn) -> None:
    conn.execute(
        "INSERT INTO catalog_accounts (username, status_id, created_at, updated_at) VALUES ('off', 2, 'x', 'x')"
    )
    conn.commit()


def test_parse_seen_validates(tmp_path: Path) -> None:
    feed = parse_feed_result(_raw())
    assert [s.verdict for s in feed.seen][:2] == ["story_downloaded", "story_uncontrolled"]
    assert feed.seen[0].count == 2 and feed.seen[5].shortcode == CODE
    assert parse_feed_result(_feed_raw()).seen == []  # an older script has no ``seen``
    with pytest.raises(FeedError, match="seen"):
        parse_feed_result(_feed_raw(seen=[{"kind": "ad", "username": "x", "verdict": "v"}]))
    with pytest.raises(FeedError, match="username"):
        parse_feed_result(_feed_raw(seen=[{"kind": "post", "username": "a b", "verdict": "post_added"}]))


def test_report_is_stored_resolved_and_read_back_with_live_candidate_state(tmp_path: Path) -> None:
    _path, conn, _ids = _db(tmp_path)
    _with_off_account(conn)
    raw = _raw()
    feed = parse_feed_result(raw)
    report_id = save_report(conn, feed, raw)
    assert [h.id for h in list_reports(conn)] == [report_id]
    header, rows = load_report(conn, report_id)
    assert header.rows == len(SEEN) and header.job_id == feed.job_id
    verdicts = {r.username: r.verdict for r in rows if r.kind == "story"}
    assert verdicts["zed"] == "story_unknown" and verdicts["off"] == "story_uncontrolled"  # split by the catalog
    counts = report_counts(rows)
    assert counts[OUTCOME_DONE] == 2 and counts[OUTCOME_ALREADY] == 2 and counts[OUTCOME_NOT] == 4
    assert counts["unknown"] == 3 and counts["stories"] == 4 and counts["posts"] == 4
    assert rows[5].post_url.endswith(f"/p/{CODE}/")
    assert load_report_result(conn, report_id).job_id == feed.job_id  # the raw result is kept for «Preparar lote»
    assert load_report(conn, 999) is None

    # unknown accounts (also story-only ones) become candidates; the state is read live
    assert mark_unknown_accounts(conn, [r for r in rows if r.is_unknown], "APPROVED", feed.job_id) == 3
    states = {r.username: r.candidate for r in load_report(conn, report_id)[1]}
    assert states["zed"] == states["nova"] == states["otra"] == "APPROVED" and states["ana"] == ""
    mark_unknown_accounts(conn, [r for r in rows if r.username == "zed"], "DISMISSED", feed.job_id)
    assert {r.username: r.candidate for r in load_report(conn, report_id)[1]}["zed"] == "DISMISSED"
    conn.close()


def test_scan_end_opens_the_report_and_prepares_the_batch_from_it(tmp_path: Path, tk_root) -> None:
    path, conn, _ids = _db(tmp_path)
    _with_off_account(conn)
    app = _App(conn, path, tk_root)
    dialog = FeedScanDialog(app)
    dialog.job_options = JobOptions()
    dialog.on_result(_raw())

    assert not dialog.alive()
    assert app._chrome_scan_window is None  # the report comes first, the batch after
    report = app._chrome_feed_report_window
    assert report is not None and report.alive() and len(report.rows) == len(SEEN)
    assert [r[0] for r in conn.execute("SELECT username FROM feed_candidate_accounts")] == ["nova"]
    assert t("feed.candidates_saved", count=1) in report.status.get()

    report.filter_var.set("UNKNOWN")
    report.redraw()
    assert {r.username for r in report.shown} == {"zed", "nova", "otra"}
    report.tree.selection_set(("0",))
    report.on_select()
    assert "disabled" not in report.save_button.state()
    report.mark("DISMISSED")
    assert t("cand.changed", count=1, status=t("cand.status.DISMISSED")) in report.status.get()

    report.prepare_batch()
    scan = app._chrome_scan_window
    assert scan is not None and scan.alive() and {r.username for r in scan.rows} == {"ana", "bea"}
    scan.window.destroy()
    report.on_close()
    assert app._chrome_feed_report_window is None
    conn.close()


def test_auto_prepares_and_runs_while_the_report_stays_open(tmp_path: Path, tk_root) -> None:
    path, conn, _ids = _db(tmp_path)
    app = _App(conn, path, tk_root)
    started: list[int] = []
    app._load_persisted_draft = lambda batch_id, draft: None
    app._start_batch = lambda batch_id: started.append(batch_id)
    app.process_runner = None
    dialog = FeedScanDialog(app)
    dialog.job_options = JobOptions()
    dialog.auto_run = True
    dialog.on_result(_raw())
    assert len(started) == 1
    assert app._chrome_feed_report_window is not None and app._chrome_feed_report_window.alive()
    app._chrome_feed_report_window.on_close()
    conn.close()


def test_report_window_opened_from_the_menu_lists_stored_reports(tmp_path: Path, tk_root) -> None:
    path, conn, _ids = _db(tmp_path)
    app = _App(conn, path, tk_root)
    empty = FeedReportDialog(app)
    assert empty.header is None and t("fr.none") == empty.summary.get()
    assert "disabled" in empty.prepare_button.state()
    empty.on_close()
    ids = []
    for job in ("20261218-1200-feed", "20261218-1300-feed"):
        raw = _raw(job_id=job)
        ids.append(save_report(conn, parse_feed_result(raw), raw))
    dialog = FeedReportDialog(app)
    assert dialog.header.id == ids[1] and len(dialog.report_combo.cget("values")) == 2  # newest first
    dialog.report_var.set(dialog._label(next(h for h in dialog.headers if h.id == ids[0])))
    dialog.on_pick()
    assert dialog.header.id == ids[0]
    assert dialog.filter_buttons["done"].cget("text") == t("fr.filter.done", count=2)
    dialog.on_close()
    conn.close()


def test_every_verdict_has_text_in_both_languages() -> None:
    base = Path(__file__).resolve().parents[2] / "src" / "ig_orchestrator" / "gui" / "shared" / "locales"
    es = json.loads((base / "es.json").read_text(encoding="utf-8"))
    en = json.loads((base / "en.json").read_text(encoding="utf-8"))
    verdicts = {s["verdict"] for s in SEEN} | {"story_no_new", "story_over_limit", "story_unknown", "post_over_limit",
                                               "post_unknown_known", "post_uncontrolled", "post_invalid"}
    for verdict in verdicts:
        for lang in (es, en):
            assert f"fr.verdict.{verdict}" in lang and f"fr.help.{verdict}" in lang
    assert {k for k in es if k.startswith("fr.")} == {k for k in en if k.startswith("fr.")}
