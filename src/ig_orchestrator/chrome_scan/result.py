"""Validate and map an ``ig-scan-result/1`` into a batch draft (no Tk, no network)."""

from __future__ import annotations

import json
import re
from bisect import bisect_left
from dataclasses import dataclass, field
from pathlib import Path
from sqlite3 import Connection
from typing import TYPE_CHECKING
from urllib.parse import urlparse

from ig_orchestrator.db.remote_downloaded import downloaded_elsewhere
from ig_orchestrator.chrome_scan.discards import discarded_for
from ig_orchestrator.chrome_scan.remote import remote_state

if TYPE_CHECKING:
    from ig_orchestrator.gui.draft.models import BatchDraft

RESULT_SCHEMA = "ig-scan-result/1"
_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
_DIGITS = re.compile(r"^\d+$")
OK_STATUS = "OK"
# A carousel post has the id of the *post*, but its files on disk carry the ids of the *slides*,
# which Instagram allocates earlier. A post is therefore treated as already on disk when a post/reel file
# of the account has an id within this window below it. The window does not cover every case (3.9 % of
# 16,661 logged posts are further apart, up to days): posts the app downloaded before are recognised by
# ``_completed_media_ids``; the window is only for files that did not come through a batch.
CAROUSEL_WINDOW_SECONDS = 180
_CAROUSEL_WINDOW_IDS = (CAROUSEL_WINDOW_SECONDS * 1000) << 23  # an id is (milliseconds << 23)
NOT_IMPORTED_STATUSES = {"OWNER_MISMATCH", "NOT_FOUND", "PRIVATE_NO_ACCESS", "CUTOFF_NOT_REACHED", "ERROR"}


class ResultError(ValueError):
    """The pasted text is not a valid result for a known job."""


def shortcode_to_media_id(shortcode: str) -> int:
    value = 0
    for char in shortcode:
        index = _ALPHABET.find(char)
        if index < 0:
            raise ValueError(f"Invalid shortcode: {shortcode!r}")
        value = value * 64 + index
    return value


def publication_key(url: str) -> tuple[int, str] | None:
    """``(media id, canonical URL)`` of a ``/p/`` or ``/reel/`` URL (``?img_index`` and the rest dropped)."""

    parts = [p for p in urlparse(url.strip()).path.split("/") if p]
    for index, part in enumerate(parts[:-1]):
        if part.lower() in {"p", "reel", "reels", "tv"}:
            code = parts[index + 1]
            try:  # private-account posts carry a long code: the id is in its first 11 characters
                media_id = shortcode_to_media_id(code[:11])
            except ValueError:
                return None
            kind = "reel" if part.lower() in {"reel", "reels"} else "p"
            return media_id, f"https://www.instagram.com/{kind}/{code}/"
    return None


@dataclass(slots=True)
class AccountResult:
    username: str
    status: str
    owner_id_seen: str = ""
    current_username: str = ""
    urls: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    stories_downloaded: int = 0
    stories_skipped: int = 0  # already downloaded before (found, not fetched again)
    stories_dir: str = ""
    liked: bool = False
    notes: list[str] = field(default_factory=list)
    # Private accounts (feat-gui-51): posts/reels Chrome downloaded itself. ``url -> files`` relative to
    # Chrome's download folder (= the working folder), e.g. ``user/123.jpg`` or ``user/reels/456.mp4``.
    private_downloaded: dict[str, list[str]] = field(default_factory=dict)
    private_failed: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ScanResult:
    job_id: str
    aborted: str | None
    started_at: str
    finished_at: str
    accounts: list[AccountResult]


def parse_result(text: str, *, jobs_directory: Path | None = None) -> ScanResult:
    """Parse and validate. With *jobs_directory*, the ``job_id`` must be a known job file there."""

    try:
        data = json.loads(text)
    except (ValueError, TypeError) as exc:
        raise ResultError(f"JSON inválido: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != RESULT_SCHEMA:
        raise ResultError(f"Esquema desconocido (se esperaba {RESULT_SCHEMA})")
    job_id = data.get("job_id")
    if not isinstance(job_id, str) or not job_id or re.search(r"[\\/]|\.\.", job_id):
        raise ResultError("job_id ausente o inválido")
    if jobs_directory is not None and not (jobs_directory / f"{job_id}.json").is_file():
        raise ResultError(f"job_id desconocido: no hay {job_id}.json en data/chrome_jobs")
    raw_accounts = data.get("accounts")
    if not isinstance(raw_accounts, list):
        raise ResultError("accounts debe ser una lista")
    accounts: list[AccountResult] = []
    for raw in raw_accounts:
        accounts.append(_parse_account(raw))
    aborted = data.get("aborted")
    return ScanResult(
        job_id=job_id,
        aborted=str(aborted) if aborted else None,
        started_at=str(data.get("started_at") or ""),
        finished_at=str(data.get("finished_at") or ""),
        accounts=accounts,
    )


def _id_string(value: object, label: str) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, bool) or not isinstance(value, str):
        raise ResultError(f"{label} debe ser string (los ids superan 2^53)")
    if not _DIGITS.match(value):
        raise ResultError(f"{label} no es numérico: {value!r}")
    return value


def _parse_account(raw: object) -> AccountResult:
    if not isinstance(raw, dict) or not isinstance(raw.get("username"), str) or not raw["username"].strip():
        raise ResultError("Cuenta sin username")
    username = raw["username"].strip()
    _id_string(raw.get("newest_media_id"), f"{username}.newest_media_id")
    stories = raw.get("stories") if isinstance(raw.get("stories"), dict) else {}
    urls = raw.get("urls") or []
    gaps = raw.get("gaps") or []
    if not isinstance(urls, list) or not isinstance(gaps, list):
        raise ResultError(f"{username}: urls/gaps deben ser listas")
    return AccountResult(
        username=username,
        status=str(raw.get("status") or "ERROR"),
        owner_id_seen=_id_string(raw.get("owner_id_seen"), f"{username}.owner_id_seen"),
        current_username=str(raw.get("current_username") or ""),
        urls=[str(u) for u in urls],
        gaps=[str(u) for u in gaps],
        stories_downloaded=int(stories.get("downloaded") or 0),
        stories_skipped=int(stories.get("skipped") or 0),
        stories_dir=str(stories.get("dir") or ""),
        liked=bool(raw.get("liked")),
        notes=[str(n) for n in (raw.get("notes") or [])],
        **_parse_private_downloads(username, raw.get("private_downloads")),
    )


def _safe_relative_file(username: str, value: object) -> str | None:
    """``user/x.jpg`` or ``user/reels/x.mp4`` under the account folder; anything else is refused."""

    if not isinstance(value, str):
        return None
    parts = value.replace("\\", "/").split("/")
    if len(parts) not in (2, 3) or parts[0].casefold() != username.casefold():
        return None
    if len(parts) == 3 and parts[1] != "reels":
        return None
    name = parts[-1]
    if not re.fullmatch(r"\d+\.(jpg|jpeg|png|webp|mp4)", name, re.IGNORECASE):
        return None
    return "/".join(parts)


def _parse_private_downloads(username: str, raw: object) -> dict:
    """``private_downloads`` of a result entry (script >= 3.7.0); malformed items are dropped."""

    downloaded: dict[str, list[str]] = {}
    failed: list[str] = []
    if isinstance(raw, dict):
        for entry in raw.get("downloaded") or []:
            if not isinstance(entry, dict) or not isinstance(entry.get("url"), str):
                continue
            files = [f for f in (_safe_relative_file(username, x) for x in entry.get("files") or []) if f]
            if files and len(files) == len(entry.get("files") or []):
                downloaded[entry["url"]] = files
            else:
                failed.append(entry["url"])  # a file path we do not trust: let the app download it
        for entry in raw.get("failed") or []:
            url = entry.get("url") if isinstance(entry, dict) else entry
            if isinstance(url, str):
                failed.append(url)
    return {"private_downloaded": downloaded, "private_failed": failed}


def private_downloads_json(account: AccountResult) -> dict:
    """``private_downloads`` back to the contract form (saved scans keep it, feat-gui-51)."""

    return {
        "downloaded": [{"url": url, "files": list(files)} for url, files in account.private_downloaded.items()],
        "failed": [{"url": url} for url in account.private_failed],
    }


def parse_account(raw: object) -> AccountResult:
    """One ``accounts[]`` entry of a result (also the ``account`` of a bridge progress, feat-gui-50)."""

    return _parse_account(raw)


# Notes the script puts on the account it was scanning when the job stopped or aborted
# (``jobResultadosConPendiente``): that account was not really scanned and stays pending.
_INTERRUPTED_NOTES = ("Job detenido", "Job abortado")


def is_interrupted(account: AccountResult, aborted: str | None) -> bool:
    """True for the half-scanned account of a stopped/aborted job (it must be scanned again)."""

    return bool(aborted) and account.status == "ERROR" and any(
        note.startswith(_INTERRUPTED_NOTES) for note in account.notes
    )


@dataclass(slots=True)
class AccountImport:
    result: AccountResult
    urls: list[str] = field(default_factory=list)  # new, deduplicated, not on disk
    recovered: list[str] = field(default_factory=list)  # subset of ``urls`` that came from ``gaps``
    already_on_disk: int = 0
    warnings: list[str] = field(default_factory=list)
    importable: bool = False
    owner_to_save: str = ""  # catalog has none and Chrome saw one
    elsewhere: int = 0  # left out: another instance already downloaded them (feat-uc4-15)
    # Subset of ``urls`` Chrome already downloaded (private accounts, feat-gui-51): canonical URL -> files.
    chrome_files: dict[str, list[str]] = field(default_factory=dict)


@dataclass(slots=True)
class ImportPlan:
    scan: ScanResult
    accounts: list[AccountImport]
    pending: list[str] = field(default_factory=list)  # job accounts the aborted scan never reached

    @property
    def importable(self) -> list[AccountImport]:
        return [a for a in self.accounts if a.importable]

    @property
    def rejected(self) -> list[AccountImport]:
        return [a for a in self.accounts if not a.importable]

    @property
    def total_urls(self) -> int:
        return sum(len(a.urls) for a in self.importable)

    @property
    def stories_downloaded(self) -> int:
        return sum(a.result.stories_downloaded for a in self.accounts)

    @property
    def chrome_downloaded(self) -> int:
        """URLs of private accounts that Chrome already downloaded (they enter the batch completed)."""

        return sum(len(a.chrome_files) for a in self.importable)


def _file_media_id(relative: str) -> int:
    """Media id of a Chrome download, ``<user>/<pk>.<ext>``."""

    return int(relative.rsplit("/", 1)[-1].split(".", 1)[0])


def _disk_ids(connection: Connection, username: str) -> tuple[set[int], str, list[int]]:
    """``(every media id, catalog owner id, sorted post/reel ids)`` of the account's indexed files."""

    row = connection.execute(
        "SELECT id, COALESCE(instagram_user_id, '') FROM catalog_accounts WHERE username = ? COLLATE NOCASE",
        (username,),
    ).fetchone()
    if row is None:
        return set(), "", []
    rows = connection.execute("SELECT media_id, kind FROM media_index WHERE account_id = ?", (row[0],)).fetchall()
    ids = {int(r[0]) for r in rows}
    publications = sorted({int(r[0]) for r in rows if r[1] in (0, 1)})  # not stories/highlights
    return ids, str(row[1]), publications


def _present_ids(connection: Connection, username: str) -> tuple[set[int], str, list[int]]:
    """``_disk_ids`` plus what the user discarded in the viewer (feat-uc2-36) and, on a worker, what
    the main instance says it has (feat-uc4-13)."""

    ids, owner, publications = _disk_ids(connection, username)
    gone = discarded_for(connection, username)
    received = remote_state(connection, username)
    have = received.known_ids if received else frozenset()
    return ids | gone.ids | have, owner, sorted({*publications, *gone.publications, *have})


def _completed_media_ids(connection: Connection, username: str) -> set[int]:
    """Post ids of the account's URLs already COMPLETED in any batch (exact, unlike the file ids)."""

    rows = connection.execute(
        """
        SELECT DISTINCT u.url
        FROM batch_urls u
        JOIN batch_url_statuses s ON s.id = u.status_id
        JOIN batch_accounts b ON b.id = u.batch_account_id
        JOIN catalog_accounts a ON a.id = b.catalog_account_id
        WHERE a.username = ? COLLATE NOCASE AND s.code = 'COMPLETED'
        """,
        (username,),
    ).fetchall()
    received = remote_state(connection, username)
    sent = set(received.done_ids) if received else set()
    return sent | {key[0] for key in (publication_key(str(r[0])) for r in rows) if key}


def on_disk(media_id: int, all_ids: set[int], publications: list[int]) -> bool:
    """Exact id, or a carousel whose slides (ids just below the post id) are on disk."""

    if media_id in all_ids:
        return True
    index = bisect_left(publications, media_id - _CAROUSEL_WINDOW_IDS)
    return index < len(publications) and publications[index] <= media_id


def plan_import(
    connection: Connection,
    scan: ScanResult,
    *,
    job_usernames: list[str] | None = None,
    include_elsewhere: bool = False,
) -> ImportPlan:
    """Per account: new URLs (carousels folded, result order kept) or the reason it is left out.

    A URL is not new when it is on disk or the app already completed it for that account (both counted
    in ``already_on_disk``). What another instance says it downloaded is left out too (``elsewhere``)
    unless ``include_elsewhere``.
    """

    items: list[AccountImport] = []
    interrupted: list[str] = []
    for account in scan.accounts:
        if is_interrupted(account, scan.aborted):
            interrupted.append(account.username)  # half-scanned when Chrome stopped: still pending
            continue
        item = AccountImport(result=account)
        known_ids, catalog_owner, publications = _present_ids(connection, account.username)
        index_ids, _owner, index_publications = _disk_ids(connection, account.username)
        gone = discarded_for(connection, account.username).ids
        if account.status != OK_STATUS:
            item.warnings.append(account.status)
            items.append(item)
            continue
        seen: set[int] = set()
        completed = _completed_media_ids(connection, account.username)
        elsewhere = set() if include_elsewhere else downloaded_elsewhere(connection, account.username)
        # On a worker, what is not newer than the received cutoff was already seen by the main
        # instance (the script lists old pinned posts too); ``gaps`` are the exception.
        received = remote_state(connection, account.username)
        seen_up_to = received.cutoff if received and received.cutoff else 0
        gap_ids = {k[0] for k in map(publication_key, account.gaps) if k}
        url_ids = {k[0] for k in map(publication_key, account.urls) if k}
        chrome_by_id = {
            key[0]: files
            for key, files in ((publication_key(u), f) for u, f in account.private_downloaded.items())
            if key
        }
        for url in [*account.urls, *account.gaps]:
            key = publication_key(url)
            if key is None:
                item.warnings.append(f"URL ignorada: {url}")
                continue
            media_id, canonical = key
            if media_id in seen:
                continue
            seen.add(media_id)
            files = chrome_by_id.get(media_id, [])
            kept = [f for f in files if _file_media_id(f) not in gone]
            if files and kept and len(kept) < len(files):
                # Carousel discarded in part: what is left still belongs in the batch.
                present = on_disk(media_id, index_ids, index_publications)
            else:
                present = (bool(files) and not kept) or on_disk(media_id, known_ids, publications)
                present = present or (not files and media_id <= seen_up_to and media_id not in gap_ids)
            if media_id in completed or present:
                item.already_on_disk += 1
                continue
            if media_id in elsewhere and not files:  # what Chrome just downloaded here stays
                item.elsewhere += 1
                continue
            item.urls.append(canonical)
            if media_id not in url_ids:
                item.recovered.append(canonical)
            if kept:
                item.chrome_files[canonical] = kept
        if account.owner_id_seen and not catalog_owner:
            item.owner_to_save = account.owner_id_seen
        item.importable = True
        items.append(item)
    done = {a.username.casefold() for a in scan.accounts if a.username not in interrupted}
    pending = [u for u in job_usernames or [] if u.casefold() not in done]
    if not job_usernames:
        pending = interrupted
    return ImportPlan(scan=scan, accounts=items, pending=pending)


def build_draft(plan: ImportPlan, batch_name: str, start_date: str) -> "BatchDraft":
    """Accounts with new URLs into a draft: stories off (Chrome already got them), repeats merged.

    The URLs Chrome already downloaded go in too: ``private_downloads.record_chrome_downloads`` marks
    them completed once the batch is saved (feat-gui-51).
    """

    # Imported here: ``ig_orchestrator.gui`` loads the shell, which loads the Chrome-scan mixin.
    from ig_orchestrator.gui.draft.merge import find_account_index, merge_account_drafts
    from ig_orchestrator.gui.draft.models import AccountDraft, BatchDraft

    draft = BatchDraft(batch_name=batch_name, default_start_now_date=start_date)
    for item in plan.importable:
        if not item.urls:
            continue  # nothing new: an account without URLs is not a batch row
        incoming = AccountDraft(
            username=item.result.username,
            download_stories=False,
            urls=list(item.urls),
        )
        index = find_account_index(draft.accounts, incoming.username)
        if index is None:
            draft.accounts.append(incoming)
        else:
            draft.accounts[index] = merge_account_drafts(draft.accounts[index], incoming)
    return draft


def save_owner_ids(connection: Connection, plan: ImportPlan) -> int:
    """Store the owner ids Chrome saw for catalog accounts that had none (caller asked the user)."""

    saved = 0
    for item in plan.importable:
        if item.owner_to_save:
            cursor = connection.execute(
                "UPDATE catalog_accounts SET instagram_user_id = ?, updated_at = datetime('now')"
                " WHERE username = ? COLLATE NOCASE AND COALESCE(instagram_user_id, '') = ''",
                (item.owner_to_save, item.result.username),
            )
            saved += cursor.rowcount
    connection.commit()
    return saved


def load_job(jobs_directory: Path, job_id: str) -> dict:
    """The saved ``ig-scan-job/1`` for *job_id* (``{}`` when missing or unreadable)."""

    try:
        return json.loads((jobs_directory / f"{job_id}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def suggest_batch_name(job: dict, job_id: str, existing: set[str]) -> str:
    """``Chrome_<date>_<folder>`` (a ``_2``, ``_3``… suffix when the name is taken)."""

    created = str(job.get("created_at") or "")[:10] or job_id[:8]
    source = str((job.get("source") or {}).get("path") or (job.get("source") or {}).get("kind") or "")
    folder = re.sub(r"[^\w.\-]+", "-", source.replace("\\", "/").split("/")[-1]).strip("-")
    base = "_".join(part for part in ("Chrome", created, folder) if part)
    name, number = base, 2
    taken = {n.casefold() for n in existing}
    while name.casefold() in taken:
        name = f"{base}_{number}"
        number += 1
    return name
