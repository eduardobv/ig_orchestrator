from __future__ import annotations

import argparse
import asyncio
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from ig_orchestrator import __version__
from ig_orchestrator.db import (
    AccountHistoryRepository,
    AccountRepository,
    BatchRepository,
    DownloadRepository,
    RunRepository,
    UrlJobRepository,
    connect,
    connect_readonly,
    import_catalog_from_v1,
    init_database,
    init_gui_database,
    prepare_sqlite,
)
from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.input.batch_importer import import_batch_json
from ig_orchestrator.input import (
    DuplicateBatchNameError,
    backup_and_clean_batch_json,
    import_parsed_batch,
    parse_batch_json,
)
from ig_orchestrator.media_viewer.arrivals import arrival_filter_for
from ig_orchestrator.exchange.discard_sync import auto_sync
from ig_orchestrator.exchange.downloaded import auto_downloaded
from ig_orchestrator.exchange.scan_state import auto_scan_state
from ig_orchestrator.logging_config import configure_app_logging
from ig_orchestrator.orchestration import (
    AccountOrchestrator,
    AccountOrchestratorConfig,
    BatchOrchestrator,
    BatchOrchestratorConfig,
    BatchOrchestratorResult,
    PostProcessConfig,
    PostProcessResult,
    PostProcessRunner,
    UrlJobProcessor,
    UrlJobProcessorConfig,
    UrlJobProcessorResult,
)
from ig_orchestrator.orchestration.post_availability import (
    InstagramPostAvailabilityChecker,
)
from ig_orchestrator.reports import MarkdownReportBuilder
from ig_orchestrator.filesystem.run_lock import execution_mark, lock_folder_for
from ig_orchestrator.settings import Settings, SettingsError, load_settings
from ig_orchestrator.telemetry import build_observer
from ig_orchestrator.telegram.large_file import LargeFileConfig
from ig_orchestrator.telegram.bot_conversation_service import FirstResponseTimeouts
from ig_orchestrator.orchestration.run_settings import load_run_settings
from ig_orchestrator.telegram import (
    BotConversationConfig,
    BotConversationService,
    TelegramClientConfig,
    TelegramClientError,
    TelethonTelegramClient,
)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the minimal command surface available before the full CLI task."""

    parser = argparse.ArgumentParser(prog="ig_orchestrator")
    parser.add_argument("--input", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--run",
        action="store_true",
        help="Process the input batch for real. This is the default when --input is used without --dry-run.",
    )
    join_group = parser.add_mutually_exclusive_group()
    join_group.add_argument(
        "--join-after-pending-batch-id",
        type=int,
        default=None,
        metavar="BATCH_ID",
        help="Resume BATCH_ID first, then process the new input batch.",
    )
    join_group.add_argument(
        "--join-before-pending-batch-id",
        type=int,
        default=None,
        metavar="BATCH_ID",
        help="Process the new input batch first, then resume BATCH_ID.",
    )
    subparsers = parser.add_subparsers(dest="command")
    init_db_parser = subparsers.add_parser("init-db")
    init_db_parser.add_argument("--db-path", type=Path, default=None)
    gui_parser = subparsers.add_parser("gui", help="Open the desktop batch editor.")
    gui_parser.add_argument("--batch-json", type=Path, default=Path("config/batch.json"))
    run_continue_parser = subparsers.add_parser(
        "run_continue",
        help="Continue resumable work from SQLite without importing batch.json.",
    )
    run_continue_parser.add_argument("--batch-id", type=int, default=None)
    run_continue_parser.add_argument("--batch-name", type=str, default=None)
    run_continue_parser.add_argument(
        "--accounts",
        type=str,
        default=None,
        help="Comma-separated account ids of the batch: process only those.",
    )
    run_continue_parser.add_argument(
        "--stop-after-failures",
        type=int,
        default=0,
        help="Stop the run after this many failed URLs in a row (0 = never).",
    )
    run_continue_parser.add_argument(
        "--http-only",
        action="store_true",
        help="Download every post/reel over HTTP (the bot is never used); stories are left pending.",
    )
    run_continue_parser.add_argument(
        "--http-interval",
        type=float,
        default=None,
        help="With --http-only: seconds between HTTP downloads (no jitter, no night window).",
    )
    run_continue_parser.add_argument(
        "--http-limit",
        type=int,
        default=None,
        help="With --http-only: stop after this many HTTP downloads.",
    )

    audit_parser = subparsers.add_parser(
        "audit-library",
        help="Read-only audit of bdapp vs accounts_lite/complete vs disk.",
    )
    audit_parser.add_argument("--lite", type=Path, default=None)
    audit_parser.add_argument("--complete", type=Path, default=None)
    audit_parser.add_argument("--md", type=Path, default=None, help="Write Markdown report here.")
    audit_parser.add_argument("--csv", type=Path, default=None, help="Write CSV report here.")
    audit_parser.add_argument("--no-disk", action="store_true", help="Skip disk checks.")

    scan_parser = subparsers.add_parser(
        "scan", help="Synchronise bdapp with the library on disk (incremental, read-only on disk)."
    )
    scan_parser.add_argument("--scope", choices=("all", "category", "account"), default="all")
    scan_parser.add_argument("--path", type=str, default="", help="Relative folder for --scope category.")
    scan_parser.add_argument("--account", type=str, default="", help="Username for --scope account.")
    scan_parser.add_argument("--deep", action="store_true", help="Re-read every folder (like sc1 --complete).")

    import_parser = subparsers.add_parser(
        "import-bdsc1",
        help="Import accounts_complete/accounts_lite (catalog + file index) into bdapp.",
    )
    import_parser.add_argument("--lite", type=Path, default=None)
    import_parser.add_argument("--complete", type=Path, default=None)
    import_parser.add_argument("--root", type=str, default=None, help="Library root (default: path_roots LIBRARY).")
    import_parser.add_argument("--dry-run", dest="import_dry_run", action="store_true")
    import_parser.add_argument("--no-media", action="store_true", help="Skip the file index.")
    import_parser.add_argument("--report", type=Path, default=None, help="Write the full report here.")

    args = parser.parse_args(argv)

    join_requested = (
        args.join_after_pending_batch_id is not None
        or args.join_before_pending_batch_id is not None
    )
    if join_requested and args.input is None:
        parser.error("join options require --input with a new batch JSON")
    if join_requested and args.dry_run:
        parser.error("join options are only available for real --run executions")

    if args.command == "init-db":
        return _init_db(args.db_path)
    if args.command == "gui":
        return _run_gui(args.batch_json)
    if args.command == "scan":
        from ig_orchestrator.library.scan_cli import run_scan_cli

        return run_scan_cli(args.scope, args.path, args.account, args.deep)
    if args.command == "import-bdsc1":
        from ig_orchestrator.library.import_cli import run_import_cli

        return run_import_cli(
            args.lite, args.complete, args.root, args.import_dry_run, not args.no_media, args.report
        )
    if args.command == "audit-library":
        return _audit_library(args.lite, args.complete, args.md, args.csv, args.no_disk)
    if args.command == "run_continue":
        with execution_mark(None if args.dry_run else _lock_folder()):
            return _run_continue(
                batch_id=args.batch_id,
                batch_name=args.batch_name,
                dry_run=args.dry_run,
                account_ids=_parse_account_ids(args.accounts),
                stop_after_failures=max(0, int(args.stop_after_failures or 0)),
                http_only=bool(args.http_only),
                http_interval=args.http_interval,
                http_limit=args.http_limit if args.http_limit and args.http_limit > 0 else None,
            )

    if args.input is not None:
        if args.dry_run:
            return _dry_run_batch(args.input)
        with execution_mark(_lock_folder()):
            return _run_batch(
                args.input,
                join_after_pending_batch_id=args.join_after_pending_batch_id,
                join_before_pending_batch_id=args.join_before_pending_batch_id,
            )

    print(f"ig_orchestrator v{__version__}")
    print("Use --help to see the available run and continuation modes.")
    return 0


def _lock_folder() -> Path | None:
    """Where running executions leave their mark (the media viewer reads it)."""

    try:
        return lock_folder_for(load_settings().telegram_desktop_download_folder)
    except SettingsError:
        return None


def _init_db(db_path: Path | None) -> int:
    if db_path is None:
        try:
            db_path = load_settings().sqlite_db_path
        except SettingsError as exc:
            print(f"Cannot initialize database: {exc}")
            return 2

    init_database(db_path)
    print(f"SQLite database ready: {db_path}")
    return 0


def _audit_library(
    lite: Path | None,
    complete: Path | None,
    md_path: Path | None,
    csv_path: Path | None,
    no_disk: bool,
) -> int:
    from ig_orchestrator.library.audit_cli import run_audit_cli

    return run_audit_cli(lite, complete, md_path, csv_path, no_disk)


def _run_gui(batch_json_path: Path) -> int:
    try:
        settings = load_settings()
    except SettingsError as exc:
        print(f"Cannot open GUI: {exc}")
        return 2

    gui_path = settings.sqlite_gui_db_path
    init_gui_database(gui_path)
    connection = connect(gui_path)
    try:
        _import_v1_catalog_if_empty(settings, connection)
        from ig_orchestrator.gui import launch_gui

        launch_gui(
            connection=connection,
            settings=settings,
            batch_json_path=batch_json_path,
        )
    finally:
        connection.close()
    return 0


def _make_error_notifier(connection, telegram_client):
    async def _notify(job, username: str) -> None:
        from ig_orchestrator.telegram.notify_service import notify_bot_error

        await notify_bot_error(
            connection, telegram_client, job, username=username
        )

    return _notify


def _import_v1_catalog_if_empty(settings: Settings, gui_connection) -> None:
    count = int(
        gui_connection.execute("SELECT COUNT(*) FROM catalog_accounts").fetchone()[0]
    )
    if count:
        return
    v1_path = settings.sqlite_db_path
    if not v1_path.exists() or v1_path.stat().st_size == 0:
        return
    v1_connection = connect_readonly(v1_path)
    try:
        import_catalog_from_v1(v1_connection, gui_connection)
    finally:
        v1_connection.close()


class _DryRunUrlJobProcessor:
    async def process(self, url_job_id: int) -> UrlJobProcessorResult:
        raise RuntimeError(
            f"Dry-run should not call the real URL job processor: {url_job_id}"
        )


def _dry_run_batch(input_path: Path) -> int:
    execution_started_at = datetime.now(timezone.utc)
    configure_app_logging()
    try:
        settings = load_settings()
    except SettingsError as exc:
        print(f"Cannot run dry-run: {exc}")
        return 2

    init_database(settings.sqlite_db_path)
    connection = connect(settings.sqlite_db_path)
    try:
        imported = import_batch_json(input_path, connection, settings=settings)
        account_repository = AccountRepository(connection)
        url_job_repository = UrlJobRepository(connection)
        download_repository = DownloadRepository(connection)
        run_repository = RunRepository(connection)
        account_orchestrator = AccountOrchestrator(
            account_repository=account_repository,
            url_job_repository=url_job_repository,
            download_repository=download_repository,
            run_repository=run_repository,
            url_job_processor=_DryRunUrlJobProcessor(),
            config=AccountOrchestratorConfig(
                default_working_folder=settings.working_folder,
                execution_started_at=execution_started_at,
                max_retries=settings.max_retries,
                retry_base_seconds=settings.retry_base_seconds,
                retry_max_seconds=settings.retry_max_seconds,
                dry_run=True,
            ),
        )
        batch_orchestrator = BatchOrchestrator(
            batch_repository=BatchRepository(connection),
            account_repository=account_repository,
            account_history_repository=AccountHistoryRepository(connection),
            url_job_repository=url_job_repository,
            download_repository=download_repository,
            run_repository=run_repository,
            account_orchestrator=account_orchestrator,
            config=BatchOrchestratorConfig(dry_run=True),
        )
        if imported.batch.id is None:
            raise RuntimeError("Imported batch has no id")
        result = asyncio.run(batch_orchestrator.process_batch(imported.batch.id))
    except Exception as exc:
        print(f"Dry-run failed: {exc}")
        return 1
    finally:
        connection.close()

    print(f"Dry-run batch: {result.batch.batch_name}")
    print(result.summary.summary)
    print(f"SQLite database: {settings.sqlite_db_path}")
    print("No Telegram messages were sent and no files were moved.")
    return 0


def _run_batch(
    input_path: Path,
    *,
    join_after_pending_batch_id: int | None = None,
    join_before_pending_batch_id: int | None = None,
) -> int:
    execution_started_at = datetime.now(timezone.utc)
    configure_app_logging()
    try:
        settings = load_settings()
    except SettingsError as exc:
        print(f"Cannot run batch: {exc}")
        return 2

    init_database(settings.sqlite_db_path)
    connection = connect(settings.sqlite_db_path)
    run_settings = load_run_settings(connection, settings)
    settings = run_settings.apply_to(settings)
    _apply_discards(connection)
    report_paths: list[Path] = []
    telegram_client = TelethonTelegramClient(
        TelegramClientConfig.from_settings(settings)
    )

    try:
        batch_repository = BatchRepository(connection)
        requested_pending_batch_id = (
            join_after_pending_batch_id
            if join_after_pending_batch_id is not None
            else join_before_pending_batch_id
        )
        if requested_pending_batch_id is not None:
            _validate_pending_batch(batch_repository, requested_pending_batch_id)

        parsed_batch = parse_batch_json(input_path)
        imported = import_parsed_batch(parsed_batch, connection, settings=settings)
        finalized_input = backup_and_clean_batch_json(parsed_batch)
        _print_ignored_accounts(parsed_batch)
        print(f"Batch imported: {imported.batch.batch_name} (id={imported.batch.id})")
        print(f"Batch backup: {finalized_input.backup_path}")
        print(f"Input JSON cleaned: {finalized_input.input_path}")

        account_repository = AccountRepository(connection)
        url_job_repository = UrlJobRepository(connection)
        download_repository = DownloadRepository(connection)
        run_repository = RunRepository(connection)

        observer = _build_observer(connection, settings)
        conversation_service = BotConversationService(
            observer=observer,
            telegram_client=telegram_client,
            url_job_repository=url_job_repository,
            download_repository=download_repository,
            config=BotConversationConfig(
                download_folder=settings.telegram_download_target_folder,
                download_wait_timeout_seconds=settings.download_wait_timeout_seconds,
                download_stable_seconds=settings.download_stable_seconds,
                parallel_downloads=settings.telegram_parallel_downloads,
                watcher_fallback_enabled=settings.telegram_watcher_fallback,
                response_poll_interval_seconds=run_settings.fallback_poll_ms / 1000,
                response_fallback_poll_seconds=run_settings.fallback_poll_ms / 1000,
                use_events=run_settings.use_events,
                completion_mode=run_settings.completion_mode,
                grace_seconds=run_settings.grace_ms / 1000,
                story_attachment_wait_seconds=run_settings.story_attachment_wait_seconds,
                first_response_timeouts=_first_response_timeouts(run_settings),
                large_file=_large_file_config(run_settings),
                **_pacing_config(run_settings),
            ),
            status_callback=_print_bot_status,
        )
        url_job_processor = UrlJobProcessor(
            observer=observer,
            url_job_repository=url_job_repository,
            account_repository=account_repository,
            download_repository=download_repository,
            conversation_service=conversation_service,
            config=UrlJobProcessorConfig(
                default_working_folder=settings.working_folder,
                error_notifier=_make_error_notifier(connection, telegram_client),
                availability_checker=_availability_checker(run_settings),
                arrival_filter=arrival_filter_for(connection),
            ),
        )
        http_fallback = _build_http_fallback(
            connection=connection,
            settings=settings,
            run_settings=run_settings,
            telegram_client=telegram_client,
            url_job_repository=url_job_repository,
            account_repository=account_repository,
            url_job_processor=url_job_processor,
        )
        account_orchestrator = AccountOrchestrator(
            account_repository=account_repository,
            url_job_repository=url_job_repository,
            download_repository=download_repository,
            run_repository=run_repository,
            url_job_processor=url_job_processor,
            fallback=http_fallback,
            quarantine=_build_quarantine_guard(
                connection, settings, run_settings, telegram_client
            ),
            config=AccountOrchestratorConfig(
                default_working_folder=settings.working_folder,
                execution_started_at=execution_started_at,
                max_retries=settings.max_retries,
                retry_base_seconds=settings.retry_base_seconds,
                retry_max_seconds=settings.retry_max_seconds,
                story_max_retries=run_settings.story_max_retries,
                media_not_found_max_retries=run_settings.media_not_found_max_retries,
                no_response_max_retries=run_settings.no_response_max_retries,
                defer_retries=run_settings.global_retry_queue,
                wait_between_retries=True,
                item_progress_callback=(
                    _print_item_progress
                    if os.environ.get("IG_ORCHESTRATOR_GUI_PROGRESS") == "1"
                    else None
                ),
            ),
        )
        batch_orchestrator = BatchOrchestrator(
            batch_repository=BatchRepository(connection),
            account_repository=account_repository,
            account_history_repository=AccountHistoryRepository(connection),
            url_job_repository=url_job_repository,
            download_repository=download_repository,
            run_repository=run_repository,
            account_orchestrator=account_orchestrator,
            fallback=http_fallback,
            config=BatchOrchestratorConfig(
                progress_callback=_print_account_progress,
                telegram_download_folder=settings.telegram_download_target_folder,
                default_working_folder=settings.working_folder,
                telegram_client=telegram_client,
                global_retry_queue=run_settings.global_retry_queue,
                wait_between_retries=True,
            ),
        )
        if imported.batch.id is None:
            raise RuntimeError("Imported batch has no id")

        batch_ids = _joined_batch_ids(
            batch_repository=batch_repository,
            new_batch_id=imported.batch.id,
            join_after_pending_batch_id=join_after_pending_batch_id,
            join_before_pending_batch_id=join_before_pending_batch_id,
        )

        async def _process():
            results = []
            async with telegram_client:
                for batch_id in batch_ids:
                    results.append(await batch_orchestrator.process_batch(batch_id))
            return results

        results = asyncio.run(_process())
        report_builder = MarkdownReportBuilder(connection)
        for result in results:
            if result.run.id is not None:
                report_paths.append(
                    report_builder.write(result.run.id, settings.reports_folder)
                )
    except DuplicateBatchNameError as exc:
        print(f"Batch not imported: {exc}")
        return 2
    except TelegramClientError as exc:
        print(f"Telegram client failed: {exc}")
        return 1
    except Exception as exc:
        print(f"Batch failed: {exc}")
        return 1
    finally:
        connection.close()

    print(f"Processed {len(results)} batch(es).")
    for result in results:
        print(f"- {result.batch.batch_name}: {result.summary.summary}")
    print(f"SQLite database: {settings.sqlite_db_path}")
    for report_path in report_paths:
        print(f"Markdown report: {report_path}")
    post_process_result = _run_post_process_if_ready(
        settings=settings,
        results=results,
        report_paths=report_paths,
    )
    if any(result.error for result in results):
        return 1
    if post_process_result is not None and not post_process_result.success:
        return 1
    return 0


def _first_response_timeouts(run_settings):
    return FirstResponseTimeouts(
        default=run_settings.first_response_seconds,
        story=run_settings.first_response_story_seconds,
        carousel=run_settings.first_response_carousel_seconds,
        highlights=run_settings.first_response_highlights_seconds,
    )


def _large_file_config(run_settings):
    return LargeFileConfig(
        enabled=run_settings.large_enabled,
        connect_timeout_seconds=run_settings.large_connect_timeout_s,
        read_timeout_seconds=run_settings.large_read_timeout_s,
        max_megabytes=run_settings.large_max_mb,
    )


def _availability_checker(run_settings):
    if not run_settings.availability_enabled:
        return None
    return InstagramPostAvailabilityChecker(
        min_interval_seconds=run_settings.availability_min_interval_ms / 1000,
        timeout_seconds=run_settings.availability_timeout_ms / 1000,
    )


def _build_observer(connection, settings):
    return build_observer(
        connection,
        level=settings.telemetry_level,
        retention_days=settings.telemetry_retention_days,
    )


def _apply_discards(connection) -> None:
    """A worker takes the discards of the main instance before downloading (feat-uc4-11)."""

    result = auto_sync(connection, None, send=False)
    for item in result.applied:
        print(f"Discards from {item.source}: {item.received} marks (+{item.added} / -{item.removed})")
    if result.error:
        print(f"Discards were not applied: {result.error}")
    auto_downloaded(connection)  # a worker tells what earlier runs downloaded (feat-uc4-15)
    state = auto_scan_state(connection, None, send=False)
    for item in state.applied:
        print(f"Scan state from {item.source}: {item.accounts} accounts ({item.known} in this catalog)")
    if state.error:
        print(f"Scan state was not applied: {state.error}")


def _run_continue(
    *,
    batch_id: int | None = None,
    batch_name: str | None = None,
    dry_run: bool = False,
    account_ids: frozenset[int] | None = None,
    stop_after_failures: int = 0,
    http_only: bool = False,
    http_interval: float | None = None,
    http_limit: int | None = None,
) -> int:
    execution_started_at = datetime.now(timezone.utc)
    configure_app_logging()
    if batch_id is not None and batch_name is not None:
        print("Cannot continue: use only one of --batch-id or --batch-name.")
        return 2

    try:
        settings = load_settings()
    except SettingsError as exc:
        print(f"Cannot continue run: {exc}")
        return 2

    prepare_sqlite(settings.sqlite_db_path)
    connection = connect(settings.sqlite_db_path)
    run_settings = load_run_settings(connection, settings)
    settings = run_settings.apply_to(settings)
    if not dry_run:
        _apply_discards(connection)
    # feat-run-45: an HTTP-only run never opens Telegram.
    telegram_client = (
        None
        if dry_run or http_only
        else TelethonTelegramClient(TelegramClientConfig.from_settings(settings))
    )
    report_paths: list[Path] = []

    try:
        account_repository = AccountRepository(connection)
        url_job_repository = UrlJobRepository(connection)
        download_repository = DownloadRepository(connection)
        run_repository = RunRepository(connection)
        batch_repository = BatchRepository(connection)

        batches = _select_continue_batches(
            batch_repository=batch_repository,
            batch_id=batch_id,
            batch_name=batch_name,
        )
        if not batches:
            print("No resumable batches found in SQLite.")
            return 0

        if dry_run:
            url_job_processor = _DryRunUrlJobProcessor()
        elif http_only:
            from ig_orchestrator.http_fallback.manual import NoConversation

            url_job_processor = UrlJobProcessor(
                url_job_repository=url_job_repository,
                account_repository=account_repository,
                download_repository=download_repository,
                conversation_service=NoConversation(),
                config=UrlJobProcessorConfig(
                    default_working_folder=settings.working_folder,
                    availability_checker=_availability_checker(run_settings),
                    arrival_filter=arrival_filter_for(connection),
                ),
            )
        else:
            if telegram_client is None:
                raise RuntimeError("Telegram client is required for a real run")
            observer = _build_observer(connection, settings)
            conversation_service = BotConversationService(
                observer=observer,
                telegram_client=telegram_client,
                url_job_repository=url_job_repository,
                download_repository=download_repository,
                config=BotConversationConfig(
                    download_folder=settings.telegram_download_target_folder,
                    download_wait_timeout_seconds=settings.download_wait_timeout_seconds,
                    download_stable_seconds=settings.download_stable_seconds,
                    parallel_downloads=settings.telegram_parallel_downloads,
                    watcher_fallback_enabled=settings.telegram_watcher_fallback,
                    response_poll_interval_seconds=run_settings.fallback_poll_ms / 1000,
                    response_fallback_poll_seconds=run_settings.fallback_poll_ms / 1000,
                    use_events=run_settings.use_events,
                    completion_mode=run_settings.completion_mode,
                    grace_seconds=run_settings.grace_ms / 1000,
                    story_attachment_wait_seconds=run_settings.story_attachment_wait_seconds,
                    first_response_timeouts=_first_response_timeouts(run_settings),
                    large_file=_large_file_config(run_settings),
                    **_pacing_config(run_settings),
                ),
                status_callback=_print_bot_status,
            )
            url_job_processor = UrlJobProcessor(
                observer=observer,
                url_job_repository=url_job_repository,
                account_repository=account_repository,
                download_repository=download_repository,
                conversation_service=conversation_service,
                config=UrlJobProcessorConfig(
                    default_working_folder=settings.working_folder,
                    error_notifier=_make_error_notifier(connection, telegram_client),
                    availability_checker=_availability_checker(run_settings),
                    arrival_filter=arrival_filter_for(connection),
                ),
            )
        if http_only and not dry_run:
            http_fallback = _build_http_only_fallback(
                connection=connection,
                settings=settings,
                run_settings=run_settings,
                url_job_repository=url_job_repository,
                account_repository=account_repository,
                url_job_processor=url_job_processor,
                interval=http_interval,
                limit=http_limit,
            )
        else:
            http_fallback = (
                None
                if dry_run or telegram_client is None
                else _build_http_fallback(
                    connection=connection,
                    settings=settings,
                    run_settings=run_settings,
                    telegram_client=telegram_client,
                    url_job_repository=url_job_repository,
                    account_repository=account_repository,
                    url_job_processor=url_job_processor,
                )
            )
        account_orchestrator = AccountOrchestrator(
            account_repository=account_repository,
            url_job_repository=url_job_repository,
            download_repository=download_repository,
            run_repository=run_repository,
            url_job_processor=url_job_processor,
            fallback=http_fallback,
            quarantine=(
                None
                if dry_run or http_only
                else _build_quarantine_guard(
                    connection, settings, run_settings, telegram_client
                )
            ),
            config=AccountOrchestratorConfig(
                default_working_folder=settings.working_folder,
                execution_started_at=execution_started_at,
                max_retries=settings.max_retries,
                retry_base_seconds=settings.retry_base_seconds,
                retry_max_seconds=settings.retry_max_seconds,
                story_max_retries=run_settings.story_max_retries,
                media_not_found_max_retries=run_settings.media_not_found_max_retries,
                no_response_max_retries=run_settings.no_response_max_retries,
                defer_retries=run_settings.global_retry_queue,
                wait_between_retries=not dry_run,
                dry_run=dry_run,
                item_progress_callback=(
                    _print_item_progress
                    if os.environ.get("IG_ORCHESTRATOR_GUI_PROGRESS") == "1"
                    else None
                ),
                url_result_callback=(
                    _print_url_result
                    if os.environ.get("IG_ORCHESTRATOR_GUI_PROGRESS") == "1"
                    else None
                ),
                stop_after_failures=stop_after_failures,
            ),
        )
        batch_orchestrator = BatchOrchestrator(
            batch_repository=batch_repository,
            account_repository=account_repository,
            account_history_repository=AccountHistoryRepository(connection),
            url_job_repository=url_job_repository,
            download_repository=download_repository,
            run_repository=run_repository,
            account_orchestrator=account_orchestrator,
            fallback=http_fallback,
            config=BatchOrchestratorConfig(
                dry_run=dry_run,
                progress_callback=_print_account_progress,
                telegram_download_folder=settings.telegram_download_target_folder,
                default_working_folder=settings.working_folder,
                telegram_client=telegram_client,
                global_retry_queue=run_settings.global_retry_queue,
                wait_between_retries=True,
                only_account_ids=account_ids,
            ),
        )

        async def _process_all():
            results = []
            if telegram_client is None:
                for batch in batches:
                    if batch.id is None:
                        continue
                    results.append(await batch_orchestrator.process_batch(batch.id))
                return results
            async with telegram_client:
                for batch in batches:
                    if batch.id is None:
                        continue
                    results.append(await batch_orchestrator.process_batch(batch.id))
            return results

        results = asyncio.run(_process_all())
        if account_orchestrator.stopped_by_failures:
            # Read by the GUI (feat-gui-37) and by humans.
            print(
                f"[GUI_RUN_STOP] {account_orchestrator.consecutive_failures}",
                flush=True,
            )
            print(
                f"Run stopped after {account_orchestrator.consecutive_failures} "
                "consecutive failed URLs (--stop-after-failures)."
            )
        from ig_orchestrator.db.schema_mode import is_gui_schema

        if not is_gui_schema(connection):
            report_builder = MarkdownReportBuilder(connection)
            for result in results:
                if result.run.id is not None:
                    report_paths.append(
                        report_builder.write(result.run.id, settings.reports_folder)
                    )
    except TelegramClientError as exc:
        print(f"Telegram client failed: {exc}")
        return 1
    except Exception as exc:
        print(f"Run continue failed: {exc}")
        return 1
    finally:
        connection.close()

    print(f"Run continue processed {len(results)} batch(es).")
    for result in results:
        print(f"- {result.batch.batch_name}: {result.summary.summary}")
    print(f"SQLite database: {settings.sqlite_db_path}")
    for report_path in report_paths:
        print(f"Markdown report: {report_path}")
    post_process_result = (
        None
        if dry_run or not report_paths
        else _run_post_process_if_ready(
            settings=settings,
            results=results,
            report_paths=report_paths,
        )
    )
    if any(result.error for result in results):
        return 1
    if post_process_result is not None and not post_process_result.success:
        return 1
    return 0


def _run_post_process_if_ready(
    *,
    settings,
    results: list[BatchOrchestratorResult],
    report_paths: list[Path],
) -> PostProcessResult | None:
    if not settings.post_process_enabled:
        return None

    if any(result.error for result in results):
        print("Manual rename post-processing: skipped because batch processing failed.")
        return None

    expected_reports = sum(1 for result in results if result.run.id is not None)
    if len(report_paths) != expected_reports:
        print("Manual rename post-processing: skipped because report generation was incomplete.")
        return PostProcessResult(
            skipped=True,
            success=False,
            error="Report generation was incomplete.",
        )

    command = settings.post_process_command
    print("Manual rename post-processing: starting.")
    if command is not None:
        print(f"Manual rename post-processing command: {command}")

    result = PostProcessRunner(
        PostProcessConfig(
            enabled=settings.post_process_enabled,
            command=command,
        )
    ).run()
    if result.success:
        print("Manual rename post-processing: success")
    else:
        print("Manual rename post-processing: failed")
        if result.exit_code is not None:
            print(f"Manual rename post-processing exit code: {result.exit_code}")
        if result.error:
            print(result.error)
        if result.stderr:
            print(result.stderr)
    return result


def _parse_account_ids(text: str | None) -> frozenset[int] | None:
    """``--accounts 3,5`` -> ``frozenset({3, 5})``; ``None`` when not given."""

    if text is None:
        return None
    ids = {int(part) for part in text.split(",") if part.strip()}
    if not ids:
        raise SystemExit("--accounts needs at least one account id")
    return frozenset(ids)


def _select_continue_batches(
    *,
    batch_repository: BatchRepository,
    batch_id: int | None,
    batch_name: str | None,
):
    if batch_id is not None:
        batch = batch_repository.get_by_id(batch_id)
        if batch is None:
            raise ValueError(f"Input batch not found: {batch_id}")
        return [batch]
    if batch_name is not None:
        batch = batch_repository.get_by_name(batch_name)
        if batch is None:
            raise ValueError(f"Input batch not found: {batch_name}")
        return [batch]
    return batch_repository.list_with_resumable_work()


def _joined_batch_ids(
    *,
    batch_repository: BatchRepository,
    new_batch_id: int,
    join_after_pending_batch_id: int | None,
    join_before_pending_batch_id: int | None,
) -> list[int]:
    pending_batch_id = (
        join_after_pending_batch_id
        if join_after_pending_batch_id is not None
        else join_before_pending_batch_id
    )
    if pending_batch_id is None:
        return [new_batch_id]
    if pending_batch_id == new_batch_id:
        raise ValueError("The pending batch and new batch must be different")
    _validate_pending_batch(batch_repository, pending_batch_id)
    if join_after_pending_batch_id is not None:
        return [pending_batch_id, new_batch_id]
    return [new_batch_id, pending_batch_id]


def _validate_pending_batch(
    batch_repository: BatchRepository,
    pending_batch_id: int,
) -> None:
    if pending_batch_id <= 0:
        raise ValueError("Pending batch id must be positive")
    pending_batch = batch_repository.get_by_id(pending_batch_id)
    if pending_batch is None:
        raise ValueError(f"Pending input batch not found: {pending_batch_id}")
    if not batch_repository.has_resumable_work(pending_batch_id):
        raise ValueError(f"Batch {pending_batch_id} has no resumable pending work")


def _print_ignored_accounts(parsed_batch) -> None:
    for ignored in parsed_batch.ignored_accounts:
        username = ignored.username or "<blank username>"
        print(
            f"Ignored account #{ignored.account_index} ({username}): "
            f"{ignored.reason}."
        )


def _print_account_progress(current: int, total: int, account) -> None:
    percentage = int((current / total) * 100) if total else 100
    print(
        f"[{current}/{total} | {percentage:3d}%] Processing account: "
        f"{account.username}"
    )


def _pacing_config(run_settings) -> dict[str, object]:
    """Pause between URLs and unresponsive-bot guard for BotConversationConfig."""

    return {
        "between_urls_seconds": float(run_settings.between_urls_seconds),
        # The HTTP fallback / bot-down guard replaces the open-ended wait.
        "stall_guard_enabled": run_settings.stall_enabled
        and not (run_settings.http_enabled or run_settings.botdown_enabled),
        "stall_probe_delay_seconds": float(run_settings.stall_probe_delay_seconds),
    }


def _print_http_status(text: str) -> None:
    # Read by the GUI to show the HTTP fallback / bot-down state in the status bar.
    print(f"[GUI_HTTP_STATUS] {text}", flush=True)


def _build_http_fallback(
    *,
    connection,
    settings,
    run_settings,
    telegram_client,
    url_job_repository,
    account_repository,
    url_job_processor,
):
    """Coordinator for posts/reels the bot leaves unanswered (None when off)."""

    from ig_orchestrator.http_fallback import (
        HttpFallbackConfig,
        HttpFallbackCoordinator,
        InstagramHttpClient,
        TelegramBotProbe,
        ensure_http_fallback_schema,
    )

    config = HttpFallbackConfig.from_run_settings(run_settings)
    if not config.active:
        return None
    ensure_http_fallback_schema(connection)
    probe = (
        TelegramBotProbe(telegram_client, config.probe_urls, config.probe_timeout_seconds)
        if config.botdown_enabled and config.probe_urls
        else None
    )
    return HttpFallbackCoordinator(
        config=config,
        client=InstagramHttpClient(config),
        url_job_repository=url_job_repository,
        account_repository=account_repository,
        processor=url_job_processor,
        download_folder=settings.telegram_download_target_folder,
        probe=probe,
        connection=connection,
        status_callback=_print_http_status,
    )


def _build_http_only_fallback(
    *,
    connection,
    settings,
    run_settings,
    url_job_repository,
    account_repository,
    url_job_processor,
    interval: float | None,
    limit: int | None,
):
    """feat-run-45: coordinator for a run that downloads every post/reel over HTTP."""

    import dataclasses

    from ig_orchestrator.http_fallback import (
        HttpFallbackConfig,
        HttpFallbackCoordinator,
        InstagramHttpClient,
        ensure_http_fallback_schema,
    )

    config = dataclasses.replace(
        HttpFallbackConfig.from_run_settings(run_settings),
        enabled=True,
        posts=True,
        reels=True,
        max_per_run=limit if limit else 1_000_000,
    )
    if interval is not None:
        config = dataclasses.replace(
            config,
            interval_seconds=max(0.0, float(interval)),
            jitter_percent=0,
            night_enabled=False,
        )
    ensure_http_fallback_schema(connection)
    return HttpFallbackCoordinator(
        config=config,
        client=InstagramHttpClient(config),
        url_job_repository=url_job_repository,
        account_repository=account_repository,
        processor=url_job_processor,
        download_folder=settings.telegram_download_target_folder,
        connection=connection,
        status_callback=_print_http_status,
        http_only=True,
    )


def _build_quarantine_guard(connection, settings, run_settings, telegram_client):
    """feat-uc2-33: account quarantine during the run (GUI database only)."""

    if not is_gui_schema(connection):
        return None
    from ig_orchestrator.quarantine.guard import QuarantineGuard, QuarantinePolicy
    from ig_orchestrator.telegram.notify_service import (
        deliver_notification,
        notifications_enabled,
    )

    async def _notify(text: str) -> None:
        if notifications_enabled(connection):
            await deliver_notification(connection, telegram_client, text)

    return QuarantineGuard(
        connection,
        QuarantinePolicy.from_run_settings(run_settings),
        notifier=_notify,
        working_folder=settings.working_folder,
        echo=lambda text: print(text, flush=True),
    )


def _print_bot_status(status: str) -> None:
    # Read by the GUI to show "bot waiting" in the status bar (and by humans).
    print(f"[GUI_BOT_STATUS] {status}", flush=True)
    if status == "STALLED":
        print("The bot stopped answering: waiting for it before sending more URLs.")
    else:
        print("The bot answered again: continuing.")


def _print_url_result(account, job, is_retry: bool) -> None:
    """One line per attempt for the GUI status bar (feat-gui-37): ``OK`` or ``FAIL <error>``."""

    if job.status.value == "COMPLETED":
        outcome = "OK"
    else:
        outcome = f"FAIL {(job.last_error_type or job.status.value).replace(' ', '_')}"
    retry_text = " retry" if is_retry else ""
    print(f"[GUI_URL_RESULT] {account.username}: {outcome}{retry_text}", flush=True)


def _print_item_progress(current: int, total: int, account, job, is_retry: bool) -> None:
    percentage = int((current / total) * 100) if total else 100
    retry_text = " retry" if is_retry else ""
    print(
        f"[GUI_ITEM_PROGRESS] {account.username}: "
        f"{percentage}% ({current}/{total}){retry_text}"
    )
