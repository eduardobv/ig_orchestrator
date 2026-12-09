"""feat-run-41: live status bar text, progress colours and ETA of a run."""

from __future__ import annotations

from pathlib import Path

from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
from ig_orchestrator.gui.batch_draft_service import save_batch_draft
from ig_orchestrator.gui.batch_resume_service import activate_draft_batch
from ig_orchestrator.gui.run.run_monitor import (
    DEFAULT_COLORS,
    RunMonitor,
    RunSnapshot,
    build_status_text,
    format_duration,
    load_progress_colors,
    run_config_lines,
    save_progress_colors,
)
from ig_orchestrator.orchestration.run_settings import load_run_settings
from ig_orchestrator.settings import Settings


def _batch(tmp_path: Path):
    db = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    draft = BatchDraft(
        batch_name="b",
        default_start_now_date="2026-01-01",
        accounts=[
            AccountDraft(username="ana", urls=[f"https://www.instagram.com/reel/a{i}/" for i in range(4)]),
            AccountDraft(username="bea", urls=["https://www.instagram.com/reel/b1/"]),
        ],
    )
    batch_id = save_batch_draft(draft, conn).batch.id
    activate_draft_batch(conn, batch_id)
    return conn, batch_id


def _run_settings(conn):
    base = Path("x")
    env = Settings(
        telegram_api_id=1,
        telegram_api_hash="h",
        telethon_session_name="s",
        telegram_download_bot_username="@b",
        telegram_desktop_download_folder=base / "tg",
        working_folder=base / "work",
        reports_folder=base / "reports",
        sqlite_db_path=base / "x.db",
        max_retries=5,
        retry_base_seconds=90,
        retry_max_seconds=900,
        download_wait_timeout_seconds=300,
        download_stable_seconds=10,
    )
    return load_run_settings(conn, env)


def _set(conn, username: str, index: int, status: str, retries: int = 0) -> int:
    job_id = conn.execute(
        "SELECT j.id FROM url_jobs j JOIN accounts a ON a.id = j.account_id "
        "WHERE a.username = ? ORDER BY j.id LIMIT 1 OFFSET ?",
        (username, index),
    ).fetchone()[0]
    conn.execute("UPDATE url_jobs SET status = ?, retries = ? WHERE id = ?", (status, retries, job_id))
    conn.commit()
    return job_id


def test_format_duration() -> None:
    assert format_duration(None) == "--"
    assert format_duration(42) == "42s"
    assert format_duration(125) == "2m 05s"
    assert format_duration(660) == "11m"
    assert format_duration(5160) == "1h 26m"


def test_status_text_matches_the_requested_layout() -> None:
    snap = RunSnapshot("sophiie_xdt", 5, 0.5, 115, 0, False, 5160, 20, "ok")
    assert build_status_text(snap) == (
        "sophiie_xdt - 5 restantes - Bot[115] | Tiempo restante batch: 1h 26m - Porcentaje descargado: 20%"
    )
    snap = RunSnapshot("sophiie_xdt", 1, 0.9, 40, 5, True, 60, 98, "ok")
    assert build_status_text(snap).startswith("sophiie_xdt - 1 restantes - Http[5] Bot[40] |")


def test_progress_colors_roundtrip_and_defaults(tmp_path: Path) -> None:
    conn, _ = _batch(tmp_path)
    assert load_progress_colors(conn) == DEFAULT_COLORS
    assert set(DEFAULT_COLORS) == {"ok"}  # only the light-green highlight remains
    for key in ("warn", "error"):  # values stored by older versions are dropped on save
        conn.execute("INSERT INTO app_settings (key, value, value_type, updated_at) VALUES (?, '#000000', 'TEXT', 'x')", (f"gui.progress_color.{key}",))
    save_progress_colors(conn, {"ok": "#112233"})
    colors = load_progress_colors(conn)
    assert colors == {"ok": "#112233"}
    assert conn.execute("SELECT COUNT(*) FROM app_settings WHERE key IN ('gui.progress_color.warn','gui.progress_color.error')").fetchone()[0] == 0
    save_progress_colors(conn, dict(DEFAULT_COLORS))
    assert load_progress_colors(conn) == DEFAULT_COLORS
    conn.close()


def test_snapshot_bar_percent_and_tone(tmp_path: Path) -> None:
    conn, batch_id = _batch(tmp_path)
    monitor = RunMonitor(conn, batch_id, _run_settings(conn))
    monitor.set_current("ana")

    first = monitor.snapshot()
    assert (first.account_remaining, first.account_fraction, first.percent, first.tone) == (4, 0.0, 0, "ok")

    _set(conn, "ana", 0, "COMPLETED")
    _set(conn, "ana", 1, "COMPLETED")
    half = monitor.snapshot()
    assert half.account_fraction == 0.5 and half.account_remaining == 2
    assert half.percent == 40  # 2 of the 5 URLs of the run

    _set(conn, "ana", 2, "RETRY_PENDING", retries=1)
    assert monitor.snapshot().tone == "warn"
    _set(conn, "ana", 3, "FAILED_FINAL", retries=3)
    assert monitor.snapshot().tone == "error"
    conn.close()


def test_baseline_failures_do_not_start_the_run_in_red(tmp_path: Path) -> None:
    conn, batch_id = _batch(tmp_path)
    _set(conn, "ana", 0, "FAILED_FINAL", retries=3)
    monitor = RunMonitor(conn, batch_id, _run_settings(conn))
    monitor.set_current("ana")
    assert monitor.snapshot().tone == "ok"
    conn.close()


def test_account_scope_only_counts_the_selected_accounts(tmp_path: Path) -> None:
    conn, batch_id = _batch(tmp_path)
    bea = conn.execute("SELECT id FROM accounts WHERE username = 'bea'").fetchone()[0]
    monitor = RunMonitor(conn, batch_id, _run_settings(conn), account_ids=frozenset({bea}))
    monitor.set_current("bea")
    assert monitor.initial_open == 1
    _set(conn, "bea", 0, "COMPLETED")
    snap = monitor.snapshot()
    assert snap.percent == 100 and snap.account_remaining == 0
    conn.close()


def test_bot_and_http_counters_accumulate_over_the_batch(tmp_path: Path) -> None:
    from ig_orchestrator.http_fallback.store import ensure_http_fallback_schema, record_http_download

    conn, batch_id = _batch(tmp_path)
    monitor = RunMonitor(conn, batch_id, _run_settings(conn))
    _set(conn, "ana", 0, "COMPLETED")
    _set(conn, "ana", 1, "COMPLETED")
    http_job = _set(conn, "ana", 2, "COMPLETED")
    ensure_http_fallback_schema(conn)
    record_http_download(conn, http_job, 1)
    snap = monitor.snapshot()
    assert (snap.bot_count, snap.http_count) == (2, 1)
    conn.close()


def test_estimate_uses_config_and_final_summary_reads_sqlite(tmp_path: Path) -> None:
    conn, batch_id = _batch(tmp_path)
    run = _run_settings(conn)
    monitor = RunMonitor(conn, batch_id, run)
    estimate = monitor.estimate_seconds()
    assert estimate is not None and estimate > 5 * run.between_urls_seconds
    lines = run_config_lines(run)
    assert lines[0] == f"- Pausa entre URLs (s) = {run.between_urls_seconds}"
    assert all(line.startswith("- ") and " = " in line for line in lines)

    for index in range(4):
        _set(conn, "ana", index, "COMPLETED")
    lines = RunMonitor(conn, batch_id, run, account_ids=frozenset({1})).final_summary()
    assert lines[-1].startswith(f"Batch {batch_id}: ")
    assert "cuentas completas" in lines[-1]
    conn.close()


def test_write_console_without_stamp_keeps_the_text_untouched() -> None:
    from types import SimpleNamespace

    from ig_orchestrator.gui.chrome.statusbar import StatusBarMixin

    captured: list[str] = []
    stub = SimpleNamespace(log_window=SimpleNamespace(append=captured.append), console=None)
    StatusBarMixin._write_console(stub, "- Pausa entre URLs (s) = 10\n", stamp=False)
    StatusBarMixin._write_console(stub, "Configuración:\n")
    assert captured[0] == "- Pausa entre URLs (s) = 10\n"
    assert captured[1].endswith(" Configuración:\n") and captured[1][:4].isdigit()
