"""Discarded media that is downloaded again goes straight to the trash (feat-uc2-36). No Qt.

Only reads the v1 rollback database (it has no ``media_discarded`` table, so nothing happens there).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from sqlite3 import Connection

from ig_orchestrator.db.discarded import DiscardedRepository
from ig_orchestrator.filesystem.run_lock import execution_running, lock_folder_for
from ig_orchestrator.logging_config import get_logger
from ig_orchestrator.media_viewer.files import Entry, file_kind, media_id_of
from ig_orchestrator.media_viewer.trash import TrashService

logger = get_logger()


def _account_folder(path: Path, root: Path) -> str:
    """First folder below the root; ``''`` for a loose file."""

    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return ""
    return parts[0] if len(parts) > 1 else ""


def trash_arrivals(connection: Connection, files: Iterable[Path], root: Path) -> list[Path]:
    """Move to the viewer's trash the *files* (below *root*) the user had discarded; the ones moved."""

    repository = DiscardedRepository(connection)
    hits = [
        Path(path)
        for path in files
        if file_kind(Path(path).name) != "other"
        and (media_id := media_id_of(Path(path).name))
        and repository.is_discarded(media_id, _account_folder(Path(path), Path(root)))
    ]
    if not hits:
        return []
    marks = lock_folder_for(Path(root))
    service = TrashService(Path(root), discards=repository, running=lambda: execution_running(marks))
    result = service.delete([Entry(path) for path in hits], arrival=True)
    for path in result.deleted:
        logger.info("Discarded media arrived again, moved to the trash: {}", path)
    for name, reason in result.skipped:
        logger.warning("Discarded media arrived again and could not be moved: {} ({})", name, reason)
    for warning in result.warnings:
        logger.warning("Discard not recorded: {}", warning)
    return result.deleted


def sweep_files(connection: Connection, files: Iterable[Path], root: Path) -> list[Path]:
    """``trash_arrivals`` that never fails the operation that brought the files."""

    try:
        return trash_arrivals(connection, files, Path(root))
    except OSError:
        logger.warning("Sweeping the discarded media failed", exc_info=True)
        return []


def sweep_accounts(connection: Connection, usernames: Iterable[str], root: Path | str | None) -> list[Path]:
    """Same, over the account folders Chrome downloads into (its files are not reported by name)."""

    if root is None:
        return []
    files: list[Path] = []
    for username in {u.casefold(): u for u in usernames}.values():
        folder = Path(root) / username
        if folder.is_dir():
            files.extend(path for path in folder.rglob("*") if path.is_file())
    return sweep_files(connection, files, Path(root))


def arrival_filter_for(connection: Connection) -> Callable[[list[Path], Path], list[Path]]:
    return lambda files, root: trash_arrivals(connection, files, root)
