"""feat-gui-37: «Completar por bot…», «Parar ejecución cuenta» and the status-bar counters."""

from __future__ import annotations

import dataclasses
import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.batch_accounts.account_actions import AccountActionsMixin
from ig_orchestrator.gui.batch_accounts.bot_complete_actions import BotCompleteMixin, failure_label
from ig_orchestrator.gui.batch_resume_service import AccountRuntimeProgress, mark_accounts_renamed
from ig_orchestrator.gui.batches.bot_complete import list_failed_candidates, reset_failed_urls
from ig_orchestrator.gui.shared.helpers import _RUN_STOP_RE, _URL_RESULT_RE

from tests.gui.test_bot_complete import build  # type: ignore

LOCALES = Path(__file__).resolve().parents[2] / "src" / "ig_orchestrator" / "gui" / "shared" / "locales"


def runtime(*, failed: int = 3, status: str = "COMPLETED", account_id: int = 1) -> AccountRuntimeProgress:
    return AccountRuntimeProgress(account_id, "alice", status, 5, 2, 0, 0, failed, False)


class Host(AccountActionsMixin, BotCompleteMixin):
    def __init__(self, runtimes, *, running=False, account_run=False, readonly=False) -> None:
        self.connection = None
        self._runtimes = runtimes
        self.process_runner = SimpleNamespace(is_running=lambda: running)
        self.account_run_ids = frozenset({1}) if account_run else None
        self.active_process_kind = "batch" if running else None
        self.history_readonly = readonly
        self.active_batch_id = 1
        self.console: list[str] = []
        self.status: list[str] = []
        self.cancelled = False
        self.cancel_requested = False
        self.run_monitor = None
        self._run_notice = ""
        self.scheduled: list = []
        self.root = SimpleNamespace(after=lambda delay, fn: self.scheduled.append(fn))
        self.offers: list[tuple] = []

    def _offer_publish_update(self, batch_id, username) -> None:
        self.offers.append((batch_id, username))

    def _is_main_instance(self) -> bool:
        return False  # a WORKER: the new actions must not need MAIN

    def _selected_runtimes(self):
        return [(r.username, r) for r in self._runtimes]

    def _write_console(self, text: str, **_kwargs) -> None:
        self.console.append(text)

    def _set_status(self, text: str) -> None:
        self.status.append(text)

    def _cancel_process(self) -> None:
        self.cancelled = True


def test_bot_complete_is_enabled_on_any_instance_for_accounts_with_failed_urls() -> None:
    assert Host([runtime()])._account_action_states().bot_complete is True  # WORKER, no MAIN needed
    assert Host([runtime(failed=0)])._account_action_states().bot_complete is False
    assert Host([runtime(), runtime(account_id=2)])._account_action_states().bot_complete is False
    assert Host([runtime()], running=True)._account_action_states().bot_complete is False
    assert Host([runtime()], readonly=True)._account_action_states().bot_complete is False


def test_stop_covers_the_bot_account_run_and_the_http_completion() -> None:
    assert Host([runtime()])._account_action_states().stop is False  # nothing running

    bot = Host([runtime()], running=True, account_run=True)
    assert bot._account_action_states().stop is True
    bot._stop_selected_accounts_run()
    assert bot.cancelled is True

    release = threading.Event()
    worker = threading.Thread(target=release.wait, daemon=True)
    worker.start()
    try:
        http = Host([runtime()])
        http._complete_http_thread = worker
        http._complete_http_cancel = threading.Event()
        assert http._account_action_states().stop is True
        assert http._account_action_states().bot_complete is False  # one completion at a time
        http._stop_selected_accounts_run()
        assert http._complete_http_cancel.is_set() and http.cancelled is False
    finally:
        release.set()
        worker.join(1)


def test_status_line_counts_ok_media_not_found_and_other() -> None:
    host = Host([runtime()])
    host._bot_complete_ctx = {
        "account_id": 1, "username": "alice", "batch_id": 1, "job_ids": [1, 2, 3, 4], "total": 4,
        "done": 0, "ok": 0, "not_found": 0, "other": 0, "last": "", "stopped_at": 0,
    }
    for line in (
        "[GUI_URL_RESULT] alice: OK",
        "[GUI_URL_RESULT] alice: FAIL MEDIA_NOT_FOUND_OR_UNAVAILABLE",
        "[GUI_URL_RESULT] alice: FAIL NO_BOT_RESPONSE",
        "[GUI_URL_RESULT] bob: OK",  # another account: ignored
        "[GUI_URL_RESULT] alice: FAIL MEDIA_NOT_FOUND_OR_UNAVAILABLE retry",
    ):
        host._handle_url_result(_URL_RESULT_RE.search(line))

    ctx = host._bot_complete_ctx
    assert (ctx["done"], ctx["ok"], ctx["not_found"], ctx["other"], ctx["last"]) == (3, 1, 2, 1, "media not found")
    assert "media not found 2" in host.status[-1] and "ok 1" in host.status[-1]
    assert "3/4" in host._run_notice
    host._handle_run_stop(int(_RUN_STOP_RE.search("[GUI_RUN_STOP] 3").group("count")))
    assert ctx["stopped_at"] == 3 and "3" in host._run_notice


def test_failure_label() -> None:
    assert failure_label("MEDIA_NOT_FOUND_OR_UNAVAILABLE") == "media not found"
    assert failure_label("NO_BOT_RESPONSE") == "no bot response"
    assert failure_label(None) == "error"


def test_finish_closes_the_run_and_reports(tmp_path: Path) -> None:
    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    with connect(db) as conn:
        batch_id, account_id = build(conn, batch_status="AWAITING_RENAME", account_status="COMPLETED")
        mark_accounts_renamed(conn, batch_id=batch_id, account_ids=[account_id])
        ids = [c.job_id for c in list_failed_candidates(conn, account_id)]
        reset_failed_urls(conn, batch_id=batch_id, account_id=account_id, job_ids=ids)
        conn.execute("UPDATE url_jobs SET status = 'COMPLETED' WHERE id = ?", (ids[0],))  # run got one
        conn.commit()
        host = Host([runtime()])
        host.connection = conn
        host._bot_complete_ctx = {
            "account_id": account_id, "username": "alice", "batch_id": batch_id, "job_ids": ids, "total": 2,
            "done": 1, "ok": 1, "not_found": 0, "other": 0, "last": "ok", "stopped_at": 3,
        }

        host._finish_bot_complete()

        assert host._bot_complete_ctx is None
        assert "@alice" in host._bot_complete_summary and "1" in host._bot_complete_summary
        assert any("Por renombrar" in line for line in host.console)  # renamed account reopened
        assert conn.execute("SELECT status FROM url_jobs WHERE id = ?", (ids[1],)).fetchone()[0] == "FAILED_FINAL"
        assert len(host.scheduled) == 1  # feat-gui-38: the publish-update offer is scheduled, not blocking
        host.scheduled[0]()
        assert host.offers == [(batch_id, "alice")]
        host._finish_bot_complete()  # idempotent


def test_new_locale_keys_exist_in_both_languages() -> None:
    es = json.loads((LOCALES / "es.json").read_text(encoding="utf-8"))
    en = json.loads((LOCALES / "en.json").read_text(encoding="utf-8"))
    wanted = {k for k in es if k.startswith("botc.")} | {"acct.stop.http_requested"}
    assert len(wanted) > 12 and wanted <= set(en)
    assert dataclasses.is_dataclass(AccountRuntimeProgress)
    with pytest.raises(KeyError):
        en["botc.missing"]


def test_http_only_command_flags() -> None:
    from ig_orchestrator.gui.run.process_runner import build_run_continue_command

    plain = build_run_continue_command(5)
    assert "--http-only" not in plain
    command = build_run_continue_command(
        5, account_ids=frozenset({7}), http_only=True, http_interval=2.5, http_limit=10
    )
    assert "--http-only" in command
    assert command[command.index("--http-interval") + 1] == "2.5"
    assert command[command.index("--http-limit") + 1] == "10"
    assert command[command.index("--accounts") + 1] == "7"
