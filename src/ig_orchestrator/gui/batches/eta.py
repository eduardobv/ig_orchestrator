"""Estimated time to finish a batch and date formatting for the batches dialog (feat-gui-eta)."""

from __future__ import annotations

from datetime import datetime
from sqlite3 import Connection

_PENDING_STATUSES = (
    "PENDING",
    "SENT_TO_BOT",
    "WAITING_DOWNLOAD",
    "RETRY_PENDING",
    "FAILED_TEMPORARY",
)
_SAMPLE_ATTEMPTS = 300


def format_batch_date(value: str) -> str:
    """Format a stored timestamp as ``YYYY-MM-DD HH:MM.SS`` (raw text if unparsable)."""

    text = str(value).strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text
    return parsed.strftime("%Y-%m-%d %H:%M.%S")


def average_seconds_per_url(connection: Connection) -> float | None:
    """Mean wall time of the latest completed attempts (telemetry); None without data."""

    try:
        rows = connection.execute(
            """
            SELECT t_total_ms FROM url_job_attempts
            WHERE outcome = 'COMPLETED' AND t_total_ms IS NOT NULL AND t_total_ms > 0
            ORDER BY id DESC LIMIT ?
            """,
            (_SAMPLE_ATTEMPTS,),
        ).fetchall()
    except Exception:  # telemetry tables may not exist yet
        return None
    if not rows:
        return None
    return sum(int(row[0]) for row in rows) / len(rows) / 1000.0


def pending_url_counts(connection: Connection) -> dict[int, int]:
    """Input URLs still to process per batch id."""

    placeholders = ", ".join("?" for _ in _PENDING_STATUSES)
    rows = connection.execute(
        f"""
        SELECT a.batch_id AS batch_id, COUNT(*) AS pending
        FROM url_jobs j JOIN accounts a ON a.id = j.account_id
        WHERE j.source = 'INPUT_URL' AND j.status IN ({placeholders})
        GROUP BY a.batch_id
        """,
        _PENDING_STATUSES,
    ).fetchall()
    return {int(row["batch_id"]): int(row["pending"]) for row in rows}


def estimate_seconds(
    pending_urls: int, average_seconds: float | None, between_urls_seconds: float
) -> float | None:
    """Pending URLs x (average attempt time + pause between URLs); None if unknown."""

    if pending_urls <= 0 or average_seconds is None:
        return None
    return pending_urls * (average_seconds + max(0.0, between_urls_seconds))


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    total = int(round(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    if minutes:
        return f"{minutes} min {secs:02d} s"
    return f"{secs} s"
