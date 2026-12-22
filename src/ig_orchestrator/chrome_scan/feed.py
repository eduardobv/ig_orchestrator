"""Scan of the Instagram «Para ti» feed (feat-gui-59, phase 1 of ``tasks/spikes/spike_foryou_scan.md``).

Pure logic, no Tk and no network: the ``ig-feed-job/1`` the userscript will read, the
``ig-feed-result/1`` it will return, the live post check the bridge will serve (``POST /check``, phase 2),
the table of candidate accounts and the conversion of a feed result to an ``ig-scan-result/1`` (so the
existing ``plan_import`` / ``build_draft`` / scan modal can be reused).

Every media id travels as a **string** (ids exceed 2**53).
"""

from __future__ import annotations

import difflib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from sqlite3 import Connection

from ig_orchestrator.chrome_scan.job import (
    FEED_KIND,
    Candidate,
    JobOptions,
    JobPlan,
    _is_excluded_folder,
    _library_root,
    _relative,
    _stamp,
    plan_job,
)
from ig_orchestrator.chrome_scan.result import (
    RESULT_SCHEMA,
    _completed_media_ids,
    _present_ids,
    on_disk,
    shortcode_to_media_id,
)

FEED_JOB_SCHEMA = "ig-feed-job/1"
FEED_RESULT_SCHEMA = "ig-feed-result/1"
MAX_LIMIT = 500
DEFAULT_NO_NEWS_PRESSES = 5  # K: consecutive PageDown presses without new posts = end of feed
DEFAULT_MAX_STEPS = 200  # hard cap of PageDown presses
DEFAULT_WAIT_NEW_S = 4  # T: seconds to wait for new articles after one press
NORMAL_ENDS = ("limits", "FIN_DEL_FEED", "MAX_STEPS")  # any other ``stopped_by`` is an abort reason

# States of ``check_posts`` (the bridge answers one per post).
STATE_DOWNLOADED = "downloaded"
STATE_PENDING = "pending"
STATE_UNKNOWN = "unknown_account"  # username not in the catalog: only the account is saved (P3)
STATE_UNCONTROLLED = "uncontrolled"  # in the catalog but not ENABLED / in an excluded folder: ignored
STATE_INVALID = "invalid"

CANDIDATE_NEW, CANDIDATE_APPROVED, CANDIDATE_DISMISSED = "NEW", "APPROVED", "DISMISSED"
CANDIDATE_RENAMED = "RENAMED"  # not new: the account changed its username (feat-gui-65)
CANDIDATE_STATUSES = (CANDIDATE_NEW, CANDIDATE_APPROVED, CANDIDATE_DISMISSED, CANDIDATE_RENAMED)
# Where a candidate came from: never in the catalog, or in the catalog but not controlled (deleted, inactive,
# quarantine…: it may be active again, feat-gui-65).
ORIGIN_UNKNOWN, ORIGIN_CATALOG = "UNKNOWN", "CATALOG"

_USERNAME = re.compile(r"^[A-Za-z0-9._]{1,30}$")
_SHORTCODE = re.compile(r"^[A-Za-z0-9_-]{11,64}$")
_DIGITS = re.compile(r"^\d+$")


class FeedError(ValueError):
    """The text is not a valid ``ig-feed-result/1``."""


def _clamp(value: object, default: int, low: int, high: int) -> int:
    try:
        number = int(value)  # type: ignore[call-overload]
    except (TypeError, ValueError):
        number = default
    return max(low, min(high, number))


@dataclass(frozen=True, slots=True)
class FeedLimits:
    """Independent counters of the scan (a limit of 0 switches that part off)."""

    stories: int = 10  # accounts with stories really downloaded
    posts: int = 20  # not-downloaded posts/reels of controlled accounts
    new_accounts: int = 10  # accounts never seen (not in the app, not saved as candidates)
    skip_seen_stories: bool = True  # P7: skip accounts whose tray button says the story was seen
    no_news_presses: int = DEFAULT_NO_NEWS_PRESSES
    max_steps: int = DEFAULT_MAX_STEPS
    wait_new_s: int = DEFAULT_WAIT_NEW_S

    def clamped(self) -> "FeedLimits":
        return FeedLimits(
            stories=_clamp(self.stories, 10, 0, MAX_LIMIT),
            posts=_clamp(self.posts, 20, 0, MAX_LIMIT),
            new_accounts=_clamp(self.new_accounts, 10, 0, MAX_LIMIT),
            skip_seen_stories=bool(self.skip_seen_stories),
            no_news_presses=_clamp(self.no_news_presses, DEFAULT_NO_NEWS_PRESSES, 1, 50),
            max_steps=_clamp(self.max_steps, DEFAULT_MAX_STEPS, 1, 2000),
            wait_new_s=_clamp(self.wait_new_s, DEFAULT_WAIT_NEW_S, 1, 30),
        )


@dataclass(slots=True)
class FeedJobPlan:
    limits: FeedLimits
    options: JobOptions = field(default_factory=JobOptions)  # only the speed fields are used
    known_accounts: list[str] = field(default_factory=list)  # controlled usernames
    job_id: str = ""
    created_at: str = ""

    def to_dict(self) -> dict:
        limits, options = self.limits, self.options
        return {
            "schema": FEED_JOB_SCHEMA,
            "job_id": self.job_id,
            "created_at": self.created_at,
            "limits": {"stories": limits.stories, "posts": limits.posts, "new_accounts": limits.new_accounts},
            "options": {
                "skip_seen_stories": limits.skip_seen_stories,
                "no_news_presses": limits.no_news_presses,
                "max_steps": limits.max_steps,
                "wait_new_s": limits.wait_new_s,
                "delay_between_accounts_s": list(options.delay_between_accounts_s),
                "delay_between_steps_ms": list(options.delay_between_steps_ms),
                "speed_mode": options.speed_mode,
            },
            "known_accounts": list(self.known_accounts),
        }


def controlled_usernames(connection: Connection) -> list[str]:
    """Accounts the app controls: ENABLED and outside ``07.QUARANTINE`` / ``-Deleted`` / ``-Inactive``.

    Same status and folder rules as ``plan_job``. Unlike it, files on disk are not required: the feed needs
    no cutoff, a post is judged against ``media_index`` and the batch history.
    """

    rows = connection.execute(
        """
        SELECT a.username, COALESCE(f.full_path, '')
        FROM catalog_accounts a
        JOIN catalog_account_statuses s ON s.id = a.status_id
        LEFT JOIN catalog_folders f ON f.id = a.folder_id
        WHERE s.code = 'ENABLED'
        """
    ).fetchall()
    names = {str(r[0]) for r in rows if not _is_excluded_folder(str(r[1]))}
    return sorted(names, key=str.casefold)


def plan_feed_job(
    connection: Connection,
    limits: FeedLimits | None = None,
    options: JobOptions | None = None,
    *,
    now: datetime | None = None,
) -> FeedJobPlan:
    now = now or datetime.now(timezone.utc)
    return FeedJobPlan(
        limits=(limits or FeedLimits()).clamped(),
        options=replace(options or JobOptions()),
        known_accounts=controlled_usernames(connection),
        **_stamp(now, "feed"),
    )


def save_feed_job_file(plan: FeedJobPlan, directory: Path) -> tuple[Path, str]:
    """Write ``<job_id>.json`` in ``data/chrome_jobs`` and return it with the JSON text."""

    text = json.dumps(plan.to_dict(), ensure_ascii=False, indent=2)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{plan.job_id}.json"
    path.write_text(text, encoding="utf-8")
    return path, text


# --------------------------------------------------------------------------- live post check (§6-B)


def check_posts(
    connection: Connection,
    posts: list[dict],
    *,
    controlled: set[str] | None = None,
) -> list[dict]:
    """State of each ``{shortcode, username}`` with the same rules as ``plan_import``.

    ``downloaded``: the post is COMPLETED in a batch of the account, or its id (or a carousel's slides, 180 s
    window) is in ``media_index``. ``pending``: controlled account, not downloaded. ``unknown_account``:
    the username is not in the catalog (its answer also carries ``candidate_known``: already saved as a
    candidate, so it must not count again, P2). ``uncontrolled``: in the catalog but not controlled.
    """

    names = {n.casefold() for n in (controlled if controlled is not None else controlled_usernames(connection))}
    candidates = candidate_usernames(connection)
    cache: dict[str, tuple[set[int], list[int], set[int]]] = {}
    answers: list[dict] = []
    for post in posts:
        shortcode = str(post.get("shortcode") or "")
        username = str(post.get("username") or "")
        answer: dict = {"shortcode": shortcode, "state": STATE_INVALID}
        if not _SHORTCODE.match(shortcode) or not _USERNAME.match(username):
            answers.append(answer)
            continue
        try:
            media_id = shortcode_to_media_id(shortcode[:11])  # long (private) codes: id in the first 11
        except ValueError:
            answers.append(answer)
            continue
        key = username.casefold()
        if key in names:
            if key not in cache:
                ids, _owner, publications = _present_ids(connection, username)
                cache[key] = (ids, publications, _completed_media_ids(connection, username))
            ids, publications, completed = cache[key]
            done = media_id in completed or on_disk(media_id, ids, publications)
            answer["state"] = STATE_DOWNLOADED if done else STATE_PENDING
        elif connection.execute(
            "SELECT 1 FROM catalog_accounts WHERE username = ? COLLATE NOCASE", (username,)
        ).fetchone():
            answer["state"] = STATE_UNCONTROLLED
        else:
            answer["state"] = STATE_UNKNOWN
            answer["candidate_known"] = key in candidates
        answers.append(answer)
    return answers


def database_checker(database_path: str | Path) -> Callable[[list[dict]], list[dict]]:
    """``POST /check`` handler for the bridge: each call opens its own connection (the server runs on
    other threads than the GUI's, and a SQLite connection must not cross threads)."""

    from ig_orchestrator.db import connect  # lazy: keeps this module importable without the db package

    def checker(posts: list[dict]) -> list[dict]:
        connection = connect(database_path)
        try:
            return check_posts(connection, posts)
        finally:
            connection.close()

    return checker


# --------------------------------------------------------------------------- result


@dataclass(slots=True)
class FeedStory:
    username: str
    downloaded: int = 0
    skipped: int = 0
    dir: str = ""


@dataclass(slots=True)
class FeedPost:
    shortcode: str
    media_id: str
    username: str


@dataclass(slots=True)
class FeedNewAccount:
    username: str
    example_shortcode: str = ""
    follow: bool = False  # the feed showed a «Seguir» button (extra data only, P1)
    posts_seen: int = 1
    origin: str = ORIGIN_UNKNOWN


@dataclass(frozen=True, slots=True)
class FeedSeen:
    """One thing the script saw in the feed (feat-gui-64): a tray story or a post, with its verdict."""

    kind: str  # "story" | "post"
    username: str
    verdict: str  # ``story_*`` / ``post_*`` (see ``feed_report``)
    shortcode: str = ""
    count: int = 0  # stories downloaded


@dataclass(slots=True)
class FeedResult:
    job_id: str
    aborted: str | None
    stopped_by: str
    started_at: str
    finished_at: str
    stories: list[FeedStory] = field(default_factory=list)
    posts: list[FeedPost] = field(default_factory=list)  # pending posts of controlled accounts
    new_accounts: list[FeedNewAccount] = field(default_factory=list)  # every unknown account seen
    already: list[FeedPost] = field(default_factory=list)  # posts of controlled accounts already downloaded (not imported)
    seen: list[FeedSeen] = field(default_factory=list)  # everything seen up to the cut, in feed order (feat-gui-64)
    steps: int = 0


def parse_feed_result(text: str) -> FeedResult:
    try:
        data = json.loads(text)
    except (ValueError, TypeError) as exc:
        raise FeedError(f"JSON inválido: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != FEED_RESULT_SCHEMA:
        raise FeedError(f"Esquema desconocido (se esperaba {FEED_RESULT_SCHEMA})")
    job_id = data.get("job_id")
    if not isinstance(job_id, str) or not job_id or re.search(r"[\\/]|\.\.", job_id):
        raise FeedError("job_id ausente o inválido")
    for key in ("stories", "posts", "new_accounts", "already_downloaded", "seen"):
        if not isinstance(data.get(key, []), list):
            raise FeedError(f"{key} debe ser una lista")
    aborted = data.get("aborted")
    result = FeedResult(
        job_id=job_id,
        aborted=str(aborted) if aborted else None,
        stopped_by=str(data.get("stopped_by") or (aborted or "")),
        started_at=str(data.get("started_at") or ""),
        finished_at=str(data.get("finished_at") or ""),
        steps=_clamp(data.get("steps"), 0, 0, 10_000_000),
    )
    for raw in data.get("stories") or []:
        username = _username(raw, "stories")
        result.stories.append(
            FeedStory(
                username=username,
                downloaded=_clamp(raw.get("downloaded"), 0, 0, 100_000),
                skipped=_clamp(raw.get("skipped"), 0, 0, 100_000),
                dir=str(raw.get("dir") or ""),
            )
        )
    seen: set[str] = set()
    for raw in data.get("posts") or []:
        username = _username(raw, "posts")
        shortcode = str(raw.get("shortcode") or "")
        media_id = raw.get("media_id")
        if not _SHORTCODE.match(shortcode):
            raise FeedError(f"posts: shortcode inválido: {shortcode!r}")
        if isinstance(media_id, bool) or not isinstance(media_id, str) or not _DIGITS.match(media_id):
            raise FeedError(f"posts.{shortcode}.media_id debe ser string numérico (los ids superan 2^53)")
        if shortcode in seen:
            continue
        seen.add(shortcode)
        result.posts.append(FeedPost(shortcode=shortcode, media_id=media_id, username=username))
    seen_existing: set[str] = set()
    for raw in data.get("already_downloaded") or []:
        username = _username(raw, "already_downloaded")
        shortcode = str(raw.get("shortcode") or "")
        if not _SHORTCODE.match(shortcode) or shortcode in seen_existing:
            continue
        seen_existing.add(shortcode)
        result.already.append(FeedPost(shortcode=shortcode, media_id="", username=username))
    for raw in data.get("seen") or []:
        kind = raw.get("kind") if isinstance(raw, dict) else None
        verdict = raw.get("verdict") if isinstance(raw, dict) else None
        if kind not in ("story", "post") or not isinstance(verdict, str) or not verdict:
            raise FeedError("seen: entrada sin kind/verdict válidos")
        shortcode = raw.get("shortcode")
        result.seen.append(
            FeedSeen(
                kind=kind,
                username=_username(raw, "seen"),
                verdict=verdict[:40],
                shortcode=shortcode if isinstance(shortcode, str) and _SHORTCODE.match(shortcode) else "",
                count=_clamp(raw.get("count"), 0, 0, 100_000),
            )
        )
    names: set[str] = set()
    for raw in data.get("new_accounts") or []:
        username = _username(raw, "new_accounts")
        if username.casefold() in names:
            continue
        names.add(username.casefold())
        result.new_accounts.append(
            FeedNewAccount(
                username=username,
                example_shortcode=_optional_shortcode(raw.get("example_shortcode")),
                follow=bool(raw.get("follow")),
                posts_seen=_clamp(raw.get("posts_seen"), 1, 1, 100_000),
            )
        )
    return result


def _username(raw: object, where: str) -> str:
    if not isinstance(raw, dict) or not isinstance(raw.get("username"), str):
        raise FeedError(f"{where}: entrada sin username")
    username = raw["username"].strip()
    if not _USERNAME.match(username):
        raise FeedError(f"{where}: username inválido: {username!r}")
    return username


def _optional_shortcode(value: object) -> str:
    return value if isinstance(value, str) and _SHORTCODE.match(value) else ""


def to_scan_result(feed: FeedResult) -> dict:
    """``ig-scan-result/1`` (as a dict) of the controlled accounts of a feed result.

    Stories first, then posts, each account once; posts only of controlled accounts (the script already left
    the rest out). Reuse it with ``result.parse_result(json.dumps(...))`` → ``plan_import`` → ``build_draft``.
    """

    entries: dict[str, dict] = {}

    def entry(username: str) -> dict:
        key = username.casefold()
        if key not in entries:
            entries[key] = {
                "username": username,
                "status": "OK",
                "owner_id_seen": "",
                "current_username": None,
                "urls": [],
                "newest_media_id": None,
                "pages_scanned": 0,
                "stories": {"downloaded": 0, "skipped": 0, "dir": None},
                "liked": False,
                "gaps": [],
                "notes": ["Feed «Para ti»"],
                "private_downloads": {"downloaded": [], "failed": []},
            }
        return entries[key]

    for story in feed.stories:
        item = entry(story.username)
        item["stories"] = {
            "downloaded": item["stories"]["downloaded"] + story.downloaded,
            "skipped": item["stories"]["skipped"] + story.skipped,
            "dir": story.dir or item["stories"]["dir"],
        }
    for post in feed.posts:
        item = entry(post.username)
        item["urls"].append(f"https://www.instagram.com/p/{post.shortcode}/")  # reels also come as /p/ (P5)
        if item["newest_media_id"] is None or int(post.media_id) > int(item["newest_media_id"]):
            item["newest_media_id"] = post.media_id
    existing = already_by_account(feed)
    for item in entries.values():
        count = existing.get(item["username"].casefold(), ("", 0))[1]
        if count:
            item["notes"].append(f"{count} post(s) del feed ya descargado(s)")
    return {
        "schema": RESULT_SCHEMA,
        "job_id": feed.job_id,
        "aborted": feed.aborted,
        "started_at": feed.started_at,
        "finished_at": feed.finished_at,
        "accounts": list(entries.values()),
    }


def already_by_account(feed: FeedResult) -> dict[str, tuple[str, int]]:
    """``casefolded username -> (username, posts)`` of the feed posts that were already downloaded."""

    counts: dict[str, tuple[str, int]] = {}
    for post in feed.already:
        key = post.username.casefold()
        name, number = counts.get(key, (post.username, 0))
        counts[key] = (name, number + 1)
    return counts


# --------------------------------------------------------------------------- candidate accounts


def candidate_usernames(connection: Connection) -> set[str]:
    """Casefolded usernames already saved as candidates, in any state (P2: they do not count again)."""

    return {str(r[0]).casefold() for r in connection.execute("SELECT username FROM feed_candidate_accounts")}


def save_candidates(connection: Connection, feed: FeedResult, *, now: datetime | None = None) -> list[str]:
    """Store the unknown accounts of a result; returns the usernames saved for the first time.

    A known candidate (any state) only gets ``times_seen`` / ``last_seen_at`` updated; its state is never
    changed here, so a dismissed account does not come back.
    """

    stamp = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M:%S")
    created: list[str] = []
    for account in feed.new_accounts:
        row = connection.execute(
            "SELECT id FROM feed_candidate_accounts WHERE username = ? COLLATE NOCASE", (account.username,)
        ).fetchone()
        if row is None:
            example = account.example_shortcode
            connection.execute(
                """
                INSERT INTO feed_candidate_accounts
                    (username, status, times_seen, example_shortcode, example_url, follow_seen,
                     first_seen_at, last_seen_at, first_run_job_id, last_run_job_id, origin)
                VALUES (?, 'NEW', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    account.username,
                    account.posts_seen,
                    example,
                    f"https://www.instagram.com/p/{example}/" if example else "",
                    int(account.follow),
                    stamp,
                    stamp,
                    feed.job_id,
                    feed.job_id,
                    account.origin,
                ),
            )
            created.append(account.username)
        else:
            connection.execute(
                """
                UPDATE feed_candidate_accounts
                SET times_seen = times_seen + ?, last_seen_at = ?, last_run_job_id = ?,
                    follow_seen = MAX(follow_seen, ?),
                    example_shortcode = CASE WHEN example_shortcode = '' THEN ? ELSE example_shortcode END,
                    example_url = CASE WHEN example_url = '' AND ? <> ''
                                       THEN 'https://www.instagram.com/p/' || ? || '/' ELSE example_url END
                WHERE id = ?
                """,
                (
                    account.posts_seen,
                    stamp,
                    feed.job_id,
                    int(account.follow),
                    account.example_shortcode,
                    account.example_shortcode,
                    account.example_shortcode,
                    row[0],
                ),
            )
    connection.commit()
    return created


# --------------------------------------------------------------------------- settings (feat-gui-62)

_SETTING_KEYS = {
    "stories": "chrome.feed.stories",
    "posts": "chrome.feed.posts",
    "new_accounts": "chrome.feed.new_accounts",
    "skip_seen_stories": "chrome.feed.skip_seen_stories",
    "no_news_presses": "chrome.feed.no_news_presses",
    "max_steps": "chrome.feed.max_steps",
    "wait_new_s": "chrome.feed.wait_new_s",
}


def load_feed_settings(connection: Connection) -> FeedLimits:
    """Last used limits and the advanced values (K, MAX_STEPS, T); a missing/invalid one is the default."""

    from ig_orchestrator.chrome_scan.speed import _read  # same ``app_settings`` helper as the speed modes

    base = FeedLimits()
    values: dict[str, object] = {}
    for field_name, key in _SETTING_KEYS.items():
        raw = _read(connection, key)
        default = getattr(base, field_name)
        if raw is None:
            values[field_name] = default
        elif field_name == "skip_seen_stories":
            values[field_name] = raw.lower() in {"1", "true"}
        else:
            try:
                values[field_name] = int(raw)
            except ValueError:
                values[field_name] = default
    return FeedLimits(**values).clamped()  # type: ignore[arg-type]


def save_feed_settings(connection: Connection, limits: FeedLimits) -> None:
    from ig_orchestrator.chrome_scan.speed import _write

    clean = limits.clamped()
    for field_name, key in _SETTING_KEYS.items():
        value = getattr(clean, field_name)
        _write(connection, key, ("1" if value else "0") if isinstance(value, bool) else str(value))
    connection.commit()


# --------------------------------------------------------------------------- hand-over to the scan window


def feed_scan_plan(
    connection: Connection,
    feed: FeedResult,
    *,
    options: JobOptions | None = None,
    now: datetime | None = None,
) -> JobPlan:
    """``JobPlan`` of the controlled accounts of a feed result, to open the scan window with them.

    Built with ``plan_job`` (same rules and columns as any scan). Accounts without files on disk are not
    candidates there, but the feed can still bring their stories and posts: they are added with cutoff 0 so
    the window and ``plan_import`` treat them like the rest. Source kind ``feed`` has no 50-account cap.
    """

    usernames = {a["username"] for a in to_scan_result(feed)["accounts"]}
    ids: list[int] = []
    for name in sorted(usernames, key=str.casefold):
        row = connection.execute("SELECT id FROM catalog_accounts WHERE username = ? COLLATE NOCASE", (name,)).fetchone()
        if row is not None:
            ids.append(int(row[0]))
    if ids:
        plan = plan_job(connection, account_ids=ids, options=options, now=now)
    else:
        plan = JobPlan(FEED_KIND, "", options=(options or JobOptions()).clamped(), **_stamp(now or datetime.now(timezone.utc), "feed"))
    have = {c.account_id for c in plan.candidates}
    elsewhere = {n.casefold() for n in plan.not_in_main}
    missing = [i for i in ids if i not in have]
    if missing:
        from ig_orchestrator.library.account_card import list_private_usernames  # lazy: library pulls more

        private = list_private_usernames(connection)
        root = _library_root(connection)
        marks = ",".join("?" * len(missing))
        rows = connection.execute(
            f"""
            SELECT a.id, a.username, COALESCE(a.instagram_user_id, ''), COALESCE(f.full_path, '')
            FROM catalog_accounts a LEFT JOIN catalog_folders f ON f.id = a.folder_id
            WHERE a.id IN ({marks})
            """,
            missing,
        ).fetchall()
        for account_id, username, owner_id, folder in rows:
            if str(username).casefold() in elsewhere:
                continue
            relative = _relative(str(folder), root)
            plan.candidates.append(
                Candidate(
                    account_id=int(account_id),
                    username=str(username),
                    owner_id=str(owner_id),
                    folder_path=str(folder),
                    rel_path=f"{relative}\\{username}" if relative else str(username),
                    cutoff_media_id=0,
                    index_age_days=None,
                    indexed_at=None,
                    is_private=str(username).casefold() in private,
                )
            )
        plan.skipped_no_files = [n for n in plan.skipped_no_files if n.casefold() not in {r[1].casefold() for r in rows}]
    plan.source_kind, plan.source_path = FEED_KIND, ""
    plan.job_id = f"{feed.job_id}-scan"  # the feed job file keeps ``feed.job_id``; this is the scan's own
    plan.options = plan.options.clamped(plan.account_limit)
    return plan


# --------------------------------------------------------------------------- review of the candidates (feat-gui-63)


@dataclass(frozen=True, slots=True)
class CandidateAccount:
    username: str
    status: str
    times_seen: int
    follow_seen: bool
    example_url: str
    first_seen_at: str
    last_seen_at: str
    decided_at: str
    origin: str = ORIGIN_UNKNOWN
    example_shortcode: str = ""
    batch_id: int | None = None  # batch the account went into (new-accounts scan, feat-gui-69)
    batch_name: str = ""


def list_candidates(connection: Connection, status: str | None = None) -> list[CandidateAccount]:
    """Candidate accounts, newest sighting first (all, or only those in *status*)."""

    if status is not None and status not in CANDIDATE_STATUSES:
        raise ValueError(f"Unknown candidate status: {status!r}")
    rows = connection.execute(
        """
        SELECT username, status, times_seen, follow_seen, example_url, first_seen_at, last_seen_at,
               COALESCE(decided_at, ''), origin, example_shortcode, batch_id, COALESCE(batch_name, '')
        FROM feed_candidate_accounts
        WHERE (? IS NULL OR status = ?)
        ORDER BY last_seen_at DESC, username COLLATE NOCASE
        """,
        (status, status),
    ).fetchall()
    return [
        CandidateAccount(
            str(r[0]), str(r[1]), int(r[2]), bool(r[3]), str(r[4] or ""), str(r[5]), str(r[6]), str(r[7]),
            str(r[8]), str(r[9] or ""), None if r[10] is None else int(r[10]), str(r[11]),
        )
        for r in rows
    ]


def candidate_counts(connection: Connection) -> dict[str, int]:
    counts = {status: 0 for status in CANDIDATE_STATUSES}
    for status, number in connection.execute("SELECT status, COUNT(*) FROM feed_candidate_accounts GROUP BY status"):
        counts[str(status)] = int(number)
    return counts


def set_candidate_status(
    connection: Connection, usernames: list[str], status: str, *, now: datetime | None = None
) -> int:
    """Save (``APPROVED``), dismiss (``DISMISSED``), mark as renamed (``RENAMED``) or put back (``NEW``) the accounts;
    returns how many changed.

    ``APPROVED`` accounts are what the future «escáner de nuevas cuentas» will read; a ``DISMISSED`` one never
    comes back as new (``save_candidates`` keeps its state).
    """

    if status not in CANDIDATE_STATUSES:
        raise ValueError(f"Unknown candidate status: {status!r}")
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M:%S")
    changed = 0
    for username in usernames:
        cursor = connection.execute(
            "UPDATE feed_candidate_accounts SET status = ?, decided_at = ? WHERE username = ? COLLATE NOCASE"
            " AND status <> ?",
            (status, None if status == CANDIDATE_NEW else stamp, username, status),
        )
        changed += cursor.rowcount
    connection.commit()
    return changed


def mark_candidates_batched(
    connection: Connection, usernames: list[str], batch_id: int, batch_name: str, *, now: datetime | None = None
) -> int:
    """The accounts went into a batch: they are remembered (``batch_id``/``batch_name``) and a pending one becomes
    ``APPROVED``, so it does not come back as pending. Dismissed / renamed ones keep their state."""

    stamp = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M:%S")
    changed = 0
    for username in usernames:
        cursor = connection.execute(
            """
            UPDATE feed_candidate_accounts
            SET batch_id = ?, batch_name = ?,
                decided_at = CASE WHEN status = 'NEW' THEN ? ELSE decided_at END,
                status = CASE WHEN status = 'NEW' THEN 'APPROVED' ELSE status END
            WHERE username = ? COLLATE NOCASE
            """,
            (batch_id, batch_name, stamp, username),
        )
        changed += cursor.rowcount
    connection.commit()
    return changed


# --------------------------------------------------------------------------- hints (feat-gui-65)

HINT_REACTIVATED = "reactivated"  # in the catalog but not controlled (deleted / inactive / quarantine…): active again?
HINT_CONTROLLED = "controlled"  # in the catalog and controlled now (it was handled after the scan)
HINT_FORMER = "former_name"  # the username was a previous name of a catalog account (already recorded rename)
HINT_ON_DISK = "on_disk"  # the example post is already on disk under another account
HINT_SIMILAR = "similar"  # a catalog username that looks almost the same (probably a rename)
SIMILAR_CUTOFF = 0.88
SIMILAR_MIN_LENGTH = 5


@dataclass(frozen=True, slots=True)
class CandidateHint:
    kind: str
    account: str = ""  # the catalog account the hint points to
    detail: str = ""  # status code or folder name (``reactivated`` / ``controlled``)


def _catalog_names(connection: Connection) -> dict[str, str]:
    return {str(r[0]).casefold(): str(r[0]) for r in connection.execute("SELECT username FROM catalog_accounts")}


def candidate_hint(
    connection: Connection,
    username: str,
    example_shortcode: str = "",
    *,
    names: dict[str, str] | None = None,
) -> CandidateHint | None:
    """Why a candidate may not be a new account, from local data only (no Instagram request).

    Order: the username is in the catalog in **any** state (a deleted/inactive/quarantined account that is
    back in the feed); it was a former username of a catalog account; its example post is already on disk;
    a catalog username is almost identical (rename). The owner id is not in the feed page, so it cannot be
    compared without an Instagram request.
    """

    row = connection.execute(
        """
        SELECT a.username, s.code, COALESCE(f.full_path, '')
        FROM catalog_accounts a
        JOIN catalog_account_statuses s ON s.id = a.status_id
        LEFT JOIN catalog_folders f ON f.id = a.folder_id
        WHERE a.username = ? COLLATE NOCASE
        """,
        (username,),
    ).fetchone()
    if row is not None:
        code, folder = str(row[1]), str(row[2])
        if code != "ENABLED":
            return CandidateHint(HINT_REACTIVATED, str(row[0]), code)
        if _is_excluded_folder(folder):
            return CandidateHint(HINT_REACTIVATED, str(row[0]), folder.replace("/", "\\").rstrip("\\").split("\\")[-1])
        return CandidateHint(HINT_CONTROLLED, str(row[0]), code)
    former = connection.execute(
        """
        SELECT a.username FROM account_usernames u
        JOIN catalog_accounts a ON a.id = u.catalog_account_id
        WHERE u.username = ? COLLATE NOCASE AND a.username <> ? COLLATE NOCASE
        LIMIT 1
        """,
        (username, username),
    ).fetchone()
    if former is not None:
        return CandidateHint(HINT_FORMER, str(former[0]))
    if _SHORTCODE.match(example_shortcode):
        try:
            media_id = shortcode_to_media_id(example_shortcode[:11])
        except ValueError:
            media_id = 0
        owner = connection.execute(
            "SELECT a.username FROM media_index m JOIN catalog_accounts a ON a.id = m.account_id WHERE m.media_id = ? LIMIT 1",
            (media_id,),
        ).fetchone() if media_id else None
        if owner is not None:
            return CandidateHint(HINT_ON_DISK, str(owner[0]))
    key = username.casefold()
    if len(key) >= SIMILAR_MIN_LENGTH:
        catalog = names if names is not None else _catalog_names(connection)
        close = difflib.get_close_matches(key, [n for n in catalog if len(n) >= SIMILAR_MIN_LENGTH], n=1, cutoff=SIMILAR_CUTOFF)
        if close:
            return CandidateHint(HINT_SIMILAR, catalog[close[0]])
    return None


def candidate_hints(connection: Connection, accounts: list[CandidateAccount]) -> dict[str, CandidateHint]:
    """``casefolded username -> hint`` for the accounts that have one."""

    names = _catalog_names(connection)
    found: dict[str, CandidateHint] = {}
    for account in accounts:
        hint = candidate_hint(connection, account.username, account.example_shortcode, names=names)
        if hint is not None:
            found[account.username.casefold()] = hint
    return found
