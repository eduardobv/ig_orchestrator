"""feat-gui-66: plan of the new-accounts scan and the check boxes of «Posibles cuentas a seguir»."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ig_orchestrator.chrome_scan.feed import CandidateAccount, set_candidate_status
from ig_orchestrator.chrome_scan.newaccounts import (
    DEFAULT_PATH,
    MAX_ACCOUNTS,
    NEWSCAN_JOB_SCHEMA,
    NewScanError,
    NewScanOptions,
    can_tick,
    load_default_path,
    plan_from_candidates,
    save_default_path,
    save_newscan_job_file,
    tick_by_default,
)
from ig_orchestrator.chrome_scan.speed import DEFAULT_PROFILES
from ig_orchestrator.db import connect, init_gui_database


def cand(name: str, status: str = "APPROVED", origin: str = "UNKNOWN") -> CandidateAccount:
    return CandidateAccount(name, status, 1, False, "", "2026-01-01", "2026-01-01", "", origin)


@pytest.fixture()
def conn(tmp_path):
    path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(path)
    connection = connect(path)
    yield connection
    connection.close()


def test_who_can_be_ticked() -> None:
    assert can_tick(cand("a", "NEW")) and can_tick(cand("a", "APPROVED"))
    assert not can_tick(cand("a", "DISMISSED")) and not can_tick(cand("a", "RENAMED"))
    assert tick_by_default(cand("a", "NEW"))
    assert not tick_by_default(cand("a", "NEW", "CATALOG"))  # already in the app: warn, do not tick by default
    assert can_tick(cand("a", "NEW", "CATALOG"))  # but the user may still tick it


def test_plan_job_dict_and_default_path() -> None:
    options = NewScanOptions.from_profile(DEFAULT_PROFILES["intense"], max_pages=50)
    plan = plan_from_candidates([cand("ana"), cand("Bea"), cand("ANA"), cand("x", "DISMISSED")], options=options)
    assert [a.username for a in plan.accounts] == ["ana", "Bea"]  # repeated and dismissed dropped
    data = plan.to_dict()
    assert data["schema"] == NEWSCAN_JOB_SCHEMA == "ig-newscan-job/1"
    assert data["job_id"].endswith("-newscan")
    assert data["accounts"] == [{"username": "ana", "path": DEFAULT_PATH}, {"username": "Bea", "path": DEFAULT_PATH}]
    assert data["options"] == {
        "max_pages": 50,
        "delay_between_accounts_s": [10, 25],
        "delay_between_steps_ms": [1500, 3500],
        "speed_mode": "intense",
    }


def test_paths_per_account_and_for_all() -> None:
    plan = plan_from_candidates([cand("ana"), cand("bea")], default_path=r"D:\Nuevas")
    plan.set_path("BEA", r"E:\Otra")
    assert [a.path for a in plan.accounts] == [r"D:\Nuevas", r"E:\Otra"]
    plan.set_all_paths("  ")
    assert {a.path for a in plan.accounts} == {DEFAULT_PATH}
    plan.set_path("ana", "")
    assert plan.accounts[0].path == DEFAULT_PATH


def test_cap_and_validation() -> None:
    with pytest.raises(NewScanError):
        plan_from_candidates([])
    with pytest.raises(NewScanError):
        plan_from_candidates([cand("bad name!")])
    many = [cand(f"user{i}") for i in range(MAX_ACCOUNTS + 1)]
    with pytest.raises(NewScanError):
        plan_from_candidates(many)
    assert len(plan_from_candidates(many[:MAX_ACCOUNTS]).accounts) == MAX_ACCOUNTS


def test_max_pages_is_clamped() -> None:
    assert NewScanOptions(max_pages=0).clamped().max_pages == 1
    assert NewScanOptions(max_pages=10**9).clamped().max_pages == 5000


def test_default_path_setting_roundtrip(conn) -> None:
    assert load_default_path(conn) == DEFAULT_PATH == r"G:\4K Stogram\02.NEWS"
    save_default_path(conn, r"D:\Mis nuevas")
    assert load_default_path(conn) == r"D:\Mis nuevas"
    save_default_path(conn, "   ")
    assert load_default_path(conn) == DEFAULT_PATH


def test_job_file_is_written(tmp_path: Path) -> None:
    plan = plan_from_candidates([cand("ana")])
    path, text = save_newscan_job_file(plan, tmp_path / "chrome_jobs")
    assert path.name == f"{plan.job_id}.json" and json.loads(path.read_text(encoding="utf-8")) == json.loads(text)


def test_candidates_window_checkboxes(tmp_path: Path, tk_root, monkeypatch) -> None:
    from tests.chrome_scan.test_feed_gui import _App, _candidates, _db
    from ig_orchestrator.gui.chrome_scan.candidates_dialog import CandidatesDialog
    from ig_orchestrator.gui.chrome_scan.table import TICK_NONE, TICK_OFF, TICK_ON

    path, db_conn, _ids = _db(tmp_path)
    _candidates(db_conn)
    set_candidate_status(db_conn, ["tercera"], "DISMISSED")
    app = _App(db_conn, path, tk_root)
    dialog = CandidatesDialog(app)
    dialog.filter_var.set("ALL")
    dialog.reload()
    names = {a.username: str(i) for i, a in enumerate(dialog.accounts)}
    tick = lambda name: dialog.tree.set(names[name], "tick")  # noqa: E731
    assert tick("nova") == TICK_OFF and tick("tercera") == TICK_NONE
    assert "disabled" in dialog.scan_button.state()

    dialog.toggle_tick(int(names["nova"]))
    assert tick("nova") == TICK_ON and "disabled" not in dialog.scan_button.state()
    dialog.toggle_tick(int(names["tercera"]))  # dismissed: refused
    assert tick("tercera") == TICK_NONE and "tercera" not in dialog.ticked
    assert dialog.tree.selection() == ()  # ticking does not select the row

    dialog.untick_all()
    dialog.tick_visible()
    assert dialog.ticked == {"nova", "otra"}
    dialog.filter_var.set("DISMISSED")
    dialog.reload()  # ticks survive a reload / filter change
    assert dialog.ticked == {"nova", "otra"}

    dialog.start_scan()
    jobs = list((path.parent / "chrome_jobs").glob("*-newscan.json"))
    assert len(jobs) == 1
    assert [a["username"] for a in json.loads(jobs[0].read_text(encoding="utf-8"))["accounts"]] == ["nova", "otra"]
    assert dialog.status.get() == t_saved(jobs[0])
    dialog.on_close()
    db_conn.close()


def t_saved(path: Path) -> str:
    from ig_orchestrator.gui.i18n import t

    return t("cand.scan_saved", count=2, path=str(path))
