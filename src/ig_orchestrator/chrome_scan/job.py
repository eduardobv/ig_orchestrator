"""Build the ``ig-scan-job/1`` that the Tampermonkey runner reads (no Tk, no network).

Every media id travels as a **string**: Instagram ids exceed 2**53 and JavaScript would round them.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from sqlite3 import Connection

from ig_orchestrator.chrome_scan.discards import discarded_for, library_publications
from ig_orchestrator.chrome_scan.remote import has_received_state, advance_with_own_downloads, remote_state
from ig_orchestrator.chrome_scan.result import on_disk, publication_key

JOB_SCHEMA = "ig-scan-job/1"
MAX_ACCOUNTS_LIMIT = 50
FAVORITES_KIND = "favorites"  # source kind of «Preparar escaneo en Chrome (favoritos)»: no 50 cap
FEED_KIND = "feed"  # source kind of a scan made from a «Para ti» feed result (feat-gui-62): no 50 cap either
STALE_INDEX_DAYS = 7
QUARANTINE_FOLDER = "07.quarantine"
_DELETED_INACTIVE = re.compile(r"-(delete[d]?|inactiv(?:e|a|o))$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class JobOptions:
    stories: bool = True
    mark_like: bool = False
    recent_check: int = 0  # 0 / 24 / 48 (phase 4)
    max_accounts: int = MAX_ACCOUNTS_LIMIT
    max_pages: int = 8
    delay_between_accounts_s: tuple[int, int] = (20, 60)
    delay_between_steps_ms: tuple[int, int] = (2500, 6000)
    speed_mode: str = "medium"  # informational: which speed profile filled the two delays

    def clamped(self, limit: int = MAX_ACCOUNTS_LIMIT) -> "JobOptions":
        """Valid copy; *limit* is the account cap (50, or the favorite count for a favorites job)."""

        recent = self.recent_check if self.recent_check in (0, 24, 48) else 0
        return JobOptions(
            stories=self.stories,
            mark_like=self.mark_like,
            recent_check=recent,
            max_accounts=max(1, min(max(1, int(limit)), int(self.max_accounts))),
            max_pages=max(1, int(self.max_pages)),
            delay_between_accounts_s=self.delay_between_accounts_s,
            delay_between_steps_ms=self.delay_between_steps_ms,
            speed_mode=self.speed_mode,
        )


@dataclass(frozen=True, slots=True)
class Candidate:
    account_id: int
    username: str
    owner_id: str
    folder_path: str  # absolute catalog folder path
    rel_path: str  # relative to the library root, ``<folder>\<username>``
    cutoff_media_id: int | None  # None: no files on disk
    index_age_days: int | None
    indexed_at: str | None
    is_private: bool = False  # catalog mark: Chrome downloads its new posts/reels itself (feat-gui-51)
    remote: bool = False  # uses the state received from the main instance (feat-uc4-13)


@dataclass(slots=True)
class JobPlan:
    """What the dialog shows and what ``to_dict`` serialises."""

    source_kind: str
    source_path: str
    candidates: list[Candidate] = field(default_factory=list)  # with files, tree order
    skipped_no_files: list[str] = field(default_factory=list)
    not_in_main: list[str] = field(default_factory=list)  # worker: not active on the main instance
    options: JobOptions = field(default_factory=JobOptions)
    job_id: str = ""
    created_at: str = ""
    # Explicit choice of the dialog table (feat-gui-50): account ids ticked by the user. ``None`` keeps
    # the old rule (the first ``max_accounts`` candidates in tree order).
    chosen: list[int] | None = None

    @property
    def account_limit(self) -> int:
        """Cap of the job: 50, except a favorites / feed job, capped by its own candidates (feat-gui-48)."""

        if self.source_kind in (FAVORITES_KIND, FEED_KIND):
            return max(1, len(self.candidates))
        return MAX_ACCOUNTS_LIMIT

    @property
    def selected(self) -> list[Candidate]:
        if self.chosen is not None:
            wanted = set(self.chosen)
            return [c for c in self.candidates if c.account_id in wanted][: self.account_limit]
        return self.candidates[: self.options.max_accounts]

    @property
    def left_out(self) -> list[Candidate]:
        if self.chosen is not None:
            taken = {c.account_id for c in self.selected}
            return [c for c in self.candidates if c.account_id not in taken]
        return self.candidates[self.options.max_accounts :]

    @property
    def stale(self) -> list[Candidate]:
        return [c for c in self.candidates if not c.remote and _is_old(c)]

    @property
    def stale_remote(self) -> list[Candidate]:
        """Old received state: syncing with the disk cannot help, the main instance has to send again."""

        return [c for c in self.candidates if c.remote and _is_old(c)]

    def to_dict(self, connection: Connection | None = None) -> dict:
        options = self.options
        accounts = []
        for item in self.selected:
            known = (
                recent_media_ids(connection, item.account_id, options.recent_check, item.username)
                if connection is not None and options.recent_check
                else []
            )
            # feat-uc4-16: on a worker, the stories the main instance already has (the script skips them)
            received = remote_state(connection, item.username) if connection is not None and options.stories else None
            stories = [str(i) for i in sorted(received.story_ids)] if received else []
            accounts.append(
                {
                    "username": item.username,
                    "owner_id": item.owner_id,
                    "path": item.rel_path,
                    "cutoff_media_id": str(item.cutoff_media_id),
                    "cutoff_date": _cutoff_date(item.indexed_at),
                    "index_age_days": item.index_age_days,
                    "known_recent_ids": known,
                    "known_story_ids": stories,
                    "private": item.is_private,
                }
            )
        return {
            "schema": JOB_SCHEMA,
            "job_id": self.job_id,
            "created_at": self.created_at,
            "source": {"kind": self.source_kind, "path": self.source_path},
            "options": {
                "stories": options.stories,
                "mark_like": options.mark_like,
                "recent_check": options.recent_check,
                "max_accounts": len(accounts) if self.chosen is not None else options.max_accounts,
                "max_pages": options.max_pages,
                "delay_between_accounts_s": list(options.delay_between_accounts_s),
                "delay_between_steps_ms": list(options.delay_between_steps_ms),
                "speed_mode": options.speed_mode,
            },
            "accounts": accounts,
        }


def _is_old(candidate: Candidate) -> bool:
    return candidate.index_age_days is not None and candidate.index_age_days > STALE_INDEX_DAYS


def _cutoff_date(indexed_at: str | None) -> str:
    return (indexed_at or "")[:10]


def _library_root(connection: Connection) -> str:
    row = connection.execute(
        "SELECT full_path FROM catalog_folders WHERE parent_id IS NULL ORDER BY depth, id LIMIT 1"
    ).fetchone()
    return str(row[0]) if row else ""


def _relative(path: str, root: str) -> str:
    if root and path.casefold().startswith(root.casefold()):
        return path[len(root) :].lstrip("\\/")
    return path


def _is_excluded_folder(full_path: str) -> bool:
    for part in re.split(r"[\\/]+", full_path):
        if part.casefold() == QUARANTINE_FOLDER or _DELETED_INACTIVE.search(part):
            return True
    return False


def folder_paths(connection: Connection, folder_ids: list[int]) -> list[str]:
    paths: list[str] = []
    for folder_id in folder_ids:
        row = connection.execute("SELECT full_path FROM catalog_folders WHERE id = ?", (folder_id,)).fetchone()
        if row:
            paths.append(str(row[0]))
    return paths


def _age_days(indexed_at: str | None, now: datetime) -> int | None:
    if not indexed_at:
        return None
    try:
        stamp = datetime.fromisoformat(indexed_at)
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    reference = now if now.tzinfo else now.replace(tzinfo=timezone.utc)
    return max(0, (reference - stamp).days)


def plan_job(
    connection: Connection,
    *,
    folder_ids: list[int] | None = None,
    account_ids: list[int] | None = None,
    favorites: bool = False,
    options: JobOptions | None = None,
    now: datetime | None = None,
) -> JobPlan:
    """Pick the active accounts of the selection; accounts without files on disk are listed apart."""

    options = (options or JobOptions()).clamped()
    now = now or datetime.now(timezone.utc)
    root = _library_root(connection)
    where = ["s.code = 'ENABLED'"]
    params: list[object] = []
    if favorites:
        where.append("a.is_favorite = 1")
        kind, source_path = FAVORITES_KIND, FAVORITES_KIND
    elif account_ids:
        where.append("a.id IN (%s)" % ",".join("?" * len(account_ids)))
        params.extend(account_ids)
        kind, source_path = "accounts", ""
    else:
        paths = folder_paths(connection, folder_ids or [])
        if not paths:
            return JobPlan("folder", "", options=options, **_stamp(now, "folder"))
        clauses = []
        for path in paths:
            clauses.append("(lower(f.full_path) = lower(?) OR lower(f.full_path) LIKE lower(?) ESCAPE '\\')")
            escaped = path.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            params.extend([path, escaped + "\\\\%"])
        where.append("(" + " OR ".join(clauses) + ")")
        kind = "folder"
        source_path = _relative(paths[0], root) if len(paths) == 1 else ""
    rows = connection.execute(
        f"""
        SELECT a.id, a.username, COALESCE(a.instagram_user_id, ''), COALESCE(f.full_path, '')
        FROM catalog_accounts a
        JOIN catalog_account_statuses s ON s.id = a.status_id
        LEFT JOIN catalog_folders f ON f.id = a.folder_id
        WHERE {' AND '.join(where)}
        """,
        params,
    ).fetchall()
    rows = sorted(rows, key=lambda r: (str(r[3]).casefold(), str(r[1]).casefold()))
    plan = JobPlan(kind, source_path, options=options, **_stamp(now, source_path or kind))
    from ig_orchestrator.library.account_card import list_private_usernames  # lazy: library pulls more

    private = list_private_usernames(connection)
    only_received = has_received_state(connection)
    for account_id, username, owner_id, folder in rows:
        if _is_excluded_folder(str(folder)):
            continue
        state = connection.execute(
            "SELECT max_media_id, indexed_at FROM media_index_state WHERE account_id = ? AND kind IN (0, 1)",
            (account_id,),
        ).fetchall()
        ids = [int(r[0]) for r in state if r[0] is not None]
        ids = ids or library_publications(connection, str(username))
        received = remote_state(connection, str(username))
        if received is None and only_received:
            plan.not_in_main.append(str(username))
            continue
        if received is not None and received.cutoff is not None:
            ids = [*ids, received.cutoff]
        if not ids:
            plan.skipped_no_files.append(str(username))
            continue
        indexed_at = max((str(r[1]) for r in state if r[1]), default=None)
        if received is not None:
            indexed_at = max(indexed_at or "", received.generated_at) or None
            owner_id = owner_id or received.owner_id
        cutoff = cutoff_with_discards(connection, int(account_id), str(username), max(ids))
        relative_folder = _relative(str(folder), root)
        plan.candidates.append(
            Candidate(
                account_id=int(account_id),
                username=str(username),
                owner_id=str(owner_id),
                folder_path=str(folder),
                rel_path=f"{relative_folder}\\{username}" if relative_folder else str(username),
                cutoff_media_id=advance_with_own_downloads(connection, int(account_id), cutoff),
                index_age_days=_age_days(indexed_at, now),
                indexed_at=indexed_at,
                is_private=str(username).casefold() in private or bool(received and received.private),
                remote=received is not None,
            )
        )
    if favorites:
        # Every favorite goes in the job: the cap is the favorite count, not 50.
        plan.options = replace(options, max_accounts=plan.account_limit).clamped(plan.account_limit)
    return plan


def _stamp(now: datetime, label: str) -> dict[str, str]:
    local = now.astimezone() if now.tzinfo else now
    safe = re.sub(r"[^\w.\-]+", "-", label).strip("-") or "job"
    return {
        "job_id": f"{local:%Y%m%d-%H%M}-{safe}",
        "created_at": f"{local:%Y-%m-%dT%H:%M:%S}",
    }


def cutoff_with_discards(connection: Connection, account_id: int, username: str, index_max: int) -> int:
    """Raise the cutoff to the newest discarded post/reel, never past a URL still to be downloaded."""

    gone = discarded_for(connection, username)
    newer = {media_id for media_id in gone.cutoff if media_id > index_max}
    if not newer:
        return index_max
    rows = connection.execute(
        """
        SELECT u.url, s.code FROM batch_urls u
        JOIN batch_url_statuses s ON s.id = u.status_id
        JOIN batch_accounts b ON b.id = u.batch_account_id
        WHERE b.catalog_account_id = ?
        """,
        (account_id,),
    ).fetchall()
    completed: set[int] = set()
    unfinished: set[int] = set()
    for url, code in rows:
        key = publication_key(str(url))
        if key is not None:
            (completed if code == "COMPLETED" else unfinished).add(key[0])
    present = sorted(gone.publications)
    waiting = [
        media_id
        for media_id in unfinished - completed
        if media_id > index_max and not on_disk(media_id, set(gone.ids), present)
    ]
    limit = min(waiting, default=None)
    return max((m for m in newer if limit is None or m < limit), default=index_max)


def recent_media_ids(connection: Connection, account_id: int, count: int, username: str = "") -> list[str]:
    """Newest *count* media ids on disk (kinds 0 and 1) or discarded, as strings."""

    if count <= 0:
        return []
    rows = connection.execute(
        "SELECT DISTINCT media_id FROM media_index WHERE account_id = ? AND kind IN (0, 1)"
        " ORDER BY media_id DESC LIMIT ?",
        (account_id, count),
    ).fetchall()
    ids = {int(r[0]) for r in rows}
    if username:
        ids |= discarded_for(connection, username).publications
        received = remote_state(connection, username)
        if received is not None:
            ids |= received.known_ids | received.done_ids
    return [str(media_id) for media_id in sorted(ids, reverse=True)[:count]]


def jobs_dir(gui_db_path: str | Path) -> Path:
    return Path(gui_db_path).parent / "chrome_jobs"


def save_job_file(plan: JobPlan, connection: Connection, directory: Path) -> tuple[Path, str]:
    """Write ``<job_id>.json`` and return it with the JSON text."""

    text = json.dumps(plan.to_dict(connection), ensure_ascii=False, indent=2)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{plan.job_id}.json"
    path.write_text(text, encoding="utf-8")
    return path, text
