"""Mixin: Lote -> Intercambio y almacén -> Estado de escaneo entre instancias (feat-uc4-12)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from ig_orchestrator.db.instances_repository import InstanceRepository
from ig_orchestrator.exchange import scan_state as state
from ig_orchestrator.gui.i18n import t


def _local_date(text: str) -> str:
    try:
        return f"{datetime.fromisoformat(text).astimezone():%Y-%m-%d %H:%M}"
    except ValueError:
        return text


def describe_scan_state(connection, working: Path) -> tuple[list[str], str]:
    """``(lines, action)``; ``action`` is ``"send"``, ``"apply"`` or ``""``. Reads disk and share."""

    local = InstanceRepository(connection).get_local()
    if local is None:
        return [t("discards.error.no_instance")], ""
    if local.role == "MAIN":
        lines = [t("scanstate.main", name=local.name)]
        lines.append(t("scanstate.to_send", count=len(state.build_snapshot(connection, working)["accounts"])))
        workers = state.targets(connection)
        lines += [t("discards.target", name=w.name, path=w.exchange_path) for w in workers]
        sent = state.read_setting(connection, state.SENT_SETTING)
        if sent:
            data = json.loads(sent)
            lines.append(t("scanstate.last_sent", date=_local_date(data["at"]), count=data["count"],
                           names=", ".join(data["to"])))
        else:
            lines.append(t("discards.never_sent"))
        if not workers:
            return [*lines, t("discards.error.no_exchange")], ""
        return lines, "send"
    lines = [t("scanstate.worker", name=local.name), t("scanstate.not_used_yet")]
    try:
        items = state.incoming_scan_state(connection)
    except state.DiscardSyncError as exc:
        return [*lines, t(f"discards.error.{exc.code}")], ""
    if not items:
        lines.append(t("scanstate.none_incoming"))
    for item in items:
        if item.status == state.INVALID:
            lines.append(t("discards.invalid", name=item.path.name))
            continue
        lines.append(t("scanstate.incoming", source=item.source, date=_local_date(item.generated_at),
                       count=item.accounts, known=item.known, indexed=item.indexed))
        lines.append(t(f"discards.status.{item.status}"))
    return lines, "apply" if any(i.status == state.NEW for i in items) else ""


def run_scan_state(connection, working: Path, action: str) -> list[str]:
    try:
        if action == "send":
            result = state.send_scan_state(connection, working)
            return _sent_lines(result)
        applied = [i for i in state.apply_scan_state(connection) if i.status == state.NEW]
    except state.DiscardSyncError as exc:
        return [t(f"discards.error.{exc.code}")]
    return [_applied_line(i) for i in applied] or [t("discards.nothing_applied")]


def _sent_lines(result: state.SendResult) -> list[str]:
    lines = [t("discards.send_error", target=error) for error in result.errors]
    if result.written:
        lines.insert(0, t("scanstate.sent", count=result.count, names=", ".join(result.written)))
    return lines


def _applied_line(item: state.Incoming) -> str:
    return t("scanstate.applied", source=item.source, count=item.accounts, known=item.known)


def describe_auto_scan_state(result: state.AutoResult) -> list[str]:
    lines = _sent_lines(result.sent) if result.sent is not None else []
    lines += [_applied_line(i) for i in result.applied]
    if result.error:
        lines.append(t("scanstate.auto_failed", error=result.error))
    return lines


class ScanStateDialogMixin:
    def _open_scan_state_dialog(self) -> None:
        self._open_sync_window(
            "_scan_state_window", "scanstate.title", describe_scan_state, run_scan_state)
