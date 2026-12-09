"""Account quarantine (feat-uc2-33). Temporary database and library; no Telegram and no network."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path

import pytest

from ig_orchestrator.gui.account_catalog_service import AccountCatalogEntry
from ig_orchestrator.gui.catalog.tree import build_catalog_tree
from ig_orchestrator.library.rules import quarantine_folder_rel
from ig_orchestrator.gui.i18n import load_language
from ig_orchestrator.gui.quarantine.text import entry_label, entry_report, tree_parent_folders
from ig_orchestrator.account_status.checker import HttpResult
from ig_orchestrator.db import (
    AccountRepository,
    BatchRepository,
    DownloadRepository,
    RunRepository,
    UrlJobRepository,
    connect,
    init_gui_database,
)
from ig_orchestrator.db.instances_repository import InstanceRepository
from ig_orchestrator.exchange.manifest import read_package
from ig_orchestrator.exchange.publish import publish_batches
from ig_orchestrator.exchange.result_import import import_package
from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
from ig_orchestrator.gui.batch_resume_service import (
    activate_draft_batch,
    complete_account_manually,
    get_account_runtime_progress,
    is_batch_ready_for_rename,
    load_batch_draft,
)
from ig_orchestrator.gui.batches.bot_complete import reset_failed_urls
from ig_orchestrator.gui.batches.resume import promote_batch_if_ready
from ig_orchestrator.gui.draft.service import save_batch_draft
from ig_orchestrator.library.account_rename import AccountRenameService
from ig_orchestrator.library.fsops import FsOperationService
from ig_orchestrator.library.scanner import LibraryScanner
from ig_orchestrator.library.trash import TrashService
from ig_orchestrator.models import InputBatchStatus, UrlJobStatus
from ig_orchestrator.orchestration.account_orchestrator import AccountOrchestrator, AccountOrchestratorConfig
from ig_orchestrator.orchestration.batch_orchestrator import BatchOrchestrator, BatchOrchestratorConfig
from ig_orchestrator.orchestration.url_job_processor import UrlJobProcessorResult
from ig_orchestrator.quarantine.actions import (
    after_selective_rename,
    batch_rename_plan,
    continuation_targets,
    continue_download,
    move_before_rename,
    release_after_batch_rename,
    selective_rename_job,
)
from ig_orchestrator.quarantine.disk import QuarantineDisk
from ig_orchestrator.quarantine.guard import QuarantineGuard, QuarantinePolicy
from ig_orchestrator.quarantine.service import QuarantineError, QuarantineService
from ig_orchestrator.quarantine.verify import Verdict, Verification, verify_account
from ig_orchestrator.renaming import RenameService

NOT_FOUND = "Media not found or unavailable [Instagram: post unavailable, not retried]"


def reel(index: int) -> str:
    return f"https://www.instagram.com/reel/AAAA{index:04d}/"


def verdict(value: Verdict, username: str = "x", profile_id: str = "") -> Verification:
    return Verification(username, value, 200, f"test {value}", profile_id=profile_id)


class Verifier:
    def __init__(self, answers: dict[str, Verdict]) -> None:
        self.answers = answers
        self.calls: list[str] = []

    def __call__(self, username: str) -> Verification:
        self.calls.append(username)
        return verdict(self.answers.get(username, Verdict.EXISTS), username)


class FakeProcessor:
    """Completes every URL except the accounts in ``gone`` (post unavailable)."""

    def __init__(self, jobs: UrlJobRepository, gone: set[str], accounts: AccountRepository) -> None:
        self.jobs, self.gone, self.accounts = jobs, gone, accounts
        self.sent: list[str] = []

    async def process(self, url_job_id: int) -> UrlJobProcessorResult:
        job = self.jobs.get_by_id(url_job_id)
        username = self.accounts.get_by_id(job.account_id).username
        self.sent.append(username)
        if username in self.gone:
            job = self.jobs.update_error(
                url_job_id, status=UrlJobStatus.FAILED_FINAL, last_error=NOT_FOUND,
                last_error_type="MEDIA_REMOVED", non_retryable=True,
            )
        else:
            job = self.jobs.update_status(url_job_id, UrlJobStatus.COMPLETED)
        return UrlJobProcessorResult(job=job)


@pytest.fixture()
def env(tmp_path: Path):
    lib = tmp_path / "4K Stogram"
    working = tmp_path / "working"
    (lib / "02.NEWS").mkdir(parents=True)
    working.mkdir()
    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    conn.execute("UPDATE path_roots SET path = ? WHERE code = 'LIBRARY'", (str(lib),))
    conn.execute("UPDATE path_roots SET path = ? WHERE code = 'WORKING'", (str(working),))
    conn.commit()
    yield conn, lib, working
    conn.close()


OWNERS = {"alive": "6000", "nothing": "7000"}


def new_account(name: str, urls: int, lib: Path, **kwargs) -> AccountDraft:
    return AccountDraft(
        username=name, urls=[reel(hash((name, i)) % 9000 + i) for i in range(urls)], is_new_account=True,
        owner_id=OWNERS.get(name, "5000"), start_init_date="2025-01-01", destination_path=str(lib / "02.NEWS"), **kwargs,
    )


def make_batch(conn, name: str, accounts: list[AccountDraft]) -> tuple[int, dict[str, int]]:
    created = save_batch_draft(BatchDraft(name, "2026-11-28", accounts), conn)
    batch_id = int(created.batch.id)
    activate_draft_batch(conn, batch_id)
    ids = {a.username: int(a.id) for a in AccountRepository(conn).list_by_batch(batch_id)}
    return batch_id, ids


def run_batch(conn, working: Path, batch_id: int, gone: set[str], verifier: Verifier, **policy):
    accounts, jobs = AccountRepository(conn), UrlJobRepository(conn)
    processor = FakeProcessor(jobs, gone, accounts)
    notes: list[str] = []

    async def notify(text: str) -> None:
        notes.append(text)

    guard = QuarantineGuard(
        conn, QuarantinePolicy(**policy), verifier=verifier, notifier=notify, working_folder=working,
        echo=lambda _text: None,
    )
    runs, downloads = RunRepository(conn), DownloadRepository(conn)
    account_orchestrator = AccountOrchestrator(
        account_repository=accounts, url_job_repository=jobs, download_repository=downloads,
        run_repository=runs, url_job_processor=processor, quarantine=guard,
        config=AccountOrchestratorConfig(default_working_folder=working, wait_between_retries=False,
                                         defer_retries=True),
    )
    batch = BatchOrchestrator(
        batch_repository=BatchRepository(conn), account_repository=accounts, url_job_repository=jobs,
        download_repository=downloads, run_repository=runs, account_orchestrator=account_orchestrator,
        config=BatchOrchestratorConfig(stories_first=False),
    )
    result = asyncio.run(batch.process_batch(batch_id))
    return result, processor, notes


def statuses(conn, batch_id: int) -> dict[str, str]:
    return {item.username: item.status for item in get_account_runtime_progress(conn, batch_id)}


# ------------------------------------------------------------------ verification
@pytest.mark.parametrize(
    ("target", "control", "expected"),
    [
        ('"profile_id":"77"', '"profile_id":"1"', Verdict.EXISTS),
        ("login", '"profile_id":"1"', Verdict.MISSING),
        ("login", "login", Verdict.DOUBTFUL),  # login wall: the control account looks missing too
    ],
)
def test_missing_is_only_believed_when_the_control_account_answers(target, control, expected) -> None:
    def fetcher(url: str, _timeout: float) -> HttpResult:
        return HttpResult(200, control if url.endswith("/instagram/") else target)

    result = verify_account("someone", fetcher=fetcher)

    assert result.verdict is expected
    assert result.profile_id == ("77" if expected is Verdict.EXISTS else "")


def test_network_error_and_rate_limit_are_doubtful() -> None:
    assert verify_account("a", fetcher=lambda *_: HttpResult(None, error="down")).verdict is Verdict.DOUBTFUL
    limited = verify_account("a", fetcher=lambda *_: HttpResult(429))
    assert limited.verdict is Verdict.DOUBTFUL and limited.rate_limited


# ------------------------------------------------------------------ run
def test_big_account_is_checked_before_its_first_url(env) -> None:
    conn, lib, working = env
    batch_id, ids = make_batch(conn, "b1", [new_account("ghost", 31, lib), new_account("alive", 2, lib)])
    verifier = Verifier({"ghost": Verdict.MISSING})

    result, processor, notes = run_batch(conn, working, batch_id, set(), verifier)

    assert "ghost" not in processor.sent  # nothing of it reached the bot
    assert verifier.calls == ["ghost"]  # the small account is not checked
    assert statuses(conn, batch_id) == {"ghost": "QUARANTINED", "alive": "COMPLETED"}
    assert result.batch.status is InputBatchStatus.AWAITING_RENAME
    assert is_batch_ready_for_rename(conn, batch_id)
    assert len(notes) == 1 and "@ghost" in notes[0]
    service = QuarantineService(conn)
    entry = service.active_for_username("ghost")
    assert entry.is_new_account and entry.case_code == "A" and entry.trigger_kind == "PRECHECK"
    assert entry.check_detail == "test MISSING" and entry.entered_at
    assert (entry.owner_id, entry.start_init_date) == ("5000", "2025-01-01")
    assert len(service.pending_urls(entry.id)) == 31
    codes = {r[0] for r in conn.execute(
        "SELECT last_error_type FROM url_jobs WHERE account_id = ?", (ids["ghost"],))}
    assert codes == {"ACCOUNT_QUARANTINED"}


def test_error_streak_quarantines_and_stops_sending_that_account(env) -> None:
    conn, lib, working = env
    batch_id, _ids = make_batch(conn, "b2", [new_account("ghost", 10, lib), new_account("alive", 2, lib)])

    result, processor, _notes = run_batch(conn, working, batch_id, {"ghost"}, Verifier({"ghost": Verdict.MISSING}))

    assert processor.sent.count("ghost") == 3
    assert processor.sent.count("alive") == 2
    assert result.batch.status is InputBatchStatus.AWAITING_RENAME
    entry = QuarantineService(conn).active_for_username("ghost")
    assert entry.trigger_kind == "ERROR_STREAK"
    assert len(QuarantineService(conn).urls(entry.id)) == 10


@pytest.mark.parametrize("answer", [Verdict.EXISTS, Verdict.DOUBTFUL])
def test_unconfirmed_account_keeps_downloading_and_is_asked_less_often(env, answer) -> None:
    conn, lib, working = env
    batch_id, _ids = make_batch(conn, "b3", [new_account("ghost", 20, lib)])
    verifier = Verifier({"ghost": answer})

    _result, processor, notes = run_batch(conn, working, batch_id, {"ghost"}, verifier)

    assert processor.sent.count("ghost") == 20
    assert len(verifier.calls) == 2  # after 3 errors, then after 6 more
    assert not notes and QuarantineService(conn).list_active() == []


def test_automatic_off_checks_nothing(env) -> None:
    conn, lib, working = env
    batch_id, _ids = make_batch(conn, "b4", [new_account("ghost", 40, lib)])
    verifier = Verifier({"ghost": Verdict.MISSING})

    run_batch(conn, working, batch_id, {"ghost"}, verifier, enabled=False)

    assert verifier.calls == []


def test_quarantined_account_is_skipped_in_another_batch(env) -> None:
    conn, lib, working = env
    first, ids = make_batch(conn, "b5", [new_account("ghost", 3, lib)])
    QuarantineService(conn).quarantine_batch_account(ids["ghost"], trigger="MANUAL")
    second, _ = make_batch(conn, "b6", [
        AccountDraft("ghost", urls=[reel(8001)]), AccountDraft("alive", urls=[reel(8002)])])

    _result, processor, notes = run_batch(conn, working, second, set(), Verifier({}), enabled=False)

    assert processor.sent == ["alive"]
    assert statuses(conn, second) == {"ghost": "QUARANTINED", "alive": "COMPLETED"}
    entry = QuarantineService(conn).active_for_username("ghost")
    assert reel(8001) in {u.url for u in QuarantineService(conn).pending_urls(entry.id)}
    assert len(notes) == 1


# ------------------------------------------------------------------ manual rules
def partial_batch(conn, lib: Path, working: Path) -> tuple[int, dict[str, int]]:
    """``ghost`` downloaded 2 URLs and then fell; ``alive`` completed."""

    batch_id, ids = make_batch(conn, "manual", [new_account("ghost", 4, lib), new_account("alive", 1, lib)])
    jobs = UrlJobRepository(conn)
    for index, job in enumerate(jobs.list_by_account(ids["ghost"])):
        if index < 2:
            jobs.update_status(job.id, UrlJobStatus.COMPLETED)
    for job in jobs.list_by_account(ids["alive"]):
        jobs.update_status(job.id, UrlJobStatus.COMPLETED)
    AccountRepository(conn).update_status(ids["alive"], __import__("ig_orchestrator").models.AccountStatus.COMPLETED)
    BatchRepository(conn).update_status(batch_id, InputBatchStatus.PARTIAL)
    (working / "ghost" / "reels").mkdir(parents=True)
    (working / "ghost" / "reels" / "3600000000000000000.mp4").write_bytes(b"video")
    return batch_id, ids


def test_quarantined_account_counts_as_resolved_and_cannot_be_completed(env) -> None:
    conn, lib, working = env
    batch_id, ids = partial_batch(conn, lib, working)
    entry = QuarantineService(conn).quarantine_batch_account(ids["ghost"], trigger="MANUAL", working_folder=working)

    assert entry.case_code == "B"
    assert promote_batch_if_ready(conn, batch_id)
    with pytest.raises(ValueError):
        complete_account_manually(conn, batch_id=batch_id, account_id=ids["ghost"])
    failed = [r[0] for r in conn.execute(
        "SELECT id FROM url_jobs WHERE account_id = ? AND status = 'FAILED_FINAL'", (ids["ghost"],))]
    with pytest.raises(ValueError):
        reset_failed_urls(conn, batch_id=batch_id, account_id=ids["ghost"], job_ids=failed)


def test_batch_rename_moves_the_folder_without_renaming_and_creates_empty_ones(env) -> None:
    conn, lib, working = env
    batch_id, ids = partial_batch(conn, lib, working)
    empty_batch, empty_ids = make_batch(conn, "empty", [new_account("nothing", 2, lib)])
    service = QuarantineService(conn)
    service.quarantine_batch_account(ids["ghost"], trigger="MANUAL", working_folder=working)
    service.quarantine_batch_account(empty_ids["nothing"], trigger="MANUAL", working_folder=working)

    plan = batch_rename_plan(conn, batch_id)
    assert [e.username for e in plan.to_quarantine] == ["ghost"] and plan.skip_usernames == ("ghost",)
    done, problems = move_before_rename(conn, plan, working)
    move_before_rename(conn, batch_rename_plan(conn, empty_batch), working)

    assert done and not problems
    assert not (working / "ghost").exists()
    assert (lib / "07.QUARANTINE" / "ghost" / "reels" / "3600000000000000000.mp4").read_bytes() == b"video"
    assert (lib / "07.QUARANTINE" / "nothing").is_dir()
    assert service.active_for_username("ghost").disk_state == "IN_QUARANTINE"
    assert batch_rename_plan(conn, batch_id).needs_confirmation is False


def test_offline_library_leaves_the_move_pending(env, tmp_path: Path) -> None:
    conn, lib, working = env
    batch_id, ids = partial_batch(conn, lib, working)
    QuarantineService(conn).quarantine_batch_account(ids["ghost"], trigger="MANUAL", working_folder=working)

    done, problems = move_before_rename(conn, batch_rename_plan(conn, batch_id), working,
                                        root=str(tmp_path / "unplugged"))

    assert not done and problems
    assert (working / "ghost").is_dir()
    assert QuarantineService(conn).active_for_username("ghost").disk_state == "PENDING_MOVE"


def test_scanner_never_adds_the_quarantine_folder_to_the_catalog(env) -> None:
    conn, lib, _working = env
    folder = lib / "07.QUARANTINE" / "ghost"
    folder.mkdir(parents=True)
    (folder / "2025-01-10 10.00.00 3500000000000000000_5000.jpg").write_bytes(b"x")

    report = LibraryScanner(conn).scan()

    assert report.accounts_new == 0
    assert conn.execute("SELECT COUNT(*) FROM catalog_accounts WHERE username = 'ghost'").fetchone()[0] == 0


# ------------------------------------------------------------------ delete / continue / rename
def quarantined_with_files(env):
    conn, lib, working = env
    batch_id, ids = partial_batch(conn, lib, working)
    entry = QuarantineService(conn).quarantine_batch_account(ids["ghost"], trigger="MANUAL", working_folder=working)
    entry = QuarantineDisk(conn).move_in(entry, working)
    conn.commit()
    return conn, lib, working, batch_id, entry


def test_delete_sends_only_the_files_to_the_trash_and_can_be_restored(env) -> None:
    conn, lib, working, _batch_id, entry = quarantined_with_files(env)

    item_id = QuarantineDisk(conn).discard(entry, working)

    service = QuarantineService(conn)
    assert service.get(entry.id).state == "DELETED"
    assert not (lib / "07.QUARANTINE" / "ghost").exists()
    assert len(service.urls(entry.id)) == 4  # history is kept
    trash = TrashService(conn)
    assert [i.username for i in trash.list_items()] == ["ghost"]
    trash.restore(item_id)
    assert service.get(entry.id).state == "ACTIVE"
    assert (lib / "07.QUARANTINE" / "ghost" / "reels" / "3600000000000000000.mp4").exists()


def test_forgetting_trashed_files_never_removes_an_account_that_has_a_library_folder(env) -> None:
    conn, lib, working, _batch_id, entry = quarantined_with_files(env)
    conn.execute("UPDATE catalog_accounts SET rel_path = '02.NEWS\\ghost' WHERE id = ?", (entry.catalog_account_id,))
    conn.commit()
    trash = TrashService(conn)
    trash.add_quarantine_folder(entry.catalog_account_id, entry.id, "07.QUARANTINE\\ghost")
    trash.purge(None, "ELIMINAR")

    removed, kept = trash.remove_from_catalog([entry.catalog_account_id])

    assert removed == 0 and kept == ["ghost"]


def test_continue_download_needs_a_verified_account_and_keeps_the_new_account_data(env) -> None:
    conn, lib, working, _batch_id, entry = quarantined_with_files(env)
    with pytest.raises(QuarantineError):
        continue_download(conn, entry.id, verification=verdict(Verdict.MISSING), download_stories=False,
                          new_batch_name="cont")

    batch_id, name, added = continue_download(
        conn, entry.id, verification=verdict(Verdict.EXISTS), download_stories=True, new_batch_name="cont",
        start_date="2026-12-01")

    assert (name, added) == ("cont", 2)  # the two completed URLs are not downloaded again
    account = load_batch_draft(conn, batch_id).accounts[0]
    assert account.is_new_account and account.owner_id == "5000" and account.download_stories
    service = QuarantineService(conn)
    assert service.get(entry.id).continuation_batch_id == batch_id
    assert service.get(entry.id).available_again_at

    activate_draft_batch(conn, batch_id)
    _result, processor, _notes = run_batch(conn, working, batch_id, set(), Verifier({}))
    assert processor.sent.count("ghost") == 3  # the continuation is not skipped

    plan = batch_rename_plan(conn, batch_id)
    assert [e.username for e in plan.returning] == ["ghost"]
    move_before_rename(conn, plan, working)
    assert (working / "ghost" / "reels" / "3600000000000000000.mp4").exists()
    assert release_after_batch_rename(conn, plan, {"ghost": "NEW"}, working) == []  # not moved yet
    import shutil

    shutil.rmtree(working / "ghost")
    assert release_after_batch_rename(conn, plan, {"ghost": "NEW"}, working) == ["ghost"]
    assert service.active_for_username("ghost") is None


def test_continue_download_into_a_saved_batch_merges_the_urls(env) -> None:
    conn, _lib, _working, _batch_id, entry = quarantined_with_files(env)
    saved = save_batch_draft(BatchDraft("saved", "2026-12-01", [AccountDraft("other", urls=[reel(8100)])]), conn)

    assert (saved.batch.id, "saved") in continuation_targets(conn)
    batch_id, _name, _added = continue_download(
        conn, entry.id, verification=verdict(Verdict.EXISTS), download_stories=False, target_batch_id=saved.batch.id)

    assert [a.username for a in load_batch_draft(conn, batch_id).accounts] == ["other", "ghost"]


@pytest.mark.parametrize(("with_pending", "expected"), [(True, "KEPT"), (False, "RELEASED")])
def test_selective_rename_from_the_quarantine(env, with_pending, expected) -> None:
    conn, lib, working, _batch_id, entry = quarantined_with_files(env)
    if not with_pending:
        conn.execute("UPDATE quarantine_urls SET status = 'COMPLETED' WHERE entry_id = ?", (entry.id,))
        conn.commit()
    service = RenameService(conn)
    job = selective_rename_job(conn, entry)
    preview = service.preview(job, seed=1, now=datetime(2026, 12, 1, 10, 0, 0))
    result = service.run(preview)

    outcome = after_selective_rename(conn, entry.id, result.accounts[0].status, working)

    assert outcome == expected, result.summary()
    assert [p.name for p in (lib / "02.NEWS" / "ghost" / "reels").iterdir()][0].endswith("_manual.mp4")
    after = QuarantineService(conn).get(entry.id)
    assert after.active is with_pending
    assert (lib / "07.QUARANTINE" / "ghost").is_dir() is with_pending
    if with_pending:
        assert not after.is_new_account  # it now has a library folder


# ------------------------------------------------------------------ username / unify
def test_username_change_renames_the_quarantine_folder_and_story_urls(env) -> None:
    conn, lib, _working, _batch_id, entry = quarantined_with_files(env)
    QuarantineService(conn).add_pending_urls(entry.id, ["https://www.instagram.com/stories/ghost/123/"])
    rename = AccountRenameService(conn)

    plan = rename.plan_rename(entry.catalog_account_id, "reborn")
    rename.execute(plan)

    after = QuarantineService(conn).get(entry.id)
    assert after.username == "reborn"
    assert (lib / "07.QUARANTINE" / "reborn" / "reels").is_dir()
    assert any("/stories/reborn/" in u.url for u in QuarantineService(conn).urls(entry.id))


def test_unify_with_an_existing_account_moves_history_and_keeps_files_in_quarantine(env) -> None:
    conn, lib, _working, batch_id, entry = quarantined_with_files(env)
    real = lib / "02.NEWS" / "real"
    real.mkdir()
    FsOperationService(conn).ensure_folder_rows("02.NEWS")
    target = conn.execute(
        "INSERT INTO catalog_accounts (username, instagram_user_id, status_id, created_at, updated_at, rel_path)"
        " VALUES ('real', '999', 1, 'x', 'x', '02.NEWS\\real')").lastrowid
    conn.commit()
    rename = AccountRenameService(conn)
    blocked = rename.plan_rename(entry.catalog_account_id, "real", survivor="new", confirm_unverified=True)
    assert not blocked.can_execute  # different ids: the ordinary rename still refuses

    plan = rename.plan_rename(entry.catalog_account_id, "real", survivor="new", confirm_unverified=True,
                              allow_owner_mismatch=True)
    assert plan.owner_mismatch and plan.can_execute
    rename.execute(plan)

    after = QuarantineService(conn).get(entry.id)
    assert (after.catalog_account_id, after.username, after.is_new_account) == (target, "real", False)
    assert (lib / "07.QUARANTINE" / "real" / "reels").is_dir()
    assert statuses(conn, batch_id)["real"] == "QUARANTINED"


# ------------------------------------------------------------------ exchange
def test_package_carries_the_quarantine_and_main_imports_it(env, tmp_path: Path) -> None:
    conn, lib, working = env
    batch_id, ids = partial_batch(conn, lib, working)
    conn.execute("INSERT INTO instances (name, role, is_local) VALUES ('inst1', 'WORKER', 1)")
    conn.commit()
    assert InstanceRepository(conn).get_local().role == "WORKER"
    QuarantineService(conn).quarantine_batch_account(
        ids["ghost"], trigger="PRECHECK", verification=verdict(Verdict.MISSING), working_folder=working)
    # an account whose only failures are definitive arrives completed
    conn.execute(
        "UPDATE batch_urls SET status_id = (SELECT id FROM batch_url_statuses WHERE code = 'FAILED_FINAL')"
        " WHERE batch_account_id = ? ", (ids["alive"],))
    alive_url = UrlJobRepository(conn).list_by_account(ids["alive"])[0]
    conn.execute(
        "INSERT INTO batch_urls (batch_account_id, url, publication_type_id, source_id, status_id, created_at,"
        " updated_at) SELECT batch_account_id, ?, publication_type_id, source_id, (SELECT id FROM batch_url_statuses"
        " WHERE code = 'COMPLETED'), created_at, updated_at FROM batch_urls WHERE id = ?", (reel(8200), alive_url.id))
    BatchRepository(conn).update_status(batch_id, InputBatchStatus.AWAITING_RENAME)
    shared = tmp_path / "shared"
    shared.mkdir()

    published = publish_batches(conn, [batch_id], working, shared, instance="inst1")

    assert published.ok, published.error
    assert QuarantineService(conn).list_active() == []  # handed over to MAIN
    package = read_package(published.path)
    assert package.manifest["min_reader_version"] == "4.46.0"
    main_db = tmp_path / "main.sqlite"
    init_gui_database(main_db)
    main = connect(main_db)
    main_working = tmp_path / "main_work"
    main_working.mkdir()
    try:
        main.execute("UPDATE path_roots SET path = ? WHERE code = 'LIBRARY'", (str(lib),))
        imported = import_package(main, package, main_working)

        assert imported.ok, imported.error
        assert statuses(main, imported.batch_ids[0]) == {"ghost": "QUARANTINED", "alive": "COMPLETED"}
        entry = QuarantineService(main).active_for_username("ghost")
        assert entry.disk_state == "PENDING_MOVE" and entry.instance == "inst1"
        assert entry.check_detail == "test MISSING"
        assert len(QuarantineService(main).urls(entry.id)) == 4
        assert any(e.kind == "ENTERED" for e in QuarantineService(main).events(entry.id))
        assert any("@ghost en cuarentena desde" in w for w in imported.warnings)
        assert (main_working / "ghost" / "reels" / "3600000000000000000.mp4").exists()
    finally:
        main.close()


def test_package_without_quarantine_keeps_the_old_reader_version(env) -> None:
    from ig_orchestrator.exchange.manifest import build_manifest

    conn, lib, working = env
    batch_id, _ids = partial_batch(conn, lib, working)

    manifest = build_manifest(conn, [batch_id], package_id="p", instance="i", stats={}, files=[])

    assert manifest["min_reader_version"] == "3.6.0"


def test_quarantine_from_the_catalog_keeps_the_batch_data_without_changing_the_batch(env) -> None:
    conn, lib, working = env
    batch_id, _ids = partial_batch(conn, lib, working)
    before = statuses(conn, batch_id)
    account_id = conn.execute("SELECT id FROM catalog_accounts WHERE username = 'ghost'").fetchone()[0]
    service = QuarantineService(conn)

    entry = service.quarantine_catalog_account(account_id, trigger="MANUAL", verification=verdict(Verdict.MISSING))

    assert (entry.is_new_account, entry.owner_id, entry.start_init_date) == (True, "5000", "2025-01-01")
    assert entry.source_batch_id == batch_id and entry.destination_path
    assert len(service.urls(entry.id)) == 4 and len(service.pending_urls(entry.id)) == 2
    assert statuses(conn, batch_id) == before


def test_quarantine_texts_describe_the_entry(env) -> None:
    conn, lib, working = env
    _batch_id, ids = partial_batch(conn, lib, working)
    service = QuarantineService(conn)
    entry = service.quarantine_batch_account(
        ids["ghost"], trigger="MANUAL", verification=verdict(Verdict.MISSING), working_folder=working)
    load_language("es")

    label = entry_label(service, entry)
    report = entry_report(service, entry, None)

    assert label.startswith("ghost  [cuenta nueva · con descargas y pendientes")
    assert "pendiente de mover" in label
    assert "Lote de origen: manual" in report and "4 en total, 2 completadas, 2 pendientes" in report
    assert "quar." not in report


def test_quarantine_node_hangs_inside_the_library_root_of_the_catalog_tree() -> None:
    root = r"G:\4K Stogram"
    entry = AccountCatalogEntry(username="someone", destination_path=root + r"\02.NEWS")

    parents = tree_parent_folders(root, quarantine_folder_rel(None))
    nodes = build_catalog_tree([entry])

    assert quarantine_folder_rel(None) == "07.QUARANTINE"
    assert parents == [(root, root)]
    assert [(node.path, node.name) for node in nodes] == parents
