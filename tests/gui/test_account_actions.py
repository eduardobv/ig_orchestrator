"""feat-run-40: right-click Run / Stop / Rename on the accounts of a batch."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

from ig_orchestrator.cli.main import _parse_account_ids
from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.db.instances_repository import Instance, InstanceRepository
from ig_orchestrator.gui.batch_accounts.account_actions import (
    AccountActionsMixin,
    RenameScope,
    rename_eligible,
    runnable_accounts,
)
from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
from ig_orchestrator.gui.batch_draft_service import save_batch_draft
from ig_orchestrator.gui.batch_resume_service import (
    AccountRuntimeProgress,
    activate_draft_batch,
    get_account_runtime_progress,
    list_renamed_usernames,
    mark_accounts_renamed,
)
from ig_orchestrator.gui.process_runner import build_run_continue_command
from ig_orchestrator.gui.shared.helpers import _account_display_status
from ig_orchestrator.models import AccountStatus, UrlJobStatus
from ig_orchestrator.orchestration import BatchOrchestratorConfig

from tests.orchestration.test_batch_orchestrator import (
    FakeAccountOrchestrator,
    _batch_orchestrator,
    _create_account,
    _create_job,
    _stored_batch,
)


def _runtime(status: str, *, renamed: bool = False, account_id: int = 1, name: str = "a") -> AccountRuntimeProgress:
    return AccountRuntimeProgress(account_id, name, status, 2, 2 if status == "COMPLETED" else 0, 0, 0, 0, renamed)


# ---- CLI / command ---------------------------------------------------------


def test_parse_account_ids_and_command() -> None:
    assert _parse_account_ids(None) is None
    assert _parse_account_ids("3, 5,7") == frozenset({3, 5, 7})
    command = build_run_continue_command(9, account_ids=frozenset({5, 3}))
    assert command[-4:] == ["--batch-id", "9", "--accounts", "3,5"]
    assert "--accounts" not in build_run_continue_command(9)


# ---- orchestrator only processes the chosen accounts ----------------------------


def test_batch_orchestrator_only_runs_the_selected_accounts(tmp_path: Path) -> None:
    stored = _stored_batch(tmp_path)
    first = _create_account(stored, "first", AccountStatus.PENDING)
    second = _create_account(stored, "second", AccountStatus.PENDING)
    _create_job(stored.job_repo, first.id)
    _create_job(stored.job_repo, second.id)
    fake = FakeAccountOrchestrator(
        stored.account_repo,
        stored.job_repo,
        stored.run_repo,
        {first.id: AccountStatus.COMPLETED, second.id: AccountStatus.COMPLETED},
    )
    orchestrator = _batch_orchestrator(
        stored, fake, config=BatchOrchestratorConfig(only_account_ids=frozenset({second.id}))
    )

    result = asyncio.run(orchestrator.process_batch(stored.batch.id))

    assert fake.calls == [second.id]
    assert stored.account_repo.get_by_id(first.id).status is AccountStatus.PENDING
    assert result.batch.status.value == "PARTIAL"  # the rest of the batch is still open
    assert stored.job_repo.list_by_account(first.id)[0].status is UrlJobStatus.PENDING


# ---- renamed marker --------------------------------------------------------


def test_renamed_marker_is_per_account_and_shown(tmp_path: Path) -> None:
    db = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    draft = BatchDraft(
        batch_name="b",
        default_start_now_date="2026-01-01",
        accounts=[AccountDraft(username=n, urls=[f"https://www.instagram.com/reel/{n}1/"]) for n in ("Alice", "bob")],
    )
    batch_id = save_batch_draft(draft, conn).batch.id
    activate_draft_batch(conn, batch_id)
    ids = {r.username: r.account_id for r in get_account_runtime_progress(conn, batch_id)}

    assert mark_accounts_renamed(conn, batch_id=batch_id, account_ids=[ids["Alice"]]) == 1
    assert mark_accounts_renamed(conn, batch_id=batch_id, account_ids=[ids["Alice"]]) == 0  # idempotent
    assert list_renamed_usernames(conn, batch_id) == {"alice"}
    by_name = {r.username: r for r in get_account_runtime_progress(conn, batch_id)}
    assert by_name["Alice"].renamed and not by_name["bob"].renamed
    text, tone = _account_display_status(AccountDraft(username="Alice"), by_name["Alice"])
    assert text.startswith("Renombrada") and tone == "completed"
    conn.close()


# ---- eligibility + Master gating ----------------------------------------------


def test_run_and_rename_eligibility() -> None:
    pending, partial = _runtime("PENDING", account_id=1), _runtime("PARTIAL", account_id=2)
    done, renamed, failed = _runtime("COMPLETED"), _runtime("COMPLETED", renamed=True), _runtime("FAILED")
    assert runnable_accounts([pending, partial, done, renamed, failed]) == [pending, partial]
    assert rename_eligible(done) and not rename_eligible(renamed) and not rename_eligible(pending)


class _Stub(AccountActionsMixin):
    def __init__(self, role, runtimes, *, running=False, account_run=False, readonly=False) -> None:
        self.connection = None
        self._role = role
        self._runtimes = runtimes
        self.process_runner = SimpleNamespace(is_running=lambda: running)
        self.account_run_ids = frozenset({1}) if account_run else None
        self.active_process_kind = "batch" if running else None
        self.history_readonly = readonly
        self.active_batch_id = 1

    def _is_main_instance(self) -> bool:
        return self._role == "MAIN"

    def _selected_runtimes(self):
        return [(r.username, r) for r in self._runtimes]


def test_menu_states_follow_master_and_running_process() -> None:
    open_acc, done = _runtime("PENDING"), _runtime("COMPLETED")
    states = _Stub("MAIN", [open_acc, done])._account_action_states()
    assert (states.run, states.stop, states.rename) == (True, False, True)

    worker = _Stub("WORKER", [open_acc, done])._account_action_states()
    assert (worker.run, worker.stop, worker.rename) == (False, False, False)

    busy = _Stub("MAIN", [open_acc, done], running=True, account_run=True)._account_action_states()
    assert (busy.run, busy.stop, busy.rename) == (False, True, False)  # Stop only for a right-click run

    batch_run = _Stub("MAIN", [open_acc], running=True)._account_action_states()
    assert batch_run.stop is False  # a whole-batch run is stopped with the toolbar

    assert _Stub("MAIN", [open_acc], readonly=True)._account_action_states().run is False


def test_is_main_instance_reads_the_local_instance_role(tmp_path: Path) -> None:
    db = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    holder = SimpleNamespace(connection=conn)
    assert AccountActionsMixin._is_main_instance(holder) is False  # no local instance
    InstanceRepository(conn).save(Instance(id=None, name="pc1", role="MAIN", is_local=True))
    assert AccountActionsMixin._is_main_instance(holder) is True
    conn.execute("UPDATE instances SET role = 'WORKER'")
    conn.commit()
    assert AccountActionsMixin._is_main_instance(holder) is False
    conn.close()


def test_rename_scope_is_a_plain_record() -> None:
    assert RenameScope(3, {"a": 1}).account_ids == {"a": 1}


def test_renamed_survives_status_changes_and_leaves_the_extract_list(tmp_path: Path) -> None:
    from ig_orchestrator.db import AccountRepository
    from ig_orchestrator.gui.batches.extract import list_completed_usernames

    db = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    draft = BatchDraft(
        batch_name="b",
        default_start_now_date="2026-01-01",
        accounts=[AccountDraft(username=n, urls=[f"https://www.instagram.com/reel/{n}1/"]) for n in ("ana", "bea")],
    )
    batch_id = save_batch_draft(draft, conn).batch.id
    activate_draft_batch(conn, batch_id)
    repo = AccountRepository(conn)
    accounts = repo.list_by_batch(batch_id)
    for account in accounts:
        repo.update_status(account.id, AccountStatus.COMPLETED)
    mark_accounts_renamed(conn, batch_id=batch_id, account_ids=[accounts[0].id])
    repo.update_status(accounts[0].id, AccountStatus.COMPLETED)  # trigger must keep the marker

    assert list_renamed_usernames(conn, batch_id) == {"ana"}
    assert list_completed_usernames(conn, batch_id) == ["bea"]
    conn.close()


def test_finish_scoped_rename_marks_only_successful_accounts_and_never_closes_the_batch(tmp_path: Path) -> None:
    from ig_orchestrator.renaming.service import AccountResult, RenameResult

    db = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    draft = BatchDraft(
        batch_name="b",
        default_start_now_date="2026-01-01",
        accounts=[AccountDraft(username=n, urls=[f"https://www.instagram.com/reel/{n}1/"]) for n in ("ana", "bea")],
    )
    batch_id = save_batch_draft(draft, conn).batch.id
    activate_draft_batch(conn, batch_id)
    ids = {r.username: r.account_id for r in get_account_runtime_progress(conn, batch_id)}
    messages: list[str] = []
    stub = SimpleNamespace(
        connection=conn,
        active_batch_id=batch_id,
        rename_button=SimpleNamespace(configure=lambda **_: None),
        _set_process_running=lambda running: None,
        _refresh_runtime_progress=lambda: None,
        _set_status=messages.append,
        _write_console=messages.append,
        _set_status_tone=lambda tone: None,
    )
    result = RenameResult()
    result.accounts = [AccountResult("ana", "RENAMED", moved=True), AccountResult("bea", "MOVE_CONFLICT")]

    AccountActionsMixin._finish_scoped_rename(stub, RenameScope(batch_id, {"ana": ids["ana"], "bea": ids["bea"]}), result)

    assert list_renamed_usernames(conn, batch_id) == {"ana"}
    status = conn.execute("SELECT status FROM input_batches WHERE id = ?", (batch_id,)).fetchone()[0]
    assert status != "COMPLETED"
    assert any("1 con problemas" in m or "1 with problems" in m for m in messages)
    conn.close()
