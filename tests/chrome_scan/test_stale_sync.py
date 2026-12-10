"""feat-gui-49: «Sincronizar con disco» of the Chrome scan dialog re-reads only the stale accounts."""

from __future__ import annotations

import threading
import time
import tkinter as tk
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.job import plan_job
from ig_orchestrator.chrome_scan.stale_sync import (
    CANCELLED,
    FAILED,
    OK,
    PARTIAL,
    REASON_BUSY,
    REASON_OFFLINE,
    REASON_OTHER,
    REASON_PROCESS,
    SyncOutcome,
    outcome_from_error,
    outcome_from_report,
    refresh_plan,
    stale_account_ids,
    sync_stale_accounts,
)
from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.chrome_scan.mixin import ChromeScanMixin
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.library.fsops import FsOperationService
from ig_orchestrator.library.scanner import ScanError, ScanReport

OLD = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
FRESH = datetime.now(timezone.utc).isoformat()


def _img(media_id: int, owner: int = 5000) -> str:
    return f"2026-03-01 10.00.00 {media_id}_{owner}.jpg"


def _put(lib: Path, rel: str, name: str) -> None:
    target = lib / rel.replace("\\", "/") / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"x")


@pytest.fixture()
def env(tmp_path: Path):
    """Library on a temp dir: stale1/stale2 (index 30 days old), fresh (index today)."""

    lib = tmp_path / "4K Stogram"
    for name, media in (("stale1", 101), ("stale2", 202), ("fresh", 303)):
        _put(lib, f"00.MODELS\\{name}", _img(media))
    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    conn.execute("UPDATE path_roots SET path = ? WHERE code = 'LIBRARY'", (str(lib),))
    fs = FsOperationService(conn)
    folder = fs.ensure_folder_rows("00.MODELS")
    ids: dict[str, int] = {}
    for name, media, indexed in (("stale1", 101, OLD), ("stale2", 202, OLD), ("fresh", 303, FRESH)):
        account_id = conn.execute(
            "INSERT INTO catalog_accounts (username, instagram_user_id, folder_id, status_id, is_favorite,"
            " created_at, updated_at, rel_path, posts_count, last_media_at)"
            " VALUES (?, '5000', ?, 1, 1, 'x', 'x', ?, 1, '2026-03-01 10:00:00')",
            (name, folder, f"00.MODELS\\{name}"),
        ).lastrowid
        conn.execute(
            "INSERT INTO media_index_state (account_id, kind, items, max_media_id, indexed_at, source)"
            " VALUES (?, 0, 1, ?, ?, 'import')",
            (account_id, media, indexed),
        )
        ids[name] = int(account_id)
    conn.commit()
    yield conn, db, lib, ids, folder
    conn.close()


def _state(conn, account_id: int) -> str:
    return str(conn.execute(
        "SELECT indexed_at FROM media_index_state WHERE account_id = ? AND kind = 0", (account_id,)
    ).fetchone()[0])


def test_only_the_stale_accounts_are_synced_and_the_warning_goes_away(env) -> None:
    conn, db, _lib, ids, folder = env
    plan = plan_job(conn, folder_ids=[folder])
    assert sorted(stale_account_ids(plan)) == sorted([ids["stale1"], ids["stale2"]])
    fresh_before = _state(conn, ids["fresh"])
    seen: list[int] = []

    worker = connect(db)
    try:
        report = sync_stale_accounts(worker, stale_account_ids(plan), progress=lambda done, total: seen.append(done))
    finally:
        worker.close()

    assert report.scope == "ACCOUNTS" and report.accounts_checked == 2
    assert seen[-1] == 2  # progress reaches the total
    assert _state(conn, ids["fresh"]) == fresh_before  # not touched: not stale
    assert _state(conn, ids["stale1"]) > OLD and _state(conn, ids["stale2"]) > OLD
    refresh_plan(conn, plan, folder_ids=[folder], account_ids=[], favorites=False)
    assert plan.stale == []
    outcome = outcome_from_report(report, 2, plan)
    assert outcome.status == OK and outcome.checked == 2


def test_unchanged_folders_are_re_read_anyway(env) -> None:
    """An incremental sync skips folders whose mtime did not change; ACCOUNTS must not."""

    conn, db, _lib, ids, _folder = env
    worker = connect(db)
    try:
        sync_stale_accounts(worker, [ids["stale1"]])
        conn.execute("UPDATE media_index_state SET indexed_at = ? WHERE account_id = ?", (OLD, ids["stale1"]))
        conn.commit()
        report = sync_stale_accounts(worker, [ids["stale1"]])
    finally:
        worker.close()
    assert report.dirs_listed >= 1
    assert _state(conn, ids["stale1"]) > OLD


def test_missing_folder_is_partial_with_the_account_still_stale(env) -> None:
    conn, db, lib, ids, folder = env
    (lib / "00.MODELS" / "stale2" / _img(202)).unlink()
    (lib / "00.MODELS" / "stale2").rmdir()
    plan = plan_job(conn, folder_ids=[folder])
    worker = connect(db)
    try:
        report = sync_stale_accounts(worker, stale_account_ids(plan))
    finally:
        worker.close()
    refresh_plan(conn, plan, folder_ids=[folder], account_ids=[], favorites=False)
    outcome = outcome_from_report(report, 2, plan)
    assert outcome.status == PARTIAL
    assert outcome.still_stale == ["stale2"] and outcome.missing == 1


def test_cancelled_sync(env) -> None:
    conn, db, _lib, ids, folder = env
    plan = plan_job(conn, folder_ids=[folder])
    cancel = threading.Event()
    cancel.set()
    worker = connect(db)
    try:
        report = sync_stale_accounts(worker, stale_account_ids(plan), cancel_event=cancel)
    finally:
        worker.close()
    assert outcome_from_report(report, 2, plan).status == CANCELLED


def test_favorites_refresh_keeps_the_favorite_cap(env) -> None:
    conn, _db, _lib, _ids, _folder = env
    plan = plan_job(conn, favorites=True)
    assert plan.options.max_accounts == 3
    conn.execute("UPDATE catalog_accounts SET is_favorite = 0 WHERE username = 'fresh'")
    conn.commit()
    refresh_plan(conn, plan, folder_ids=[], account_ids=[], favorites=True)
    assert len(plan.candidates) == 2 and plan.account_limit == 2 and plan.options.max_accounts == 2


def test_errors_are_classified_for_the_hints() -> None:
    assert outcome_from_error(ScanError("La biblioteca (G:) no esta disponible: no se puede sincronizar"), 3).reason == REASON_OFFLINE
    assert outcome_from_error(ScanError("Ya hay una sincronizacion en curso"), 3).reason == REASON_BUSY
    other = outcome_from_error(OSError("disk on fire"), 3)
    assert other.status == FAILED and other.reason == REASON_OTHER and other.message == "disk on fire"


def test_partial_when_the_scan_had_read_errors(env) -> None:
    conn, _db, _lib, _ids, folder = env
    plan = plan_job(conn, folder_ids=[folder])
    report = ScanReport("ACCOUNTS", accounts_checked=2, errors=1)
    assert outcome_from_report(report, 2, plan).status == PARTIAL


@pytest.mark.parametrize(
    "outcome, expected, hint",
    [
        (SyncOutcome(OK, requested=2, checked=2, seconds=0.4), "chrome.sync_ok", None),
        (SyncOutcome(CANCELLED, requested=2, checked=1), "chrome.sync_cancelled", None),
        (SyncOutcome(FAILED, requested=2, reason=REASON_OFFLINE), "chrome.sync_failed", "chrome.sync_hint_offline"),
        (SyncOutcome(FAILED, requested=2, reason=REASON_BUSY), "chrome.sync_failed", "chrome.sync_hint_busy"),
        (SyncOutcome(FAILED, requested=2, reason=REASON_PROCESS), "chrome.sync_failed", "chrome.sync_hint_process"),
        (SyncOutcome(FAILED, requested=2, reason=REASON_OTHER, message="boom"), "chrome.sync_failed", "chrome.sync_hint_other"),
        (SyncOutcome(PARTIAL, requested=2, checked=2, still_stale=["x"], missing=1), "chrome.sync_partial", "chrome.sync_hint_partial"),
    ],
)
def test_outcome_text_always_says_what_happened_and_what_to_do(outcome, expected, hint) -> None:
    text, colour = ChromeScanMixin._chrome_sync_outcome_text(outcome)
    head = t(expected, checked=outcome.checked, count=outcome.requested, seconds=f"{outcome.seconds:.1f}",
             error=outcome.message or t(f"chrome.sync_reason.{outcome.reason}"))
    assert text.startswith(head)
    if hint:
        assert t(hint) in text
    assert colour.startswith("#")


# ------------------------------------------------------------------ dialog (real Tk)
class _Runner:
    def is_running(self) -> bool:
        return False


class _App(ChromeScanMixin):
    def __init__(self, conn, db: Path, root: tk.Tk) -> None:
        self.connection = conn
        self.root = root
        self.settings = type("S", (), {"sqlite_gui_db_path": str(db)})()
        self.process_runner = _Runner()
        self.console: list[str] = []
        self.reloaded = 0

    def _write_console(self, text: str) -> None:
        self.console.append(text)

    def _fsops_online(self) -> bool:
        return True

    def _reload_catalog(self) -> None:
        self.reloaded += 1


def _walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from _walk(child)


def _button(window, text):
    return next(w for w in _walk(window) if w.winfo_class() == "TButton" and w.cget("text") == text)


def test_dialog_stays_open_disables_controls_and_hides_the_warning(env) -> None:
    conn, db, _lib, _ids, folder = env
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    try:
        app = _App(conn, db, root)
        plan = plan_job(conn, folder_ids=[folder])
        app._chrome_scan_dialog(plan, [folder], [], False)
        window = next(w for w in root.winfo_children() if isinstance(w, tk.Toplevel))
        root.update()
        stale = t("chrome.stale", count=2, days=7)
        assert any(str(root.globalgetvar(str(w.cget("textvariable")))) == stale
                   for w in _walk(window) if w.winfo_class() == "TLabel" and w.cget("textvariable"))
        generate = _button(window, t("chrome.generate"))
        _button(window, t("chrome.sync")).invoke()
        assert generate.instate(["disabled"])  # busy: the rest of the dialog is disabled
        deadline = time.time() + 20
        while app._scan_running and time.time() < deadline:
            root.update()
            time.sleep(0.05)
        root.update()
        assert window.winfo_exists()  # the dialog did not close
        assert not generate.instate(["disabled"])
        assert plan.stale == []
        labels = [w for w in _walk(window) if w.winfo_class() == "Label"]
        status = str(root.globalgetvar(str(labels[0].cget("textvariable"))))
        assert status.startswith("✔")
        stale_label = next(w for w in _walk(window) if w.winfo_class() == "TLabel" and w.cget("textvariable")
                           and str(root.globalgetvar(str(w.cget("textvariable")))) == stale)
        assert not stale_label.winfo_ismapped()
        assert app.reloaded == 1
    finally:
        root.destroy()
