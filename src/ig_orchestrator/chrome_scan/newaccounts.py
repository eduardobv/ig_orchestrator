"""Scan of new accounts from Chrome (feat-gui-66, no Tk, no network).

Plan side of ``tasks/spikes/spike_new_accounts_scan.md``: the accounts the user ticked in «Posibles cuentas a
seguir» become a ``NewScanPlan`` that serialises to the **``ig-newscan-job/1``** the userscript reads. The
script only *reads* (owner id, first post date, post/reel/highlight URLs); nothing is downloaded from Chrome.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from sqlite3 import Connection
from urllib.parse import urlparse

from ig_orchestrator.chrome_scan.feed import (
    CANDIDATE_DISMISSED,
    CANDIDATE_RENAMED,
    ORIGIN_CATALOG,
    CandidateAccount,
)
from ig_orchestrator.chrome_scan.job import _stamp
from ig_orchestrator.chrome_scan.result import publication_key
from ig_orchestrator.chrome_scan.speed import SpeedProfile, _read, _write

NEWSCAN_JOB_SCHEMA = "ig-newscan-job/1"
DEFAULT_PATH = r"G:\4K Stogram\02.NEWS"
PATH_KEY = "chrome.newscan.path"
MAX_ACCOUNTS = 50  # per job; same cap as the normal scan (script side: ``NEWSCAN_MAX_CUENTAS``)
DEFAULT_MAX_PAGES = 400  # scroll steps per tab: a safety cap, not a goal (an account of thousands of posts fits)
MAX_PAGES_LIMIT = 5000
_USERNAME = re.compile(r"^[A-Za-z0-9._]{1,30}$")


class NewScanError(ValueError):
    """The plan is not valid (no accounts, bad username, too many accounts…)."""


@dataclass(frozen=True, slots=True)
class NewScanOptions:
    max_pages: int = DEFAULT_MAX_PAGES
    delay_between_accounts_s: tuple[int, int] = (20, 60)
    delay_between_steps_ms: tuple[int, int] = (2500, 6000)
    speed_mode: str = "medium"

    @classmethod
    def from_profile(cls, profile: SpeedProfile, max_pages: int = DEFAULT_MAX_PAGES) -> "NewScanOptions":
        return cls(
            max_pages=max_pages,
            delay_between_accounts_s=profile.accounts_s,
            delay_between_steps_ms=profile.steps_ms,
            speed_mode=profile.mode,
        )

    def clamped(self) -> "NewScanOptions":
        return NewScanOptions(
            max_pages=max(1, min(MAX_PAGES_LIMIT, int(self.max_pages))),
            delay_between_accounts_s=self.delay_between_accounts_s,
            delay_between_steps_ms=self.delay_between_steps_ms,
            speed_mode=self.speed_mode,
        )


@dataclass(frozen=True, slots=True)
class NewScanAccount:
    username: str
    path: str  # folder that will hold the account (``destination_path``), editable per account


@dataclass(slots=True)
class NewScanPlan:
    accounts: list[NewScanAccount] = field(default_factory=list)
    default_path: str = DEFAULT_PATH
    options: NewScanOptions = field(default_factory=NewScanOptions)
    job_id: str = ""
    created_at: str = ""

    def validate(self) -> None:
        if not self.accounts:
            raise NewScanError("No hay cuentas que escanear.")
        if len(self.accounts) > MAX_ACCOUNTS:
            raise NewScanError(f"Máximo {MAX_ACCOUNTS} cuentas por escaneo (hay {len(self.accounts)}).")
        seen: set[str] = set()
        for account in self.accounts:
            if not _USERNAME.match(account.username):
                raise NewScanError(f"Usuario no válido: {account.username!r}")
            key = account.username.casefold()
            if key in seen:
                raise NewScanError(f"Cuenta repetida: {account.username}")
            seen.add(key)

    def set_path(self, username: str, path: str) -> None:
        """Override the folder of one account (empty = the default path)."""

        self.accounts = [
            NewScanAccount(a.username, path.strip() or self.default_path) if a.username.casefold() == username.casefold() else a
            for a in self.accounts
        ]

    def set_all_paths(self, path: str) -> None:
        self.default_path = path.strip() or DEFAULT_PATH
        self.accounts = [NewScanAccount(a.username, self.default_path) for a in self.accounts]

    def to_dict(self) -> dict:
        self.validate()
        options = self.options.clamped()
        return {
            "schema": NEWSCAN_JOB_SCHEMA,
            "job_id": self.job_id,
            "created_at": self.created_at,
            "options": {
                "max_pages": options.max_pages,
                "delay_between_accounts_s": list(options.delay_between_accounts_s),
                "delay_between_steps_ms": list(options.delay_between_steps_ms),
                "speed_mode": options.speed_mode,
            },
            "accounts": [{"username": a.username, "path": a.path or self.default_path} for a in self.accounts],
        }


# ------------------------------------------------------------------------------ choosing accounts


def can_tick(account: CandidateAccount) -> bool:
    """A candidate can be ticked unless it was dismissed or marked as renamed (not new)."""

    return account.status not in (CANDIDATE_DISMISSED, CANDIDATE_RENAMED)


def tick_by_default(account: CandidateAccount) -> bool:
    """«Marcar visibles» ticks those that may be new; catalog accounts (already in the app) are not ticked."""

    return can_tick(account) and account.origin != ORIGIN_CATALOG and account.batch_id is None


def plan_from_candidates(
    accounts: list[CandidateAccount],
    *,
    default_path: str = DEFAULT_PATH,
    options: NewScanOptions | None = None,
    now: datetime | None = None,
) -> NewScanPlan:
    """Plan for the ticked candidates (order kept, repeated usernames dropped)."""

    path = default_path.strip() or DEFAULT_PATH
    chosen: list[NewScanAccount] = []
    seen: set[str] = set()
    for account in accounts:
        key = account.username.casefold()
        if key in seen or not can_tick(account):
            continue
        seen.add(key)
        chosen.append(NewScanAccount(account.username, path))
    plan = NewScanPlan(
        chosen, path, (options or NewScanOptions()).clamped(), **_stamp(now or datetime.now(timezone.utc), "newscan")
    )
    plan.validate()
    return plan


# ------------------------------------------------------------------------------ settings and job file


def load_default_path(connection: Connection) -> str:
    return _read(connection, PATH_KEY) or DEFAULT_PATH


def save_default_path(connection: Connection, path: str) -> None:
    _write(connection, PATH_KEY, path.strip() or DEFAULT_PATH)
    connection.commit()


def save_newscan_job_file(plan: NewScanPlan, directory: Path) -> tuple[Path, str]:
    """Write ``<job_id>.json`` (as ``save_job_file`` does for a normal scan) and return it with the JSON text."""

    text = json.dumps(plan.to_dict(), ensure_ascii=False, indent=2)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{plan.job_id}.json"
    path.write_text(text, encoding="utf-8")
    return path, text


# ------------------------------------------------------------------------------ result (feat-gui-67)

NEWSCAN_RESULT_SCHEMA = "ig-newscan-result/1"
STATUS_OK = "OK"
STATUS_CUTOFF = "CUTOFF_NOT_REACHED"  # max_pages reached: the first post date cannot be trusted
NEWSCAN_STATUSES = frozenset(
    {STATUS_OK, "NOT_FOUND", "PRIVATE_NO_ACCESS", "RATE", "ERROR", "USERNAME_CHANGED", STATUS_CUTOFF}
)
_DIGITS = re.compile(r"^\d+$")
_HIGHLIGHT = re.compile(r"/stories/highlights/(\d{8,25})(?:/|$|\?)")
_KIND_SEGMENTS = {"p", "reel", "reels", "tv"}


class NewScanResultError(ValueError):
    """The text is not a valid ``ig-newscan-result/1`` for a known job."""


@dataclass(slots=True)
class NewScanAccountResult:
    username: str
    status: str
    owner_id: str = ""
    current_username: str = ""
    first_post_date: str = ""  # YYYY-MM-DD, only with status OK
    first_post_media_id: str = ""
    path: str = ""
    posts: list[str] = field(default_factory=list)  # canonical https://www.instagram.com/p/CODE/
    reels: list[str] = field(default_factory=list)  # canonical https://www.instagram.com/reel/CODE/
    highlights: list[str] = field(default_factory=list)  # https://www.instagram.com/stories/highlights/<id>/
    private: bool = False
    pages_scanned: int = 0
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "username": self.username,
            "status": self.status,
            "owner_id": self.owner_id,
            "current_username": self.current_username or None,
            "first_post_date": self.first_post_date,
            "first_post_media_id": self.first_post_media_id,
            "path": self.path,
            "posts": list(self.posts),
            "reels": list(self.reels),
            "highlights": list(self.highlights),
            "private": self.private,
            "pages_scanned": self.pages_scanned,
            "notes": list(self.notes),
        }

    @property
    def url_count(self) -> int:
        return len(self.posts) + len(self.reels) + len(self.highlights)


@dataclass(slots=True)
class NewScanResult:
    job_id: str
    aborted: str | None
    started_at: str
    finished_at: str
    accounts: list[NewScanAccountResult]


def _id_string(value: object, label: str) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, bool) or not isinstance(value, str):
        raise NewScanResultError(f"{label} debe ser string (los ids superan 2^53)")
    if not _DIGITS.match(value):
        raise NewScanResultError(f"{label} no es numérico: {value!r}")
    return value


def _valid_date(value: str) -> bool:
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _publication_url_entries(urls: object, username: str, label: str, notes: list[str]) -> list[tuple[str, str, bool]]:
    """``(key, code, is_reel_link)`` of every valid post/reel URL; URLs of another user or not a post are dropped."""

    if urls is None:
        return []
    if not isinstance(urls, list):
        raise NewScanResultError(f"{username}.{label} debe ser una lista")
    entries: list[tuple[str, str, bool]] = []
    foreign = invalid = 0
    for url in urls:
        parts = [p for p in urlparse(str(url).strip()).path.split("/") if p]
        index = next((i for i, p in enumerate(parts[:-1]) if p.lower() in _KIND_SEGMENTS), None)
        if index is None or publication_key(str(url)) is None:
            invalid += 1
            continue
        if index == 1 and parts[0].casefold() != username.casefold():
            foreign += 1  # /<otro>/p/CODE/: the grid of another profile
            continue
        if index > 1:
            invalid += 1
            continue
        code = parts[index + 1]
        entries.append((code[:11], code, parts[index].lower() in {"reel", "reels"}))
    if foreign:
        notes.append(f"{foreign} URL(s) de otro usuario descartada(s) en {label}")
    if invalid:
        notes.append(f"{invalid} URL(s) no válida(s) descartada(s) en {label}")
    return entries


def _typed_urls(posts: object, reels: object, username: str, notes: list[str]) -> tuple[list[str], list[str]]:
    """Posts and reels without duplicates: the key is the media code; **the reel wins** (tab Reels or /reel/ link)."""

    first: dict[str, str] = {}  # key -> longest code
    reel_keys: set[str] = set()
    order: list[str] = []
    for source, entries in (
        ("posts", _publication_url_entries(posts, username, "posts", notes)),
        ("reels", _publication_url_entries(reels, username, "reels", notes)),
    ):
        for key, code, is_reel in entries:
            if key not in first:
                order.append(key)
                first[key] = code
            elif len(code) > len(first[key]):
                first[key] = code
            if is_reel or source == "reels":
                reel_keys.add(key)
    post_urls = [f"https://www.instagram.com/p/{first[k]}/" for k in order if k not in reel_keys]
    reel_urls = [f"https://www.instagram.com/reel/{first[k]}/" for k in order if k in reel_keys]
    return post_urls, reel_urls


def _highlight_urls(values: object, username: str, notes: list[str]) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise NewScanResultError(f"{username}.highlights debe ser una lista")
    seen: set[str] = set()
    urls: list[str] = []
    dropped = 0
    for value in values:
        match = _HIGHLIGHT.search(str(value))
        if match is None:
            dropped += 1
        elif match.group(1) not in seen:
            seen.add(match.group(1))
            urls.append(f"https://www.instagram.com/stories/highlights/{match.group(1)}/")
    if dropped:
        notes.append(f"{dropped} URL(s) de highlight no válida(s) descartada(s)")
    return urls


def parse_newscan_account(raw: object, *, expected: set[str] | None = None) -> NewScanAccountResult:
    """One ``accounts[]`` entry (also the ``account`` of a ``/progress``): validated, typed and normalised."""

    if not isinstance(raw, dict) or not isinstance(raw.get("username"), str) or not raw["username"].strip():
        raise NewScanResultError("Cuenta sin username")
    username = raw["username"].strip()
    if expected is not None and username.casefold() not in expected:
        raise NewScanResultError(f"{username}: no estaba en el job")
    status = str(raw.get("status") or "ERROR")
    if status not in NEWSCAN_STATUSES:
        raise NewScanResultError(f"{username}: status desconocido {status!r}")
    notes = [str(n) for n in (raw.get("notes") or [])]
    posts, reels = _typed_urls(raw.get("posts"), raw.get("reels"), username, notes)
    date = str(raw.get("first_post_date") or "")
    if date and not _valid_date(date):
        raise NewScanResultError(f"{username}.first_post_date no es AAAA-MM-DD: {date!r}")
    return NewScanAccountResult(
        username=username,
        status=status,
        owner_id=_id_string(raw.get("owner_id"), f"{username}.owner_id"),
        current_username=str(raw.get("current_username") or ""),
        first_post_date=date,
        first_post_media_id=_id_string(raw.get("first_post_media_id"), f"{username}.first_post_media_id"),
        path=str(raw.get("path") or ""),
        posts=posts,
        reels=reels,
        highlights=_highlight_urls(raw.get("highlights"), username, notes),
        private=bool(raw.get("private")),
        pages_scanned=int(raw.get("pages_scanned") or 0),
        notes=notes,
    )


def parse_newscan_result(text: str, *, jobs_directory: Path | None = None) -> NewScanResult:
    """Parse and validate. With *jobs_directory* the ``job_id`` must be a known job file there, and every
    account must belong to that job."""

    try:
        data = json.loads(text)
    except (ValueError, TypeError) as exc:
        raise NewScanResultError(f"JSON inválido: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != NEWSCAN_RESULT_SCHEMA:
        raise NewScanResultError(f"Esquema desconocido (se esperaba {NEWSCAN_RESULT_SCHEMA})")
    job_id = data.get("job_id")
    if not isinstance(job_id, str) or not job_id or re.search(r"[\\/]|\.\.", job_id):
        raise NewScanResultError("job_id ausente o inválido")
    expected: set[str] | None = None
    if jobs_directory is not None:
        job_file = jobs_directory / f"{job_id}.json"
        if not job_file.is_file():
            raise NewScanResultError(f"job_id desconocido: no hay {job_id}.json en data/chrome_jobs")
        try:
            job = json.loads(job_file.read_text(encoding="utf-8"))
            expected = {str(a["username"]).casefold() for a in job["accounts"]}
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise NewScanResultError(f"El fichero del job {job_id} no es legible: {exc}") from exc
    raw_accounts = data.get("accounts")
    if not isinstance(raw_accounts, list):
        raise NewScanResultError("accounts debe ser una lista")
    accounts = [parse_newscan_account(raw, expected=expected) for raw in raw_accounts]
    aborted = data.get("aborted")
    return NewScanResult(
        job_id=job_id,
        aborted=str(aborted) if aborted else None,
        started_at=str(data.get("started_at") or ""),
        finished_at=str(data.get("finished_at") or ""),
        accounts=accounts,
    )


# ------------------------------------------------------------------------------ verification

PROBLEM_STATUS = "status"  # the scan did not finish OK (``status:<STATUS>``)
PROBLEM_OWNER_ID = "owner_id"  # missing, or ``owner_id:<message>`` when it is not valid
PROBLEM_DATE = "first_post_date"
PROBLEM_PATH = "path"
PROBLEM_NO_URLS = "no_urls"
PROBLEM_PRIVATE = "private"  # long codes: the bot never gets them (feat-gui-51 rules)


def verify_account(account: NewScanAccountResult) -> list[str]:
    """What is missing for the account to enter a batch (empty = complete). Stable codes; the window words them."""

    problems: list[str] = []
    if account.status != STATUS_OK:
        problems.append(f"{PROBLEM_STATUS}:{account.status}")
    from ig_orchestrator.renaming.owner_id import owner_id_problem  # lazy: keeps this module light

    if not account.owner_id.strip():
        problems.append(PROBLEM_OWNER_ID)
    else:
        message = owner_id_problem(account.owner_id)
        if message:
            problems.append(f"{PROBLEM_OWNER_ID}:{message}")
    if not account.first_post_date or not _valid_date(account.first_post_date):
        problems.append(PROBLEM_DATE)
    if not account.path.strip():
        problems.append(PROBLEM_PATH)
    if account.url_count == 0:
        problems.append(PROBLEM_NO_URLS)
    if account.private:
        problems.append(PROBLEM_PRIVATE)
    return problems


# ------------------------------------------------------------------------------ store (SQLite)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def create_newscan_run(connection: Connection, plan: NewScanPlan) -> None:
    """Register the run of a plan (idempotent: an existing job keeps its accounts)."""

    connection.execute(
        "INSERT INTO chrome_newscan_runs (job_id, created_at, accounts_planned, plan_json) VALUES (?, ?, ?, ?)"
        " ON CONFLICT(job_id) DO NOTHING",
        (plan.job_id, plan.created_at or _now(), len(plan.accounts), json.dumps(plan.to_dict(), ensure_ascii=False)),
    )
    connection.commit()


def record_newscan_account(connection: Connection, job_id: str, account: NewScanAccountResult) -> None:
    """Save one account as it arrives by ``/progress`` (re-scans replace the previous row)."""

    connection.execute(
        "INSERT INTO chrome_newscan_runs (job_id, created_at) VALUES (?, ?) ON CONFLICT(job_id) DO NOTHING",
        (job_id, _now()),
    )
    connection.execute(
        """
        INSERT INTO chrome_newscan_accounts
            (job_id, username, status, owner_id, first_post_date, path, posts, reels, highlights, notes,
             account_json, scanned_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(job_id, username) DO UPDATE SET
            status = excluded.status, owner_id = excluded.owner_id, first_post_date = excluded.first_post_date,
            path = excluded.path, posts = excluded.posts, reels = excluded.reels,
            highlights = excluded.highlights, notes = excluded.notes, account_json = excluded.account_json,
            scanned_at = excluded.scanned_at
        """,
        (
            job_id, account.username, account.status, account.owner_id, account.first_post_date, account.path,
            len(account.posts), len(account.reels), len(account.highlights), " | ".join(account.notes),
            json.dumps(account.to_dict(), ensure_ascii=False), _now(),
        ),
    )
    connection.commit()


def record_newscan_result(connection: Connection, result: NewScanResult) -> None:
    """Save the final (or partial) result: every account and the run's end."""

    for account in result.accounts:
        record_newscan_account(connection, result.job_id, account)
    connection.execute(
        "UPDATE chrome_newscan_runs SET started_at = ?, finished_at = ?, aborted = ? WHERE job_id = ?",
        (result.started_at, result.finished_at, result.aborted, result.job_id),
    )
    connection.commit()


def load_newscan_accounts(connection: Connection, job_id: str) -> list[NewScanAccountResult]:
    """Accounts saved for a job, in the order they were scanned."""

    rows = connection.execute(
        "SELECT account_json FROM chrome_newscan_accounts WHERE job_id = ? ORDER BY id", (job_id,)
    ).fetchall()
    return [parse_newscan_account(json.loads(str(r[0]))) for r in rows]


# ------------------------------------------------------------------------------ rows of the verification window (feat-gui-68)

PROBLEM_PENDING = "pending"  # not scanned yet
_INTERRUPTED_NOTES = ("Job detenido", "Job abortado")  # notes of the account that was running when the job stopped


def is_interrupted(account: NewScanAccountResult) -> bool:
    """The account that was in progress when the script stopped/aborted: it counts as pending, not as an error."""

    return account.status == "ERROR" and any(n.startswith(_INTERRUPTED_NOTES) for n in account.notes)


@dataclass(slots=True)
class ScanRow:
    """One account of the verification table: what was planned (``path``) and what the script read (``result``)."""

    username: str
    path: str
    result: NewScanAccountResult | None = None
    batch_name: str = ""  # set once the account went into a batch (feat-gui-69): it cannot be ticked again

    def account(self) -> NewScanAccountResult | None:
        """The result with the row's (editable) path applied; ``None`` while not scanned."""

        if self.result is None:
            return None
        self.result.path = self.path
        return self.result

    @property
    def problems(self) -> list[str]:
        account = self.account()
        return [PROBLEM_PENDING] if account is None else verify_account(account)

    @property
    def complete(self) -> bool:
        return self.result is not None and not self.problems

    @property
    def selectable(self) -> bool:
        """Complete and not in a batch yet: it can be ticked for the batch."""

        return self.complete and not self.batch_name


def rows_from_plan(plan: NewScanPlan) -> list[ScanRow]:
    return [ScanRow(a.username, a.path or plan.default_path) for a in plan.accounts]


def apply_account(rows: list[ScanRow], account: NewScanAccountResult) -> ScanRow | None:
    """Attach a scanned account to its row (case-insensitive). An interrupted one leaves the row pending."""

    for row in rows:
        if row.username.casefold() == account.username.casefold():
            row.result = None if is_interrupted(account) else account
            return row
    return None


def pending_usernames(rows: list[ScanRow]) -> list[str]:
    return [r.username for r in rows if r.result is None]


def summary_counts(rows: list[ScanRow]) -> tuple[int, int, int]:
    """``(complete, with problems, pending)``."""

    complete = sum(1 for r in rows if r.complete)
    pending = sum(1 for r in rows if r.result is None)
    return complete, len(rows) - complete - pending, pending


def plan_for_rows(
    rows: list[ScanRow],
    usernames: list[str],
    *,
    default_path: str,
    options: NewScanOptions,
    now: datetime | None = None,
) -> NewScanPlan:
    """Plan (a new job) for some rows of the table: the first scan, the remaining ones or a re-scan."""

    wanted = {u.casefold() for u in usernames}
    accounts = [NewScanAccount(r.username, r.path or default_path) for r in rows if r.username.casefold() in wanted]
    stamp = _stamp(now or datetime.now(timezone.utc), "newscan")
    plan = NewScanPlan(accounts, default_path.strip() or DEFAULT_PATH, options.clamped(), **stamp)
    plan.validate()
    return plan


def edit_owner_id(row: ScanRow, text: str) -> None:
    """Hand-typed owner id of a scanned row (digits only)."""

    from ig_orchestrator.renaming.owner_id import owner_id_problem

    if row.result is None:
        raise NewScanError("La cuenta aún no se ha escaneado.")
    value = text.strip()
    message = owner_id_problem(value)
    if message:
        raise NewScanError(message)
    row.result.owner_id = value


def edit_first_post_date(row: ScanRow, text: str) -> None:
    """Hand-typed first post date of a scanned row (YYYY-MM-DD)."""

    if row.result is None:
        raise NewScanError("La cuenta aún no se ha escaneado.")
    value = text.strip()
    if not _valid_date(value):
        raise NewScanError("La fecha debe ser AAAA-MM-DD.")
    row.result.first_post_date = value


def edit_path(row: ScanRow, text: str, default_path: str) -> None:
    row.path = text.strip() or default_path


# ------------------------------------------------------------------------------ batch (feat-gui-69)

NEWS_BATCH_FOLDER = "NEWS"


def suggest_newscan_batch_name(connection: Connection, *, now: datetime | None = None) -> str:
    """``Chrome_<date>_NEWS`` (a ``_2``, ``_3``… suffix when a batch has that name)."""

    from ig_orchestrator.chrome_scan.result import suggest_batch_name

    today = (now or datetime.now()).strftime("%Y-%m-%d")
    try:
        existing = {str(r[0]) for r in connection.execute("SELECT name FROM batches")}
    except Exception:  # v1 database: no ``batches`` table
        existing = set()
    return suggest_batch_name({"created_at": today, "source": {"path": NEWS_BATCH_FOLDER}}, today, existing)


def batch_urls(connection: Connection, account: NewScanAccountResult) -> list[str]:
    """URLs of one account for the batch: posts and reels newest first, then the highlights.

    Publications already COMPLETED in any batch for that account are left out (the account may have gone
    through a batch before); highlights have no media code and always go in.
    """

    from ig_orchestrator.chrome_scan.discards import discarded_for
    from ig_orchestrator.chrome_scan.result import _completed_media_ids

    done = _completed_media_ids(connection, account.username) | discarded_for(connection, account.username).ids
    keyed = [(key[0], url) for url in [*account.posts, *account.reels] if (key := publication_key(url)) is not None]
    keyed = [(media_id, url) for media_id, url in keyed if media_id not in done]
    keyed.sort(key=lambda item: -item[0])
    return [url for _id, url in keyed] + list(account.highlights)


def build_newscan_draft(connection: Connection, rows: list[ScanRow], batch_name: str, start_date: str):
    """``BatchDraft`` with one **new account** per complete row: owner id, first post date (= ``start_init_date``),
    ``destination_path`` (the container folder of the row) and its URLs; stories off (they are not asked for).

    ``save_batch_draft`` registers each new account in the catalog (``account_history``) when the batch is saved.
    A row that is not complete is an error; an account left without URLs after the filter is left out.
    """

    from ig_orchestrator.gui.draft.models import AccountDraft, BatchDraft  # lazy: ``gui`` loads the shell

    draft = BatchDraft(batch_name=batch_name.strip(), default_start_now_date=start_date)
    for row in rows:
        account = row.account()
        if account is None or verify_account(account):
            raise NewScanError(f"{row.username}: la cuenta no está completa.")
        urls = batch_urls(connection, account)
        if not urls:
            continue
        draft.accounts.append(
            AccountDraft(
                username=account.username,
                download_stories=False,
                urls=urls,
                is_new_account=True,
                owner_id=account.owner_id.strip(),
                start_init_date=account.first_post_date,
                destination_path=row.path.strip(),
            )
        )
    return draft
