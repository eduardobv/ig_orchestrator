"""feat-gui-50: saved Chrome scan jobs, the account table of the scan window and the «scanned recently» mark."""

from __future__ import annotations

import http.client
import json
import time
import tkinter as tk
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.job import JobOptions, plan_job
from ig_orchestrator.chrome_scan.result import (
    AccountResult,
    ScanResult,
    is_interrupted,
    parse_account,
    plan_import,
)
from ig_orchestrator.chrome_scan.store import (
    FINISHED,
    PENDING,
    RUNNING,
    STOPPED,
    ScannedSettings,
    create_scan_job,
    default_selection,
    delete_scan_job,
    finish_run,
    highlighted_usernames,
    last_scans,
    list_scan_jobs,
    load_rows,
    load_scanned_settings,
    mark_batch,
    record_account,
    record_result,
    recently_scanned,
    save_scanned_settings,
    scan_job_for_run,
    start_run,
    stored_scan,
)
from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.chrome_scan.scan_mode import ScanModeMixin
from ig_orchestrator.gui.chrome_scan.mixin import ChromeScanMixin
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.chrome_scan.table import (
    QUEUED,
    TICK_NONE,
    TICK_OFF,
    TICK_ON,
    build_rows,
    row_tags,
    row_values,
    summary_counts,
)

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
ON_DISK = 4043975787280418812
NEW_POST = ON_DISK + (10**9 << 23)  # ~11 days later
NEW_REEL = NEW_POST + (10**6 << 23)


def code(media_id: int) -> str:
    chars = []
    while media_id:
        media_id, rest = divmod(media_id, 64)
        chars.append(_ALPHABET[rest])
    return "".join(reversed(chars))


def post(media_id: int) -> str:
    return f"https://www.instagram.com/p/{code(media_id)}/"


def reel(media_id: int) -> str:
    return f"https://www.instagram.com/reel/{code(media_id)}/"


def _folder(conn, path: str, parent: int | None, depth: int) -> int:
    return int(conn.execute(
        "INSERT INTO catalog_folders (parent_id, name, full_path, depth, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, 'x', 'x')",
        (parent, path.split("\\")[-1], path, depth),
    ).lastrowid)


def _account(conn, name: str, folder: int) -> int:
    sid = conn.execute("SELECT id FROM catalog_account_statuses WHERE code = 'ENABLED'").fetchone()[0]
    aid = int(conn.execute(
        "INSERT INTO catalog_accounts (username, instagram_user_id, folder_id, status_id, created_at, updated_at)"
        " VALUES (?, '', ?, ?, 'x', 'x')",
        (name, folder, sid),
    ).lastrowid)
    conn.execute(
        "INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
        " VALUES (?, 0, 1, ?, ?, 't')",
        (aid, ON_DISK, datetime.now().isoformat()),
    )
    conn.execute(
        "INSERT INTO media_index (account_id, kind, media_id, taken_at, owner_id, ext) VALUES (?, 0, ?, 0, 0, 0)",
        (aid, ON_DISK),
    )
    return aid


@pytest.fixture()
def env(tmp_path: Path):
    db = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    root = _folder(conn, "G:\\4K Stogram", None, 0)
    folder = _folder(conn, "G:\\4K Stogram\\00.MODELS", root, 1)
    ids = {name: _account(conn, name, folder) for name in ("ana", "bea", "cris", "dani")}
    conn.commit()
    yield conn, db, folder, ids
    conn.close()


def ok_account(name: str, *urls: str, stories: int = 0, skipped: int = 0) -> AccountResult:
    return AccountResult(username=name, status="OK", urls=list(urls), stories_downloaded=stories,
                         stories_skipped=skipped)


# ------------------------------------------------------------------------ JobPlan
def test_explicit_choice_decides_the_job_accounts(env) -> None:
    conn, _db, folder, ids = env
    plan = plan_job(conn, folder_ids=[folder])
    plan.chosen = [ids["dani"], ids["bea"]]
    assert [c.username for c in plan.selected] == ["bea", "dani"]  # tree order, only the ticked ones
    assert [c.username for c in plan.left_out] == ["ana", "cris"]
    data = plan.to_dict()
    assert [a["username"] for a in data["accounts"]] == ["bea", "dani"]
    assert data["options"]["max_accounts"] == 2


def test_default_selection_skips_recent_and_processed_and_respects_the_cap(env) -> None:
    conn, _db, folder, _ids = env
    plan = plan_job(conn, folder_ids=[folder])
    chosen = default_selection(plan.candidates, 2, recent={"ana"}, processed={"bea"})
    assert [c.username for c in plan.candidates if c.account_id in chosen] == ["cris", "dani"]
    assert len(default_selection(plan.candidates, 50, recent=set())) == 4


# ------------------------------------------------------------------- store: runs
def test_scan_job_rows_runs_and_partial_result(env) -> None:
    conn, _db, folder, ids = env
    plan = plan_job(conn, folder_ids=[folder])
    plan.chosen = [ids["ana"], ids["bea"], ids["cris"]]
    scan_job_id = create_scan_job(conn, plan)
    rows = load_rows(conn, scan_job_id)
    assert [r.username for r in rows] == ["ana", "bea", "cris", "dani"]
    assert [r.selected for r in rows] == [True, True, True, False]
    assert all(r.status == PENDING for r in rows)

    run = start_run(conn, scan_job_id, plan)
    assert run == plan.job_id and scan_job_for_run(conn, run) == scan_job_id
    assert list_scan_jobs(conn)[0].state == RUNNING

    # bridge progress: «ana» stored at once (posts/reels split, on-disk filtered)
    assert record_account(conn, run, ok_account("ana", post(NEW_POST), reel(NEW_REEL), post(ON_DISK), stories=2))
    ana = load_rows(conn, scan_job_id)[0]
    assert (ana.status, ana.urls_post, ana.urls_reel, ana.on_disk, ana.stories_downloaded) == ("OK", 1, 1, 1, 2)
    assert ana.stories_found and ana.scanned_at

    # 🛑 in Chrome while «bea» was being scanned: «bea» stays pending, «cris» never started
    interrupted = AccountResult(username="bea", status="ERROR", notes=["Job detenido antes de terminar esta cuenta"])
    scan = ScanResult(run, "user_stop", "", "", [ok_account("ana", post(NEW_POST)), interrupted])
    assert record_result(conn, scan) == scan_job_id
    rows = {r.username: r for r in load_rows(conn, scan_job_id)}
    assert rows["bea"].status == PENDING and "detenido" in rows["bea"].notes
    assert rows["cris"].status == PENDING
    info = list_scan_jobs(conn)[0]
    assert (info.state, info.scanned, info.pending_selected) == (STOPPED, 1, 2)

    # second run: only the pending ones, with its own id
    plan.chosen = [ids["bea"], ids["cris"]]
    run2 = start_run(conn, scan_job_id, plan)
    assert run2 == f"{run}-r2"
    record_result(conn, ScanResult(run2, None, "", "", [ok_account("bea"), AccountResult("cris", "NOT_FOUND")]))
    rows = {r.username: r for r in load_rows(conn, scan_job_id)}
    assert rows["bea"].status == "OK" and rows["cris"].status == "NOT_FOUND"
    assert list_scan_jobs(conn)[0].state == FINISHED


def test_result_of_an_unknown_job_is_ignored(env) -> None:
    conn, *_ = env
    assert record_result(conn, ScanResult("old-job", None, "", "", [ok_account("ana")])) is None
    assert not record_account(conn, "old-job", ok_account("ana"))


def test_closed_bridge_without_result_stops_the_job(env) -> None:
    conn, _db, folder, _ids = env
    plan = plan_job(conn, folder_ids=[folder])
    scan_job_id = create_scan_job(conn, plan)
    run = start_run(conn, scan_job_id, plan)
    finish_run(conn, run, "gui_stop")
    assert list_scan_jobs(conn)[0].state == STOPPED


def test_batch_from_stored_rows_marks_only_the_added_accounts(env) -> None:
    conn, _db, folder, _ids = env
    plan = plan_job(conn, folder_ids=[folder])
    scan_job_id = create_scan_job(conn, plan)
    run = start_run(conn, scan_job_id, plan)
    record_result(conn, ScanResult(run, "user_stop", "", "", [ok_account("ana", post(NEW_POST)), ok_account("bea")]))
    scan = stored_scan(conn, scan_job_id)
    assert [a.username for a in scan.accounts] == ["ana", "bea"]
    imported = plan_import(conn, scan)
    assert imported.total_urls == 1
    mark_batch(conn, scan_job_id, ["ana"], 7, "Chrome_x")
    rows = {r.username: r for r in load_rows(conn, scan_job_id)}
    assert rows["ana"].batch_name == "Chrome_x" and rows["bea"].batch_id is None
    assert [a.username for a in stored_scan(conn, scan_job_id).accounts] == ["bea"]
    delete_scan_job(conn, scan_job_id)
    assert list_scan_jobs(conn) == []


def test_two_jobs_in_the_same_minute_get_different_ids(env) -> None:
    conn, _db, folder, _ids = env
    first = plan_job(conn, folder_ids=[folder])
    second = plan_job(conn, folder_ids=[folder])
    assert first.job_id == second.job_id
    create_scan_job(conn, first)
    create_scan_job(conn, second)
    assert second.job_id == first.job_id + "-2"


# ------------------------------------------------------------- scanned recently
def test_recently_scanned_and_settings(env) -> None:
    conn, _db, folder, _ids = env
    plan = plan_job(conn, folder_ids=[folder])
    scan_job_id = create_scan_job(conn, plan)
    run = start_run(conn, scan_job_id, plan)
    old = datetime.now() - timedelta(hours=20)
    record_account(conn, run, ok_account("ana"), now=old)
    record_account(conn, run, ok_account("bea"))
    record_account(conn, run, AccountResult("cris", "ERROR", notes=["boom"]))
    assert set(last_scans(conn)) == {"ana", "bea"}  # errors do not count as scanned
    assert recently_scanned(conn, 12) == {"bea"}
    assert recently_scanned(conn, 24) == {"ana", "bea"}
    assert recently_scanned(conn, 0) == set()

    assert load_scanned_settings(conn) == ScannedSettings()
    save_scanned_settings(conn, ScannedSettings(highlight=True, hours=24, color="#0000ff"))
    assert highlighted_usernames(conn) == ({"ana", "bea"}, "#0000ff")
    save_scanned_settings(conn, ScannedSettings(highlight=False, hours=24, color="#0000ff"))
    assert highlighted_usernames(conn)[0] == set()


def test_interrupted_detection_and_plan_import_keeps_it_pending() -> None:
    stopped = AccountResult("bea", "ERROR", notes=["Job detenido antes de terminar esta cuenta"])
    assert is_interrupted(stopped, "user_stop")
    assert not is_interrupted(stopped, None)
    assert not is_interrupted(AccountResult("x", "ERROR", notes=["otro"]), "user_stop")
    account = parse_account({"username": "a", "status": "OK", "stories": {"downloaded": 1, "skipped": 4}})
    assert (account.stories_downloaded, account.stories_skipped) == (1, 4)


def test_plan_import_moves_the_interrupted_account_to_pending(env) -> None:
    conn, *_ = env
    stopped = AccountResult("bea", "ERROR", notes=["Job abortado: rate_limit"])
    plan = plan_import(conn, ScanResult("j", "rate_limit", "", "", [ok_account("ana"), stopped]),
                       job_usernames=["ana", "bea", "cris"])
    assert [a.result.username for a in plan.accounts] == ["ana"]
    assert plan.pending == ["bea", "cris"]


# ---------------------------------------------------------------------- table rows
def test_table_rows_join_candidates_saved_rows_and_recent_scans(env) -> None:
    conn, _db, folder, ids = env
    plan = plan_job(conn, folder_ids=[folder])
    scan_job_id = create_scan_job(conn, plan)
    run = start_run(conn, scan_job_id, plan)
    record_account(conn, run, ok_account("ana", post(NEW_POST), reel(NEW_REEL), stories=3))
    record_account(conn, run, AccountResult("bea", "PRIVATE_NO_ACCESS"))
    candidates = [c for c in plan.candidates if c.username != "dani"]  # «dani» is no longer a candidate
    rows = build_rows(candidates, load_rows(conn, scan_job_id), last_scans=last_scans(conn), recent={"ana"},
                      running_run=run)
    by_name = {r.username: r for r in rows}
    ana = row_values(by_name["ana"], True)
    assert ana[0] == TICK_ON and ana[3] == "✔" and ana[4] == "✔ 3" and ana[5:7] == ("1", "1")
    assert "recent" in row_tags(by_name["ana"])
    assert "failed" in row_tags(by_name["bea"]) and row_values(by_name["bea"], False)[5] == ""
    assert by_name["cris"].status == QUEUED and row_values(by_name["cris"], False)[0] == TICK_OFF
    assert row_values(by_name["dani"], False)[0] == TICK_NONE
    counts = summary_counts(rows, {ids["ana"], ids["dani"]})
    assert counts["ticked"] == 1 and counts["processed"] == 2 and counts["urls"] == 2 and counts["failed"] == 1


# ------------------------------------------------------------- window (real Tk)
class _Runner:
    def is_running(self) -> bool:
        return False


class _App(ChromeScanMixin, ScanModeMixin):
    def __init__(self, conn, db: Path, root: tk.Tk) -> None:
        self.connection = conn
        self.root = root
        self.settings = type("S", (), {"sqlite_gui_db_path": str(db)})()
        self.process_runner = _Runner()
        self.console: list[str] = []
        self.loaded: list[int] = []
        self._scan_mode_init()

    def _write_console(self, text: str) -> None:
        self.console.append(text)

    def _fsops_online(self) -> bool:
        return True

    def _reload_catalog(self) -> None:
        pass

    def _refresh_catalog(self) -> None:
        pass

    def _load_persisted_draft(self, batch_id, _draft) -> None:
        self.loaded.append(batch_id)


def _post(bridge, path: str, body: dict) -> int:
    conn = http.client.HTTPConnection("127.0.0.1", bridge.port, timeout=5)
    conn.request("POST", path, body=json.dumps(body), headers={"X-Token": bridge.token,
                                                                "Content-Type": "application/json"})
    status = conn.getresponse().status
    conn.close()
    return status


def _pump(root: tk.Tk, until, seconds: float = 5.0) -> None:
    deadline = time.time() + seconds
    while not until() and time.time() < deadline:
        root.update()
        time.sleep(0.05)
    root.update()


def test_window_runs_stops_creates_batch_and_continues(env, monkeypatch) -> None:
    conn, db, folder, ids = env
    from ig_orchestrator.gui.chrome_scan import scan_dialog
    from ig_orchestrator.gui.draft.service import save_batch_draft

    # the fake app has no real Settings: save the draft as the other batch tests do
    monkeypatch.setattr(scan_dialog, "save_batch_draft",
                        lambda draft, c, settings=None, batch_id=None: save_batch_draft(draft, c, batch_id=batch_id))
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    try:
        app = _App(conn, db, root)
        plan = plan_job(conn, folder_ids=[folder], options=JobOptions())
        app._chrome_scan_open_window(plan, [folder], [], False)
        dialog = app._chrome_scan_window
        assert len(dialog.ticked) == 4  # every candidate up to the cap
        dialog.tick_indices([3], False)  # untick «dani»
        dialog.confirm_var.set(True)  # review before saving the batch
        dialog.start_bridge()
        bridge = dialog.bridge
        assert bridge is not None and dialog.close_button.instate(["disabled"])
        job = bridge.job
        assert [a["username"] for a in job["accounts"]] == ["ana", "bea", "cris"]

        progress = {"job_id": job["job_id"], "index": 1, "total": 3, "username": "ana", "status": "OK",
                    "account": {"username": "ana", "status": "OK", "urls": [post(NEW_POST)],
                                "stories": {"downloaded": 1, "skipped": 0}}}
        assert _post(bridge, "/progress", progress) == 200
        _pump(root, lambda: load_rows(conn, dialog.scan_job_id)[0].status == "OK")
        assert load_rows(conn, dialog.scan_job_id)[0].status == "OK"  # stored at once…
        assert dialog.rows[0].status == QUEUED  # …but the table is redrawn only at the end

        partial = {"schema": "ig-scan-result/1", "job_id": job["job_id"], "aborted": "user_stop",
                   "accounts": [progress["account"],
                                {"username": "bea", "status": "ERROR",
                                 "notes": ["Job detenido antes de terminar esta cuenta"]}]}
        assert _post(bridge, "/result", partial) == 200
        _pump(root, lambda: dialog.bridge is None)
        statuses = {r.username: r.status for r in dialog.rows}
        assert statuses == {"ana": "OK", "bea": PENDING, "cris": PENDING, "dani": PENDING}
        assert dialog.status.get().startswith("■") and dialog.batch_box.winfo_manager() == "grid"
        assert not dialog.close_button.instate(["disabled"])

        dialog.create_batch()
        batch_id = dialog.batch_id
        assert batch_id is not None
        assert {r.username: r.batch_name for r in dialog.rows}["ana"]
        dialog.open_batch()
        assert app.loaded == [batch_id]
        scan_job_id = dialog.scan_job_id
        dialog.on_close()

        # reopen the saved job: the pending ticked ones come back ticked
        app._chrome_scan_open_saved(scan_job_id)
        again = app._chrome_scan_window
        names = {r.account_id: r.username for r in again.rows}
        assert sorted(names[i] for i in again.ticked) == ["bea", "cris"]
        assert again.start_button.cget("text") == t("chrome.continue_start")
        again.on_close()
    finally:
        root.destroy()


def test_catalog_list_mode_gives_every_selected_account() -> None:
    """The list view selects several accounts with Ctrl/Shift, like the tree (feat-gui-50)."""

    from ig_orchestrator.gui.library.catalog_advanced import CatalogAdvancedMixin

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    try:
        app = CatalogAdvancedMixin()
        app.catalog_view_mode = "list"
        app.catalog_list = tk.Listbox(root, selectmode=tk.EXTENDED, exportselection=False)
        for name in ("ana", "bea", "cris"):
            app.catalog_list.insert(tk.END, name)
        app.catalog_list.selection_set(0)
        app.catalog_list.selection_set(2)
        assert app._selected_catalog_usernames() == ["ana", "cris"]
    finally:
        root.destroy()


def test_window_opens_chrome_when_asked_to_connect_by_itself(env, monkeypatch) -> None:
    conn, db, folder, _ids = env
    from ig_orchestrator.chrome_scan import launch

    codes: list[str] = []
    monkeypatch.setattr(launch, "open_scan_tab", lambda code: codes.append(code) or True)
    launch.save_flag(conn, launch.AUTO_CONNECT_SETTING, True)
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    try:
        app = _App(conn, db, root)
        app._chrome_scan_open_window(plan_job(conn, folder_ids=[folder], options=JobOptions()), [folder], [], False)
        dialog = app._chrome_scan_window
        dialog.start_bridge()
        assert codes == [dialog.bridge.link_code]
        dialog.disconnect()
        dialog.window.destroy()
    finally:
        root.destroy()


def test_window_offers_what_another_instance_downloaded(env) -> None:
    conn, db, folder, _ids = env
    conn.execute("INSERT INTO remote_downloaded VALUES ('inst1', 'ana', ?)", (str(NEW_POST),))
    conn.commit()
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    try:
        app = _App(conn, db, root)
        app._chrome_scan_open_window(plan_job(conn, folder_ids=[folder], options=JobOptions()), [folder], [], False)
        dialog = app._chrome_scan_window
        dialog.tick_indices([1, 2, 3], False)  # only «ana»
        dialog.confirm_var.set(True)
        dialog.apply_scan_result({"schema": "ig-scan-result/1", "aborted": None,
                                  "accounts": [{"username": "ana", "status": "OK", "urls": [post(NEW_POST)]}]})
        assert dialog.elsewhere_check.winfo_manager() == "pack" and "1" in dialog.elsewhere_check.cget("text")
        dialog.window.destroy()
    finally:
        root.destroy()
