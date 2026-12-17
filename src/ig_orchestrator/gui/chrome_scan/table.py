"""Rows of the account table of «Preparar escaneo en Chrome» (feat-gui-50). No Tk: easy to test.

A row joins a candidate of the selection (can be ticked) with what the saved scan job knows about the
account (status, counts, batch) and with its last Chrome scan in any job (for the «scanned recently» mark).
"""

from __future__ import annotations

from dataclasses import dataclass

from ig_orchestrator.chrome_scan.job import Candidate
from ig_orchestrator.chrome_scan.store import PENDING, ScanAccountRow
from ig_orchestrator.gui.i18n import t

COLUMNS = (
    "sel", "username", "status", "checked", "stories", "urls_post", "urls_reel", "on_disk",
    "last_scan", "batch", "folder", "reason", "notes",
)
WIDTHS = {
    "sel": 34, "username": 150, "status": 120, "checked": 60, "stories": 70, "urls_post": 72,
    "urls_reel": 76, "on_disk": 84, "last_scan": 120, "batch": 150, "folder": 180, "reason": 260, "notes": 220,
}
CENTERED = {"sel", "checked", "stories", "urls_post", "urls_reel", "on_disk"}
TICK_ON = "☑"
TICK_OFF = "☐"
TICK_NONE = "–"  # not available for a new run (no longer a candidate)
QUEUED = "QUEUED"  # pseudo status: sent in the run that is going on
NOT_FOUND = "NOT_FOUND"  # the profile page does not exist: the usual sign of a deleted account


@dataclass(slots=True)
class TableRow:
    username: str
    account_id: int | None
    folder: str
    status: str = PENDING
    selectable: bool = True
    recent: bool = False  # scanned in Chrome in the last N hours (any job)
    last_scan: str = ""
    stories_downloaded: int = 0
    stories_skipped: int = 0
    urls_post: int = 0
    urls_reel: int = 0
    on_disk: int = 0
    batch_name: str = ""
    notes: str = ""
    deleted: bool = False  # already marked as deleted in the catalog (feat-gui-54)

    @property
    def processed(self) -> bool:
        return self.status not in (PENDING, QUEUED)


def _folder(candidate: Candidate) -> str:
    rel = candidate.rel_path.replace("/", "\\")
    return rel.rsplit("\\", 1)[0] if "\\" in rel else ""


def build_rows(
    candidates: list[Candidate],
    stored: list[ScanAccountRow] | None,
    *,
    last_scans: dict[str, str],
    recent: set[str],
    running_run: str = "",
    deleted: set[str] = frozenset(),
) -> list[TableRow]:
    """Table rows: the saved job order when there is one (plus new candidates), else the candidates."""

    by_name = {c.username.casefold(): c for c in candidates}
    rows: list[TableRow] = []
    seen: set[str] = set()
    for item in stored or []:
        key = item.username.casefold()
        seen.add(key)
        candidate = by_name.get(key)
        status = item.status
        if status == PENDING and running_run and item.run_job_id == running_run:
            status = QUEUED
        rows.append(
            TableRow(
                username=item.username,
                account_id=candidate.account_id if candidate else item.account_id,
                folder=item.folder_rel,
                status=status,
                selectable=candidate is not None,
                recent=key in recent,
                last_scan=last_scans.get(key, ""),
                stories_downloaded=item.stories_downloaded,
                stories_skipped=item.stories_skipped,
                urls_post=item.urls_post,
                urls_reel=item.urls_reel,
                on_disk=item.on_disk,
                batch_name=item.batch_name,
                notes=item.notes,
                deleted=key in deleted,
            )
        )
    for candidate in candidates:
        key = candidate.username.casefold()
        if key in seen:
            continue
        rows.append(
            TableRow(
                username=candidate.username,
                account_id=candidate.account_id,
                folder=_folder(candidate),
                recent=key in recent,
                last_scan=last_scans.get(key, ""),
            )
        )
    return rows


def status_text(status: str) -> str:
    key = f"chrome.st.{status}"
    text = t(key)
    return status if text == key else text


def reason_text(status: str, notes: str) -> str:
    """Plain explanation of why an account could not be scanned (feat-gui-56); empty when it was fine.

    ``notes`` is the «; »-joined list the script sends. The status gives the main reason; for ``ERROR``
    the notes tell which step failed.
    """

    if status in (PENDING, QUEUED, "OK"):
        return ""
    if status == "ERROR":
        low = notes.casefold()
        for marker, key in (
            ("job detenido", "interrupted"),
            ("job abortado", "interrupted"),
            ("navegacion", "navigation"),
            ("pagina_no_cargo", "page_timeout"),
        ):
            if marker in low:
                return t(f"chrome.reason.ERROR.{key}")
        detail = notes.split(";")[0].strip()
        return t("chrome.reason.ERROR.other", detail=detail or "—")
    key = f"chrome.reason.{status}"
    text = t(key)
    return status if text == key else text


def retry_targets(rows: list[TableRow], marked: list[int]) -> list[int]:
    """Row indexes «Reintentar» acts on (feat-gui-56): the marked rows that failed, or all failed rows.

    Failed = scanned (any status but OK), still a candidate and not marked as deleted.
    """

    def usable(row: TableRow) -> bool:
        return row.processed and row.status != "OK" and row.selectable and not row.deleted

    chosen = [i for i in marked if 0 <= i < len(rows) and usable(rows[i])]
    return chosen or [i for i, row in enumerate(rows) if usable(row)]


def stories_text(row: TableRow) -> str:
    if not row.processed or row.status != "OK":
        return ""
    if row.stories_downloaded:
        return f"✔ {row.stories_downloaded}"
    if row.stories_skipped:
        return f"✔ ({row.stories_skipped})"
    return "—"


def _stamp(value: str) -> str:
    return value[:16].replace("T", " ") if value else ""


def row_values(row: TableRow, ticked: bool) -> tuple[str, ...]:
    """Cell texts in ``COLUMNS`` order."""

    ok = row.status == "OK"
    return (
        (TICK_ON if ticked else TICK_OFF) if row.selectable else TICK_NONE,
        row.username,
        f"{status_text(row.status)} · {t('chrome.st.deleted')}" if row.deleted else status_text(row.status),
        "✔" if row.processed else "",
        stories_text(row),
        str(row.urls_post) if ok else "",
        str(row.urls_reel) if ok else "",
        str(row.on_disk) if ok else "",
        _stamp(row.last_scan),
        row.batch_name,
        row.folder,
        reason_text(row.status, row.notes),
        row.notes,
    )


def row_tags(row: TableRow) -> tuple[str, ...]:
    tags: list[str] = []
    if row.status not in (PENDING, QUEUED, "OK"):
        tags.append("failed")
    elif row.status == QUEUED:
        tags.append("queued")
    if row.batch_name:
        tags.append("in_batch")
    if row.recent and "failed" not in tags:  # both set the text colour: the failure wins
        tags.append("recent")
    if not row.selectable:
        tags.append("unavailable")
    return tuple(tags)


def deletion_targets(rows: list[TableRow], marked: list[int]) -> list[str]:
    """Usernames «Marcar como eliminadas» acts on (feat-gui-54).

    The marked rows the scan could not read (any status but OK) or, when none is marked, every
    «No existe» row. Accounts already marked as deleted are left out.
    """

    def usable(row: TableRow) -> bool:
        return row.processed and row.status != "OK" and not row.deleted

    chosen = [rows[i] for i in marked if usable(rows[i])]
    if not chosen:
        chosen = [r for r in rows if usable(r) and r.status == NOT_FOUND]
    return [r.username for r in chosen]


def auto_flow_failures(rows: list[TableRow], sent: set[str]) -> list[TableRow]:
    """Rows of the run (usernames in *sent*, casefolded) that did not end ``OK`` (feat-gui-58).

    Any of them (not found, private, error, not reached…) stops the automatic scan → batch → run flow.
    """

    return [r for r in rows if r.username.casefold() in sent and r.status != "OK"]


def removable_usernames(rows: list[TableRow], marked: list[int]) -> list[str]:
    """Usernames «Quitar del scan» acts on (feat-gui-55): marked rows not scanned yet."""

    return [rows[i].username for i in marked if 0 <= i < len(rows) and not rows[i].processed]


def summary_counts(rows: list[TableRow], ticked: set[int]) -> dict[str, int]:
    return {
        "total": len(rows),
        "ticked": sum(1 for r in rows if r.account_id in ticked and r.selectable),
        "processed": sum(1 for r in rows if r.processed),
        "pending": sum(1 for r in rows if not r.processed),
        "failed": sum(1 for r in rows if r.processed and r.status != "OK"),
        "urls": sum(r.urls_post + r.urls_reel for r in rows if r.status == "OK" and not r.batch_name),
        "recent": sum(1 for r in rows if r.recent),
    }
