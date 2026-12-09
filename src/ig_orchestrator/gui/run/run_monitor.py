"""Live run monitor (feat-run-41): progress, colour, Bot/Http counters and ETA.

Pure logic over SQLite so it is testable without Tk. The GUI polls
``RunMonitor.snapshot()`` while a batch / account run is running and paints the
status bar and the thin progress line from the result.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from sqlite3 import Connection

from ig_orchestrator.orchestration.run_settings import RunSettings

# Single highlight colour (light green) for the progress line and the running account.
DEFAULT_COLORS = {"ok": "#9be3ae"}
COLOR_KEYS = {name: f"gui.progress_color.{name}" for name in DEFAULT_COLORS}
# Yellow / red were removed in v4.29.1: their stored values are deleted on the next save.
_OBSOLETE_COLOR_KEYS = ("gui.progress_color.warn", "gui.progress_color.error")

TONE_OK, TONE_WARN, TONE_ERROR = "ok", "warn", "error"
_CLOSED = ("COMPLETED", "FAILED_FINAL")
_FALLBACK_URL_SECONDS = 20.0
_MIN_SAMPLES_FOR_PACE = 3


# ---------------------------------------------------------------- colours
def load_progress_colors(connection: Connection) -> dict[str, str]:
    colors = dict(DEFAULT_COLORS)
    try:
        for name, key in COLOR_KEYS.items():
            row = connection.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
            if row is not None and str(row[0]).strip():
                colors[name] = str(row[0]).strip()
    except Exception:  # noqa: BLE001 - v1 database / no app_settings
        pass
    return colors


def save_progress_colors(connection: Connection, colors: dict[str, str]) -> None:
    """Store only the colours that differ from the defaults."""

    for key in _OBSOLETE_COLOR_KEYS:
        connection.execute("DELETE FROM app_settings WHERE key = ?", (key,))
    for name, key in COLOR_KEYS.items():
        value = colors.get(name, DEFAULT_COLORS[name])
        if value.lower() == DEFAULT_COLORS[name].lower():
            connection.execute("DELETE FROM app_settings WHERE key = ?", (key,))
        else:
            connection.execute(
                "INSERT INTO app_settings (key, value, value_type, updated_at) "
                "VALUES (?, ?, 'TEXT', datetime('now')) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                (key, value),
            )
    connection.commit()


# ---------------------------------------------------------------- formatting
def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "--"
    total = max(0, int(round(seconds)))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m" if total >= 600 else f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def run_config_lines(run: RunSettings) -> list[str]:
    """The settings that decide how long a run takes, one per line (for the log)."""

    return [
        f"- Pausa entre URLs (s) = {run.between_urls_seconds}",
        f"- Espera entre cuentas (s) = {run.accountcheck_interval_seconds}",
        f"- Reintentos máximos por URL = {run.max_retries}",
        f"- Reintentos máximos sin respuesta del bot = {run.no_response_max_retries}",
        f"- Espera base de reintento (s) = {run.retry_base_seconds}",
        f"- Espera máxima de reintento (s) = {run.retry_max_seconds}",
        f"- Primera respuesta reel/post (s) = {run.first_response_seconds}",
        f"- Primera respuesta story (s) = {run.first_response_story_seconds}",
        f"- Primera respuesta carrusel (s) = {run.first_response_carousel_seconds}",
        f"- Sondeo con bot parado (s) = {run.stall_probe_delay_seconds}",
    ]


# ---------------------------------------------------------------- estimate
def telemetry_averages(connection: Connection) -> dict[str, float]:
    """Mean seconds per URL type over the latest completed attempts ({} without data)."""

    try:
        rows = connection.execute(
            """
            SELECT publication_type, AVG(t_total_ms) / 1000.0 FROM (
                SELECT publication_type, t_total_ms FROM url_job_attempts
                WHERE outcome = 'COMPLETED' AND t_total_ms > 0
                ORDER BY id DESC LIMIT 400)
            GROUP BY publication_type
            """
        ).fetchall()
    except Exception:  # noqa: BLE001 - telemetry tables may not exist
        return {}
    return {str(r[0]): float(r[1]) for r in rows if r[0] is not None and r[1]}


def _config_seconds(run: RunSettings, publication_type: str) -> float:
    kind = (publication_type or "").upper()
    first = (
        run.first_response_story_seconds
        if "STOR" in kind
        else run.first_response_carousel_seconds
        if "CAROUSEL" in kind or "ALBUM" in kind
        else run.first_response_seconds
    )
    return float(min(first, 15) + run.stable_seconds)


def estimate_urls_seconds(
    by_type: dict[str, float], run: RunSettings, averages: dict[str, float]
) -> float:
    """Time for ``by_type`` URLs, including the pause after each one (not between accounts)."""

    pause = float(run.between_urls_seconds)
    total = 0.0
    for kind, count in by_type.items():
        per_url = averages.get(kind) or _config_seconds(run, kind) or _FALLBACK_URL_SECONDS
        total += count * (per_url + pause)
    return total


def estimate_accounts_wait_seconds(accounts: int, run: RunSettings) -> float:
    return max(0, accounts - 1) * float(run.accountcheck_interval_seconds)


# ---------------------------------------------------------------- snapshot
@dataclass(frozen=True, slots=True)
class RunSnapshot:
    username: str
    account_remaining: int
    account_fraction: float  # bar: share of the current account already closed
    bot_count: int
    http_count: int
    last_via_http: bool
    eta_seconds: float | None
    percent: int  # of the run scope
    tone: str  # ok / warn / error


def build_status_text(snap: RunSnapshot) -> str:
    bot, http = f"Bot[{snap.bot_count}]", f"Http[{snap.http_count}]"
    via = f"{http} {bot}" if snap.last_via_http else f"{bot} {http}"
    if not snap.http_count and not snap.last_via_http:
        via = bot
    elif not snap.bot_count and snap.last_via_http:
        via = http
    return (
        f"{snap.username or '-'} - {snap.account_remaining} restantes - {via} | "
        f"Tiempo restante batch: {format_duration(snap.eta_seconds)} - "
        f"Porcentaje descargado: {snap.percent}%"
    )


class RunMonitor:
    """Tracks one run: baseline at start, then a cheap snapshot per poll."""

    def __init__(
        self,
        connection: Connection,
        batch_id: int,
        run_settings: RunSettings,
        *,
        account_ids: frozenset[int] | None = None,
    ) -> None:
        self.connection = connection
        self.batch_id = batch_id
        self.run = run_settings
        self.account_ids = account_ids
        self.started = time.monotonic()
        self.current_username = ""
        self._scope = self._scope_account_ids()
        stats = self._scope_stats()
        self.initial_open = stats["open"]
        self.baseline_failed = stats["failed"]
        self.baseline_retries = stats["retries"]
        self._avg = telemetry_averages(connection)

    # -- scope ----------------------------------------------------------
    def _scope_account_ids(self) -> list[int]:
        rows = self.connection.execute(
            "SELECT id FROM accounts WHERE batch_id = ?", (self.batch_id,)
        ).fetchall()
        ids = [int(r[0]) for r in rows]
        if self.account_ids is not None:
            ids = [i for i in ids if i in self.account_ids]
        return ids

    def _in(self, ids: list[int]) -> tuple[str, list[int]]:
        return ",".join("?" for _ in ids) or "NULL", ids

    def _scope_stats(self) -> dict[str, int]:
        marks, params = self._in(self._scope)
        row = self.connection.execute(
            f"""
            SELECT COUNT(*),
                   SUM(CASE WHEN status NOT IN ('COMPLETED','FAILED_FINAL') THEN 1 ELSE 0 END),
                   SUM(CASE WHEN status = 'COMPLETED' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN status = 'FAILED_FINAL' THEN 1 ELSE 0 END),
                   SUM(retries)
            FROM url_jobs WHERE account_id IN ({marks})
            """,
            params,
        ).fetchone()
        return {
            "total": int(row[0] or 0),
            "open": int(row[1] or 0),
            "completed": int(row[2] or 0),
            "failed": int(row[3] or 0),
            "retries": int(row[4] or 0),
        }

    def _open_by_type(self) -> dict[str, int]:
        marks, params = self._in(self._scope)
        rows = self.connection.execute(
            f"""
            SELECT publication_type, COUNT(*) FROM url_jobs
            WHERE account_id IN ({marks}) AND status NOT IN ('COMPLETED','FAILED_FINAL')
            GROUP BY publication_type
            """,
            params,
        ).fetchall()
        return {str(r[0]): int(r[1]) for r in rows}

    # -- estimate -------------------------------------------------------
    def estimate_seconds(self, open_total: int | None = None, accounts_left: int | None = None) -> float | None:
        by_type = self._open_by_type()
        remaining = sum(by_type.values()) if open_total is None else open_total
        if remaining <= 0:
            return 0.0
        done_now = max(0, self.initial_open - remaining)
        elapsed = time.monotonic() - self.started
        if done_now >= _MIN_SAMPLES_FOR_PACE and elapsed > 0:
            # Observed pace already contains pauses, waits and retries.
            return remaining * (elapsed / done_now)
        left = accounts_left if accounts_left is not None else self._accounts_left()
        return estimate_urls_seconds(by_type, self.run, self._avg) + estimate_accounts_wait_seconds(
            left, self.run
        )

    def _accounts_left(self) -> int:
        marks, params = self._in(self._scope)
        row = self.connection.execute(
            f"SELECT COUNT(DISTINCT account_id) FROM url_jobs WHERE account_id IN ({marks}) "
            "AND status NOT IN ('COMPLETED','FAILED_FINAL')",
            params,
        ).fetchone()
        return int(row[0] or 0)

    # -- snapshot -------------------------------------------------------
    def set_current(self, username: str) -> None:
        self.current_username = username

    def _http_info(self) -> tuple[int, int, bool]:
        """(bot, http, last completed URL went over HTTP) accumulated for the batch."""

        completed = int(
            self.connection.execute(
                "SELECT COUNT(*) FROM url_jobs j JOIN accounts a ON a.id = j.account_id "
                "WHERE a.batch_id = ? AND j.status = 'COMPLETED'",
                (self.batch_id,),
            ).fetchone()[0]
            or 0
        )
        try:
            http = int(
                self.connection.execute(
                    "SELECT COUNT(*) FROM http_downloads h JOIN url_jobs j ON j.id = h.url_job_id "
                    "JOIN accounts a ON a.id = j.account_id WHERE a.batch_id = ? AND j.status = 'COMPLETED'",
                    (self.batch_id,),
                ).fetchone()[0]
                or 0
            )
            last = self.connection.execute(
                "SELECT j.id, (SELECT 1 FROM http_downloads h WHERE h.url_job_id = j.id) "
                "FROM url_jobs j JOIN accounts a ON a.id = j.account_id "
                "WHERE a.batch_id = ? AND j.status = 'COMPLETED' ORDER BY j.updated_at DESC, j.id DESC LIMIT 1",
                (self.batch_id,),
            ).fetchone()
        except Exception:  # noqa: BLE001 - http_downloads is created lazily
            return completed, 0, False
        return max(0, completed - http), http, bool(last and last[1])

    def snapshot(self) -> RunSnapshot:
        stats = self._scope_stats()
        total, closed = stats["total"], stats["completed"] + stats["failed"]
        percent = int(closed * 100 / total) if total else 100

        remaining, fraction = 0, 0.0
        account = None
        if self.current_username:
            account = self.connection.execute(
                "SELECT id FROM accounts WHERE batch_id = ? AND username = ? COLLATE NOCASE",
                (self.batch_id, self.current_username),
            ).fetchone()
        if account is not None:
            row = self.connection.execute(
                "SELECT COUNT(*), SUM(CASE WHEN status IN ('COMPLETED','FAILED_FINAL') THEN 1 ELSE 0 END) "
                "FROM url_jobs WHERE account_id = ?",
                (int(account[0]),),
            ).fetchone()
            account_total, account_closed = int(row[0] or 0), int(row[1] or 0)
            remaining = account_total - account_closed
            fraction = account_closed / account_total if account_total else 1.0

        if stats["failed"] > self.baseline_failed:
            tone = TONE_ERROR
        elif stats["retries"] > self.baseline_retries:
            tone = TONE_WARN
        else:
            tone = TONE_OK
        bot, http, last_http = self._http_info()
        return RunSnapshot(
            username=self.current_username,
            account_remaining=remaining,
            account_fraction=fraction,
            bot_count=bot,
            http_count=http,
            last_via_http=last_http,
            eta_seconds=self.estimate_seconds(stats["open"]),
            percent=percent,
            tone=tone,
        )

    def _files_of(self, username: str) -> int:
        for column in ("batch_url_id", "url_job_id"):  # v2 / v1 column names
            try:
                row = self.connection.execute(
                    f"SELECT COUNT(*) FROM downloaded_files f JOIN url_jobs j ON j.id = f.{column} "
                    "JOIN accounts a ON a.id = j.account_id WHERE a.batch_id = ? AND a.username = ?",
                    (self.batch_id, username),
                ).fetchone()
                return int(row[0] or 0)
            except Exception:  # noqa: BLE001 - other schema flavour
                continue
        return 0

    # -- log summary ----------------------------------------------------
    def final_summary(self) -> list[str]:
        """Account and batch lines for the end of a run, read from SQLite."""

        lines: list[str] = []
        marks, params = self._in(self._scope)
        accounts = self.connection.execute(
            f"""
            SELECT a.username, COUNT(j.id),
                   SUM(CASE WHEN j.status='COMPLETED' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN j.status='FAILED_FINAL' THEN 1 ELSE 0 END)
            FROM accounts a LEFT JOIN url_jobs j ON j.account_id = a.id
            WHERE a.id IN ({marks}) GROUP BY a.id ORDER BY a.id
            """,
            params,
        ).fetchall()
        if self.account_ids is not None:
            for name, total, done, failed in accounts:
                files = self._files_of(name)
                lines.append(
                    f"@{name}: {int(done or 0)}/{int(total or 0)} URLs completadas, "
                    f"{int(failed or 0)} fallidas, {int(files or 0)} archivos."
                )
        rows = self.connection.execute(
            "SELECT status, renamed_at IS NOT NULL FROM accounts WHERE batch_id = ?", (self.batch_id,)
        ).fetchall()
        done = sum(1 for status, renamed in rows if status == "COMPLETED" or renamed)
        retry = self.connection.execute(
            "SELECT COUNT(DISTINCT j.account_id) FROM url_jobs j JOIN accounts a ON a.id = j.account_id "
            "WHERE a.batch_id = ? AND j.status IN ('SENT_TO_BOT','WAITING_DOWNLOAD','RETRY_PENDING','FAILED_TEMPORARY')",
            (self.batch_id,),
        ).fetchone()[0]
        lines.append(
            f"Batch {self.batch_id}: {done}/{len(rows)} cuentas completas, "
            f"{int(retry or 0)} con URLs en reintento, {len(rows) - done} pendientes."
        )
        return lines


__all__ = [
    "COLOR_KEYS",
    "DEFAULT_COLORS",
    "RunMonitor",
    "RunSnapshot",
    "TONE_ERROR",
    "TONE_OK",
    "TONE_WARN",
    "build_status_text",
    "format_duration",
    "load_progress_colors",
    "run_config_lines",
    "save_progress_colors",
]
