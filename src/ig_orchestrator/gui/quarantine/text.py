"""Texts shown for quarantine entries (no Tk, testable)."""

from __future__ import annotations

from datetime import datetime

from ig_orchestrator.db.catalog_importer import split_destination_path
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.library.paths import to_abs
from ig_orchestrator.quarantine.service import QuarantineEntry, QuarantineService


def local_time(value: str | None) -> str:
    """Stored UTC timestamp shown in local time (``-`` when empty)."""

    if not value:
        return "-"
    try:
        return datetime.fromisoformat(value).astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return value


def tree_parent_folders(library_root: str, folder_rel: str) -> list[tuple[str, str]]:
    """``(path, name)`` of the catalog tree nodes above the quarantine folder, library root first.

    Same paths as ``build_catalog_tree`` (its node ids are ``folder:<path>``).
    """

    found: list[tuple[str, str]] = []
    path = ""
    for name in split_destination_path(to_abs(folder_rel, library_root))[:-1]:
        path = f"{path.rstrip(chr(92))}{chr(92)}{name}" if path else name
        found.append((path, name))
    return found


def entry_label(service: QuarantineService, entry: QuarantineEntry) -> str:
    """One line for the catalog tree."""

    parts = [
        t("quar.kind.new" if entry.is_new_account else "quar.kind.existing"),
        t(f"quar.case.{entry.case_code}"),
    ]
    if entry.available_again_at:
        parts.append(t("quar.flag.available"))
    continuation = service.continuation_batch(entry)
    if continuation is not None:
        parts.append(t("quar.flag.continuing", batch=continuation[1]))
    if entry.disk_state != "IN_QUARANTINE":
        parts.append(t(f"quar.disk.{entry.disk_state}"))
    return f"{entry.username}  [{' · '.join(parts)}]"


def entry_report(service: QuarantineService, entry: QuarantineEntry, folder: str | None) -> str:
    """Everything kept about an entry, for «Ver información»."""

    urls = service.urls(entry.id)
    pending = service.pending_urls(entry.id)
    continuation = service.continuation_batch(entry)
    rows = [
        ("quar.info.account", f"@{entry.username}"),
        ("quar.info.owner", entry.instagram_user_id or entry.owner_id or "-"),
        ("quar.info.kind", t("quar.kind.new" if entry.is_new_account else "quar.kind.existing")),
        ("quar.info.case", t(f"quar.case.{entry.case_code}")),
        ("quar.info.entered", f"{local_time(entry.entered_at)} ({entry.instance or '-'})"),
        ("quar.info.trigger", f"{t('quar.trigger.' + entry.trigger_kind)} {entry.trigger_detail or ''}".strip()),
        ("quar.info.first_check", entry.check_detail or "-"),
        (
            "quar.info.last_check",
            f"{local_time(entry.last_check_at)} · {entry.last_check_status or '-'} · {entry.last_check_detail or '-'}",
        ),
        ("quar.info.available", local_time(entry.available_again_at)),
        ("quar.info.source", f"{entry.source_batch_name or '-'} (id={entry.source_batch_id or '-'})"),
        ("quar.info.continuation", f"{continuation[1]} (id={continuation[0]})" if continuation else "-"),
        ("quar.info.original", entry.original_rel_path or "-"),
        ("quar.info.destination", entry.destination_path or "-"),
        ("quar.info.dates", f"{entry.start_init_date or '-'} / {entry.start_now_date or '-'}"),
        ("quar.info.stories", t("quar.yes" if entry.download_stories else "quar.no")),
        ("quar.info.disk", t(f"quar.disk.{entry.disk_state}")),
        ("quar.info.folder", folder or "-"),
        (
            "quar.info.urls",
            t("quar.info.urls_value", total=len(urls), done=sum(1 for u in urls if u.status == "COMPLETED"),
              pending=len(pending)),
        ),
    ]
    lines = [f"{t(key)}: {value}" for key, value in rows]
    lines += ["", t("quar.info.history")]
    lines += [
        f"  {local_time(e.at)}  {e.kind}  {('[' + e.instance + '] ') if e.instance else ''}{e.detail or ''}"
        for e in service.events(entry.id)
    ]
    lines += ["", t("quar.info.url_list")]
    lines += [
        f"  {u.status:<13} {u.url}" + (f"  — {u.error_text}" if u.error_text and u.status != "COMPLETED" else "")
        for u in urls
    ]
    return "\n".join(lines)


__all__ = ["entry_label", "entry_report", "local_time", "tree_parent_folders"]
