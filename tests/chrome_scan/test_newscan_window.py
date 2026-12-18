"""feat-gui-68: rows, verification and the «Escaneo de cuentas nuevas» window."""

from __future__ import annotations

import http.client
import json
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.feed import CandidateAccount
from ig_orchestrator.chrome_scan.newaccounts import (
    NewScanError,
    NewScanOptions,
    apply_account,
    edit_first_post_date,
    edit_owner_id,
    edit_path,
    is_interrupted,
    load_newscan_accounts,
    parse_newscan_account,
    pending_usernames,
    plan_for_rows,
    plan_from_candidates,
    rows_from_plan,
    summary_counts,
)
from tests.chrome_scan.test_newscan_result import A, B, C, OWNER, cand, raw_account, result_text

DEFAULT = r"G:\4K Stogram\02.NEWS"


def rows_for(*names: str):
    return rows_from_plan(plan_from_candidates([cand(n) for n in names]))


def test_rows_start_pending_with_the_default_path() -> None:
    rows = rows_for("ana", "bea")
    assert [(r.username, r.path, r.result) for r in rows] == [("ana", DEFAULT, None), ("bea", DEFAULT, None)]
    assert summary_counts(rows) == (0, 0, 2) and pending_usernames(rows) == ["ana", "bea"]
    assert rows[0].problems == ["pending"] and not rows[0].complete


def test_apply_account_complete_problem_and_interrupted() -> None:
    rows = rows_for("ana", "bea", "cris")
    apply_account(rows, parse_newscan_account(raw_account(username="ANA")))
    apply_account(rows, parse_newscan_account(raw_account(username="bea", status="NOT_FOUND", owner_id="", first_post_date="")))
    stopped = parse_newscan_account(raw_account(username="cris", status="ERROR", notes=["Job detenido antes de terminar esta cuenta"]))
    assert is_interrupted(stopped)
    assert apply_account(rows, stopped) is rows[2] and rows[2].result is None  # stays pending
    assert apply_account(rows, parse_newscan_account(raw_account(username="intrusa"))) is None
    assert rows[0].complete and rows[0].problems == []
    assert "status:NOT_FOUND" in rows[1].problems
    assert summary_counts(rows) == (1, 1, 1) and pending_usernames(rows) == ["cris"]
    assert not is_interrupted(parse_newscan_account(raw_account(status="ERROR", notes=["PAGINA_NO_CARGO"])))


def test_path_of_the_row_is_the_one_verified_and_exported() -> None:
    rows = rows_for("ana")
    apply_account(rows, parse_newscan_account(raw_account(username="ana", path="")))
    assert rows[0].complete and rows[0].account().path == DEFAULT  # the script's empty path does not matter
    edit_path(rows[0], r"D:\Otra", DEFAULT)
    assert rows[0].account().path == r"D:\Otra"
    edit_path(rows[0], "  ", DEFAULT)
    assert rows[0].path == DEFAULT


def test_manual_edits_complete_a_row_and_are_validated() -> None:
    rows = rows_for("ana")
    with pytest.raises(NewScanError):
        edit_owner_id(rows[0], "123")  # not scanned yet
    apply_account(rows, parse_newscan_account(raw_account(username="ana", owner_id="", first_post_date="", first_post_media_id="")))
    assert rows[0].problems == ["owner_id", "first_post_date"]
    for bad in ("", "12 ab", "abc"):
        with pytest.raises(NewScanError):
            edit_owner_id(rows[0], bad)
    for bad in ("2014-13-01", "26/06/2014", ""):
        with pytest.raises(NewScanError):
            edit_first_post_date(rows[0], bad)
    edit_owner_id(rows[0], f" {OWNER} ")
    edit_first_post_date(rows[0], "2014-06-26")
    assert rows[0].complete


def test_plan_for_rows_scans_only_the_wanted_ones_with_their_paths() -> None:
    rows = rows_for("ana", "bea", "cris")
    edit_path(rows[1], r"E:\Bea", DEFAULT)
    plan = plan_for_rows(rows, ["BEA", "cris"], default_path=DEFAULT, options=NewScanOptions(max_pages=9))
    assert [(a.username, a.path) for a in plan.accounts] == [("bea", r"E:\Bea"), ("cris", DEFAULT)]
    assert plan.to_dict()["options"]["max_pages"] == 9
    with pytest.raises(NewScanError):
        plan_for_rows(rows, [], default_path=DEFAULT, options=NewScanOptions())


# ------------------------------------------------------------------ window


def _post(bridge, path: str, body: dict) -> int:
    conn = http.client.HTTPConnection("127.0.0.1", bridge.port, timeout=5)
    conn.request("POST", path, body=json.dumps(body), headers={"X-Token": bridge.token, "Content-Type": "application/json"})
    status = conn.getresponse().status
    conn.close()
    return status


@pytest.fixture()
def window(tmp_path: Path, tk_root):
    from tests.chrome_scan.test_feed_gui import _App, _db
    from ig_orchestrator.gui.chrome_scan.newscan_dialog import NewScanDialog

    path, conn, _ids = _db(tmp_path)
    app = _App(conn, path, tk_root)
    app._chrome_bridge = None
    plan = plan_from_candidates([cand("ana"), cand("bea")])
    dialog = NewScanDialog(app, plan)
    yield dialog, app, conn, path
    if dialog.running:
        dialog.end_bridge()
    dialog.on_close()
    conn.close()


def test_window_lists_pending_rows(window) -> None:
    from ig_orchestrator.gui.i18n import t

    dialog, *_ = window
    assert len(dialog.tree.get_children()) == 2
    assert dialog.tree.item("0", "values")[1] == "ana"
    assert dialog.tree.set("0", "status") == t("ns.status.PENDING")
    assert dialog.summary.get() == t("ns.summary", complete=0, problems=0, pending=2)
    assert "disabled" not in dialog.start_button.state()


def test_window_full_scan_through_the_bridge(window) -> None:
    from ig_orchestrator.gui.chrome_scan.table import TICK_NONE, TICK_ON
    from ig_orchestrator.gui.i18n import t

    dialog, app, conn, path = window
    dialog.start_bridge()
    assert dialog.running and app._chrome_bridge is dialog.bridge
    jobs = list((path.parent / "chrome_jobs").glob("*-newscan.json"))
    assert len(jobs) == 1
    bridge, job_id = dialog.bridge, dialog.run_job_id
    assert _post(bridge, "/progress", {"job_id": job_id, "index": 1, "total": 2, "account": raw_account(username="ana")}) == 200
    dialog.poll()
    assert dialog.tree.set("0", "owner_id") == OWNER and dialog.tree.set("0", "first_post") == "2014-06-26"
    assert (dialog.tree.set("0", "posts"), dialog.tree.set("0", "reels"), dialog.tree.set("0", "highlights")) == ("2", "1", "1")
    assert dialog.tree.set("0", "tick") == TICK_ON  # complete: ticked on arrival
    assert dialog.tree.set("0", "reason") == ""
    assert [a.username for a in load_newscan_accounts(conn, job_id)] == ["ana"]  # saved as it arrives
    bad = raw_account(username="bea", status="NOT_FOUND", owner_id="", first_post_date="", first_post_media_id="", posts=[], reels=[], highlights=[])
    final = json.loads(result_text(job_id, [raw_account(username="ana"), bad]))
    assert _post(bridge, "/result", final) == 200
    dialog.poll()
    assert not dialog.running and app._chrome_bridge is None
    assert dialog.tree.set("1", "tick") == TICK_NONE
    assert t("ns.problem.status", status=t("ns.status.NOT_FOUND")) in dialog.tree.set("1", "reason")
    assert dialog.summary.get() == t("ns.summary", complete=1, problems=1, pending=0)
    assert "disabled" in dialog.start_button.state()  # nothing left to scan
    dialog.toggle_tick(1)  # not selectable
    assert "bea" not in dialog.ticked and dialog.status.get() == t("ns.cannot_tick", account="bea")
    dialog.toggle_tick(0)
    assert dialog.tree.set("0", "tick") != TICK_ON and "ana" not in dialog.ticked
    dialog.toggle_tick(0)
    assert "ana" in dialog.ticked


def test_window_partial_result_leaves_the_interrupted_account_pending(window) -> None:
    from ig_orchestrator.gui.i18n import t

    dialog, *_ = window
    dialog.start_bridge()
    bridge, job_id = dialog.bridge, dialog.run_job_id
    stopped = raw_account(username="bea", status="ERROR", notes=["Job detenido antes de terminar esta cuenta"])
    final = json.loads(result_text(job_id, [raw_account(username="ana"), stopped], aborted="user_stop"))
    assert _post(bridge, "/result", final) == 200
    dialog.poll()
    assert dialog.summary.get() == t("ns.summary", complete=1, problems=0, pending=1)
    assert pending_usernames(dialog.rows) == ["bea"]
    assert "disabled" not in dialog.start_button.state()  # the rest can be continued with a new run


def test_window_rejects_a_result_for_another_job_or_with_foreign_accounts(window) -> None:
    from ig_orchestrator.gui.i18n import t

    dialog, *_ = window
    dialog.start_bridge()
    bridge, job_id = dialog.bridge, dialog.run_job_id
    final = json.loads(result_text(job_id, [raw_account(username="intrusa")]))
    assert _post(bridge, "/result", final) == 200
    dialog.poll()
    assert dialog.summary.get() == t("ns.summary", complete=0, problems=0, pending=2)  # nothing applied
    assert dialog.status.get().startswith(t("chrome.invalid", error="")[:10])


def test_window_manual_edits_path_for_all_remove_and_rescan(window, monkeypatch) -> None:
    from ig_orchestrator.gui.chrome_scan import newscan_dialog
    from ig_orchestrator.gui.i18n import t

    dialog, *_ = window
    apply_account(dialog.rows, parse_newscan_account(raw_account(username="ana", owner_id="", first_post_date="", first_post_media_id="")))
    dialog.refresh()
    assert t("ns.problem.owner_id") in dialog.tree.set("0", "reason")
    assert dialog.set_owner_id(dialog.rows[0], "abc") is False
    assert dialog.set_owner_id(dialog.rows[0], OWNER) and dialog.set_first_post_date(dialog.rows[0], "2014-06-26")
    assert dialog.rows[0].complete and "ana" in dialog.ticked  # completed by hand: ticked

    dialog.path_var.set(r"D:\Todas")
    dialog.apply_path_to_all()
    assert [r.path for r in dialog.rows] == [r"D:\Todas"] * 2 and dialog.tree.set("0", "path") == r"D:\Todas"
    dialog.tree.selection_set("1")
    monkeypatch.setattr(newscan_dialog, "askstring", lambda *a, **k: r"E:\Solo bea")
    dialog.prompt_path()
    assert dialog.rows[1].path == r"E:\Solo bea" and dialog.rows[0].path == r"D:\Todas"

    started = []
    dialog.start_bridge = lambda: started.append(True)
    dialog.tree.selection_set("0")
    dialog.rescan_selected()
    assert dialog.rows[0].result is None and "ana" not in dialog.ticked and started == [True]
    dialog.tree.selection_set("1")
    dialog.remove_selected()
    assert [r.username for r in dialog.rows] == ["ana"]


def test_window_refuses_a_bad_page_cap_and_a_busy_bridge(window) -> None:
    from ig_orchestrator.gui.i18n import t

    dialog, app, *_ = window
    dialog.pages_var.set("0")
    dialog.start_bridge()
    assert not dialog.running and dialog.status.get().startswith(t("ns.bad_pages", maximum=5000)[:20])
    dialog.pages_var.set("50")

    class Busy:
        running = True

    app._chrome_bridge = Busy()
    dialog.start_bridge()
    assert not dialog.running and dialog.status.get() == t("chrome.bridge_busy")


def test_opener_reuses_the_window(window, monkeypatch) -> None:
    dialog, app, *_ = window
    app._chrome_newscan_window = dialog
    app._chrome_newscan_open(plan_from_candidates([cand("zed")]))
    assert app._chrome_newscan_window is dialog and [r.username for r in dialog.rows] == ["ana", "bea"]
