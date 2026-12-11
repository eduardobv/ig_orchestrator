"""Posts/reels of private accounts that Chrome downloaded during the scan (feat-gui-51).

The download bot cannot open the posts of a private account. When the userscript scans one (the
session follows it) it downloads the new posts/reels itself into Chrome's download folder, which is the
app's working folder: ``<user>/<pk>.<ext>`` and ``<user>/reels/<pk>.mp4``. Once the batch is saved,
``record_chrome_downloads`` marks those URLs COMPLETED with their files, so the run never sends them to
the bot. A URL whose files are not on disk stays pending and the run downloads it over HTTP
(``HttpFallbackCoordinator.download_private``). No Tk, no network.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from sqlite3 import Connection

from ig_orchestrator.chrome_scan.result import ImportPlan, publication_key
from ig_orchestrator.logging_config import get_logger

logger = get_logger()


@dataclass(slots=True)
class ChromeDownloadOutcome:
    completed: int = 0  # URLs marked COMPLETED with their files
    missing: list[str] = field(default_factory=list)  # URLs whose files were not found: left pending


def ensure_chrome_downloads_schema(connection: Connection) -> None:
    """Side table like ``http_downloads``: which URL jobs Chrome downloaded (GUI database only)."""

    from ig_orchestrator.db.schema_mode import is_gui_schema

    if not is_gui_schema(connection):
        return  # the v1 rollback database is never extended
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS chrome_downloads (
            url_job_id INTEGER PRIMARY KEY,
            files_count INTEGER NOT NULL DEFAULT 0,
            downloaded_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )
    connection.commit()


def chrome_downloaded_job_ids(connection: Connection, job_ids: list[int]) -> set[int]:
    """Subset of ``job_ids`` whose files came from Chrome (empty if never used)."""

    if not job_ids:
        return set()
    try:
        placeholders = ",".join("?" for _ in job_ids)
        rows = connection.execute(
            f"SELECT url_job_id FROM chrome_downloads WHERE url_job_id IN ({placeholders})", job_ids
        ).fetchall()
    except Exception:
        return set()
    return {int(row[0]) for row in rows}


def _resolve_files(working_root: Path, relative_files: list[str]) -> list[Path] | None:
    paths = [working_root.joinpath(*relative.split("/")) for relative in relative_files]
    return paths if paths and all(path.is_file() for path in paths) else None


def record_chrome_downloads(
    connection: Connection, batch_id: int, plan: ImportPlan, working_root: Path | str | None
) -> ChromeDownloadOutcome:
    """Mark as COMPLETED, with their files, the URLs of *batch_id* that Chrome already downloaded."""

    # Imported here: the db package pulls the repositories (and their models) only when needed.
    from ig_orchestrator.db import DownloadRepository, UrlJobRepository
    from ig_orchestrator.filesystem.file_classifier import classify_file_media_type
    from ig_orchestrator.models import DownloadFile, DownloadFileStatus, UrlJobStatus

    outcome = ChromeDownloadOutcome()
    wanted = [item for item in plan.importable if item.chrome_files]
    if not wanted:
        return outcome
    if working_root is None:  # no working folder configured: the run downloads them over HTTP
        outcome.missing = [url for item in wanted for url in item.chrome_files]
        return outcome
    ensure_chrome_downloads_schema(connection)
    root = Path(working_root)
    jobs = UrlJobRepository(connection)
    downloads = DownloadRepository(connection)
    for item in wanted:
        row = connection.execute(
            "SELECT id FROM accounts WHERE batch_id = ? AND username = ? COLLATE NOCASE",
            (batch_id, item.result.username),
        ).fetchone()
        if row is None:
            outcome.missing.extend(item.chrome_files)
            continue
        by_media: dict[int, tuple[int, str]] = {}
        for job_id, url, status in connection.execute(
            "SELECT id, url, status FROM url_jobs WHERE account_id = ?", (row[0],)
        ).fetchall():
            key = publication_key(str(url))
            if key is not None:
                by_media[key[0]] = (int(job_id), str(status))
        for url, relative_files in item.chrome_files.items():
            key = publication_key(url)
            match = by_media.get(key[0]) if key else None
            paths = _resolve_files(root, relative_files)
            if match is None or paths is None:
                logger.warning("Chrome download not found on disk, left pending: {} files={}", url, relative_files)
                outcome.missing.append(url)
                continue
            job_id, status = match
            if status == UrlJobStatus.COMPLETED.value:
                continue
            for path in paths:
                downloads.create(
                    DownloadFile(
                        url_job_id=job_id,
                        original_path=path,
                        working_path=path,
                        media_type=classify_file_media_type(path),
                        file_extension=path.suffix.lower(),
                        file_size=path.stat().st_size,
                        status=(
                            DownloadFileStatus.CLASSIFIED_AS_REEL
                            if path.parent.name.casefold() == "reels"
                            else DownloadFileStatus.CLASSIFIED_AS_POST
                        ),
                    )
                )
            now = datetime.now(timezone.utc)
            jobs.update_status(job_id, UrlJobStatus.COMPLETED, started_at=now, finished_at=now)
            connection.execute(
                "INSERT INTO chrome_downloads (url_job_id, files_count, downloaded_at) VALUES (?, ?, datetime('now'))"
                " ON CONFLICT(url_job_id) DO UPDATE SET files_count = excluded.files_count,"
                " downloaded_at = excluded.downloaded_at",
                (job_id, len(paths)),
            )
            outcome.completed += 1
    connection.commit()
    return outcome


__all__ = [
    "ChromeDownloadOutcome",
    "chrome_downloaded_job_ids",
    "ensure_chrome_downloads_schema",
    "record_chrome_downloads",
]
