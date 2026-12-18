"""Report of a «Para ti» feed scan (feat-gui-64): everything the script saw, what happened to it and why.

Pure logic, no Tk. The script sends ``seen[]`` (``FeedSeen``: tray stories and posts up to the cut, in feed
order, each with a verdict). Here the verdicts that depend on the database are resolved (an account outside the
tray's controlled list is either unknown or in the catalog but not controlled), the report is stored in SQLite
(``feed_reports`` / ``feed_report_rows``, with the raw result so «Preparar lote» can be repeated) and read back
with the live state of the candidate accounts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from sqlite3 import Connection

from ig_orchestrator.chrome_scan.feed import (
    CANDIDATE_NEW,
    ORIGIN_CATALOG,
    ORIGIN_UNKNOWN,
    FeedNewAccount,
    FeedResult,
    FeedSeen,
    candidate_usernames,
    parse_feed_result,
    save_candidates,
    set_candidate_status,
)

KIND_STORY, KIND_POST = "story", "post"

# Verdicts (the script emits all of them, except that ``story_uncontrolled`` is split here).
STORY_DOWNLOADED = "story_downloaded"  # downloaded >= 1 new story
STORY_NO_NEW = "story_no_new"  # controlled, nothing new to download
STORY_SEEN = "story_seen"  # controlled, the tray said «vista» and the option skips those
STORY_OVER_LIMIT = "story_over_limit"  # controlled, not reached: the stories limit was full
STORY_UNCONTROLLED = "story_uncontrolled"  # in the catalog but not controlled (status / quarantine / deleted)
STORY_UNKNOWN = "story_unknown"  # not in the catalog at all
POST_ADDED = "post_added"
POST_DOWNLOADED = "post_downloaded"  # already downloaded (batch history or media_index)
POST_OVER_LIMIT = "post_over_limit"  # pending, but the posts limit was full
POST_UNKNOWN_SAVED = "post_unknown_saved"  # unknown account, saved as a new candidate
POST_UNKNOWN_KNOWN = "post_unknown_known"  # unknown account already a candidate
POST_UNKNOWN_OVER_LIMIT = "post_unknown_over_limit"  # unknown account, the new-accounts limit was full (not saved)
POST_UNCONTROLLED = "post_uncontrolled"
POST_INVALID = "post_invalid"

UNKNOWN_VERDICTS = (STORY_UNKNOWN, POST_UNKNOWN_SAVED, POST_UNKNOWN_KNOWN, POST_UNKNOWN_OVER_LIMIT)
CATALOG_VERDICTS = (STORY_UNCONTROLLED, POST_UNCONTROLLED)  # in the catalog, not controlled (feat-gui-65)
OUTCOME_DONE, OUTCOME_ALREADY, OUTCOME_NOT = "done", "already", "not"
_DONE = (STORY_DOWNLOADED, POST_ADDED)
_ALREADY = (STORY_NO_NEW, STORY_SEEN, POST_DOWNLOADED)


def outcome_of(verdict: str) -> str:
    """``done`` (downloaded / added to the batch), ``already`` (nothing to do: already there) or ``not``."""

    if verdict in _DONE:
        return OUTCOME_DONE
    return OUTCOME_ALREADY if verdict in _ALREADY else OUTCOME_NOT


@dataclass(frozen=True, slots=True)
class ReportRow:
    position: int
    kind: str
    username: str
    shortcode: str
    verdict: str
    count: int = 0
    candidate: str = ""  # state in ``feed_candidate_accounts`` (NEW / APPROVED / DISMISSED) or ""

    @property
    def outcome(self) -> str:
        return outcome_of(self.verdict)

    @property
    def is_unknown(self) -> bool:
        return self.verdict in UNKNOWN_VERDICTS

    @property
    def is_catalog(self) -> bool:
        """In the catalog but not controlled (deleted / inactive / quarantine…): it may be active again."""

        return self.verdict in CATALOG_VERDICTS

    @property
    def is_candidate(self) -> bool:
        return self.is_unknown or self.is_catalog

    @property
    def post_url(self) -> str:
        return f"https://www.instagram.com/p/{self.shortcode}/" if self.shortcode else ""


@dataclass(frozen=True, slots=True)
class ReportHeader:
    id: int
    job_id: str
    created_at: str
    stopped_by: str
    aborted: str
    steps: int
    rows: int


def resolve_verdicts(connection: Connection, seen: list[FeedSeen]) -> list[FeedSeen]:
    """Split ``story_uncontrolled`` into «not in the catalog» and «in the catalog but not controlled»."""

    resolved: list[FeedSeen] = []
    for item in seen:
        verdict = item.verdict
        if verdict == STORY_UNCONTROLLED:
            row = connection.execute(
                "SELECT 1 FROM catalog_accounts WHERE username = ? COLLATE NOCASE", (item.username,)
            ).fetchone()
            if row is None:
                verdict = STORY_UNKNOWN
        resolved.append(FeedSeen(item.kind, item.username, verdict, item.shortcode, item.count))
    return resolved


def save_report(connection: Connection, feed: FeedResult, raw: str, *, now: datetime | None = None) -> int:
    """Store the report (rows with resolved verdicts) and return its id."""

    stamp = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M:%S")
    cursor = connection.execute(
        "INSERT INTO feed_reports (job_id, created_at, stopped_by, aborted, steps, result_json) VALUES (?, ?, ?, ?, ?, ?)",
        (feed.job_id, stamp, feed.stopped_by, feed.aborted, feed.steps, raw),
    )
    report_id = int(cursor.lastrowid)
    resolved = resolve_verdicts(connection, feed.seen)
    for position, item in enumerate(resolved, start=1):
        connection.execute(
            "INSERT INTO feed_report_rows (report_id, position, kind, username, shortcode, verdict, count)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (report_id, position, item.kind, item.username, item.shortcode, item.verdict, item.count),
        )
    connection.commit()
    _save_catalog_candidates(connection, feed.job_id, resolved, now)
    return report_id


def _save_catalog_candidates(
    connection: Connection, job_id: str, items: list[FeedSeen], now: datetime | None
) -> None:
    """Accounts of the catalog that are not controlled but showed up in the feed become candidates (origin
    ``CATALOG``) so the user is told they may be active again. A known candidate only gets its counters updated."""

    found: dict[str, FeedNewAccount] = {}
    for item in items:
        if item.verdict not in CATALOG_VERDICTS:
            continue
        key = item.username.casefold()
        if key in found:
            found[key].posts_seen += 1
            if not found[key].example_shortcode:
                found[key].example_shortcode = item.shortcode
        else:
            found[key] = FeedNewAccount(item.username, item.shortcode, posts_seen=1, origin=ORIGIN_CATALOG)
    if found:
        save_candidates(
            connection,
            FeedResult(job_id=job_id, aborted=None, stopped_by="", started_at="", finished_at="", new_accounts=list(found.values())),
            now=now,
        )


def list_reports(connection: Connection) -> list[ReportHeader]:
    """Stored reports, newest first."""

    rows = connection.execute(
        """
        SELECT r.id, r.job_id, r.created_at, r.stopped_by, COALESCE(r.aborted, ''), r.steps,
               (SELECT COUNT(*) FROM feed_report_rows w WHERE w.report_id = r.id)
        FROM feed_reports r ORDER BY r.id DESC
        """
    ).fetchall()
    return [ReportHeader(int(r[0]), str(r[1]), str(r[2]), str(r[3]), str(r[4]), int(r[5]), int(r[6])) for r in rows]


def load_report(connection: Connection, report_id: int) -> tuple[ReportHeader, list[ReportRow]] | None:
    """Header and rows of a report; each row carries the candidate state **now** (it can change after the scan)."""

    header = next((h for h in list_reports(connection) if h.id == report_id), None)
    if header is None:
        return None
    states = {
        str(r[0]).casefold(): str(r[1])
        for r in connection.execute("SELECT username, status FROM feed_candidate_accounts")
    }
    rows = [
        ReportRow(int(p), str(k), str(u), str(sc), str(v), int(c), states.get(str(u).casefold(), ""))
        for p, k, u, sc, v, c in connection.execute(
            "SELECT position, kind, username, shortcode, verdict, count FROM feed_report_rows"
            " WHERE report_id = ? ORDER BY position",
            (report_id,),
        )
    ]
    return header, rows


def load_report_result(connection: Connection, report_id: int) -> FeedResult | None:
    """The ``ig-feed-result/1`` stored with the report (to prepare the batch again)."""

    row = connection.execute("SELECT result_json FROM feed_reports WHERE id = ?", (report_id,)).fetchone()
    return parse_feed_result(str(row[0])) if row else None


def report_counts(rows: list[ReportRow]) -> dict[str, int]:
    counts = {OUTCOME_DONE: 0, OUTCOME_ALREADY: 0, OUTCOME_NOT: 0, "unknown": 0, "catalog": 0, "stories": 0, "posts": 0}
    for row in rows:
        counts[row.outcome] += 1
        counts["unknown"] += int(row.is_unknown)
        counts["catalog"] += int(row.is_catalog)
        counts["stories" if row.kind == KIND_STORY else "posts"] += 1
    return counts


def mark_unknown_accounts(
    connection: Connection, rows: list[ReportRow], status: str, job_id: str, *, now: datetime | None = None
) -> int:
    """Save (``APPROVED``) / dismiss (``DISMISSED``) / mark renamed (``RENAMED``) / restore (``NEW``) the candidate
    accounts of *rows* (unknown ones and catalog ones that are not controlled).

    An account that was never saved (a story-only account, or one over the new-accounts limit) is created first
    as a candidate. Returns how many accounts changed state.
    """

    wanted: dict[str, ReportRow] = {}
    for row in rows:
        if row.is_candidate:
            wanted.setdefault(row.username.casefold(), row)
    known = candidate_usernames(connection)
    created = [FeedNewAccount(r.username, example_shortcode=r.shortcode, posts_seen=1, origin=ORIGIN_CATALOG if r.is_catalog else ORIGIN_UNKNOWN) for k, r in wanted.items() if k not in known]
    if created:
        save_candidates(
            connection,
            FeedResult(job_id=job_id, aborted=None, stopped_by="", started_at="", finished_at="", new_accounts=created),
            now=now,
        )
    changed = set_candidate_status(connection, [r.username for r in wanted.values()], status, now=now)
    return changed + (len(created) if status == CANDIDATE_NEW else 0)

