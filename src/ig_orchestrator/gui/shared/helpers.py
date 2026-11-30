from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
import os
from pathlib import Path
import re
from sqlite3 import Connection
import tkinter as tk
from tkinter import ttk
import webbrowser

from ig_orchestrator.db.schema_mode import is_gui_schema
from ig_orchestrator.gui.catalog.colors import colors_for_entry
from ig_orchestrator.gui.catalog.service import AccountCatalogEntry
from ig_orchestrator.gui.draft.models import AccountDraft, BatchDraft
from ig_orchestrator.gui.batches.resume import AccountRuntimeProgress
from ig_orchestrator.gui.run.process_runner import NewAccountRenameParameters
from ig_orchestrator.gui.shared.i18n import t
from ig_orchestrator.settings import Settings


_CATALOG_COLORS = {
    "favorite": "#d9ead3",
    "inactive": "#fff2cc",
    "in_batch": "#f5c08c",
    "today": "#fff59d",
    "disabled": "#f4cccc",
    "private_fg": "#7b1fa2",
}

_BATCH_COLUMNS = (
    ("username", "Username"),
    ("prio", "Prio"),
    ("urls", "URLs"),
    ("status", "Estado"),
    ("stories", "Stories"),
    ("start_date", "Start date"),
)

_ACCOUNT_PROGRESS_RE = re.compile(
    r"\[(?P<current>\d+)/(?P<total>\d+)\s*\|\s*(?P<percentage>\d+)%\]"
)
_BOT_STATUS_RE = re.compile(r"\[GUI_BOT_STATUS\]\s+(?P<state>STALLED|RESUMED)")
_HTTP_STATUS_RE = re.compile(r"\[GUI_HTTP_STATUS\]\s+(?P<text>.+)")
_URL_RESULT_RE = re.compile(
    r"\[GUI_URL_RESULT\]\s+(?P<username>[^:]+):\s+(?P<result>OK|FAIL)"
    r"(?:\s+(?P<detail>[A-Za-z0-9_]+))?(?P<retry>\s+retry)?"
)
_RUN_STOP_RE = re.compile(r"\[GUI_RUN_STOP\]\s+(?P<count>\d+)")
_ITEM_PROGRESS_RE = re.compile(
    r"\[GUI_ITEM_PROGRESS\]\s+(?P<username>[^:]+):\s+"
    r"(?P<percentage>\d+)%\s+\((?P<current>\d+)/(?P<total>\d+)\)"
    r"(?P<retry>\s+retry)?"
)


def _gui_setting(connection: Connection, key: str, default: str) -> str:
    if not is_gui_schema(connection):
        return default
    try:
        row = connection.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (key,),
        ).fetchone()
    except Exception:
        return default
    if row is None or not str(row["value"]).strip():
        return default
    return str(row["value"])


async def _send_test_telegram(
    settings: Settings,
    target: str,
    *,
    bot_token: str = "",
    bot_chat_id: str = "",
) -> None:
    import asyncio

    from ig_orchestrator.telegram.notify_service import (
        send_bot_api_message,
        send_ephemeral_notification,
    )

    text = "Instagram Orchestrator: prueba de notificación"
    if bot_token.strip() and bot_chat_id.strip():
        await asyncio.to_thread(
            send_bot_api_message, bot_token.strip(), bot_chat_id.strip(), text
        )
        return
    await send_ephemeral_notification(settings, text, target=target)


def _suggest_batch_name() -> str:
    return f"descargas_{datetime.now().strftime('%Y_%m_%d_%H%M%S')}"


def _generate_default_batch_name() -> str:
    return datetime.now().strftime("descargas_%Y_%m_%d_%H_%M_%S")


def _catalog_entry_colors(
    entry: AccountCatalogEntry,
    *,
    in_batch: bool = False,
    today: bool = False,
    palette: dict[str, str] | None = None,
) -> dict[str, str]:
    return colors_for_entry(
        entry,
        palette or _CATALOG_COLORS,
        in_batch=in_batch,
        today=today,
    )


def _batch_mode_details(
    *,
    saved_batch_id: int | None,
    active_batch_id: int | None,
    batch_name: str,
) -> tuple[str, str, str, bool]:
    """Return explicit GUI labels for new, editable and already-started batches."""

    normalized_name = batch_name.strip() or "(sin nombre)"
    if saved_batch_id is not None:
        return (
            "Modo: EDITANDO LOTE REGISTRADO — "
            f"{normalized_name} (ID: {saved_batch_id})",
            "Actualizar lote",
            f"Ejecutar lote ID {saved_batch_id}",
            True,
        )
    if active_batch_id is not None:
        return (
            "Modo: LOTE YA INICIADO — "
            f"{normalized_name} (ID: {active_batch_id}). "
            "Pulsa «Nuevo lote» para registrar otro.",
            "Lote no editable",
            "Ejecución iniciada",
            False,
        )
    return (
        "Modo: NUEVO LOTE (sin registrar y sin ID)",
        "Registrar lote nuevo",
        "Ejecutar lote nuevo",
        True,
    )


def _window_mode_title(
    context: str,
    batch_name: str,
    history_readonly: bool,
    saved_batch_id: int | None,
    active_batch_id: int | None,
) -> str:
    name = batch_name.strip() or "-"
    if history_readonly:
        return t("mode.history", name=name, id=active_batch_id or "-")
    if saved_batch_id is not None:
        return t("mode.editing", name=name, id=saved_batch_id)
    if active_batch_id is not None:
        return t("mode.running", name=name, id=active_batch_id)
    return t("mode.new")


def _half_screen_geometry(
    screen_width: int,
    screen_height: int,
    position: str = "left",
) -> str:
    width = max(860, screen_width // 2)
    height = max(680, screen_height - 80)
    if position == "center":
        x_offset = (screen_width - width) // 2
    elif position == "right":
        x_offset = screen_width - width
    else:
        x_offset = 0
    return f"{width}x{height}+{x_offset}+0"


def catalog_focus_username(
    query: str,
    filtered: list[AccountCatalogEntry],
    previous: str | None,
) -> str | None:
    """Username to highlight after filtering the catalog.

    An exact query match (case-insensitive) wins so the searched account is
    selected in tree view even when folder peers are also shown. A single
    remaining match is highlighted next. Otherwise the previous selection is
    kept if it is still visible.
    """
    materialized = list(filtered)
    normalized = query.strip().casefold()
    if normalized:
        for entry in materialized:
            if entry.username.casefold() == normalized:
                return entry.username
        if len(materialized) == 1:
            return materialized[0].username
    if previous is None:
        return None
    visible = {entry.username for entry in materialized}
    if previous in visible:
        return previous
    return None


def batch_username_matches_filter(username: str, query: str) -> bool:
    normalized = query.strip().casefold()
    return not normalized or normalized in username.strip().casefold()


def filter_batch_accounts(
    accounts: list[AccountDraft],
    query: str,
) -> list[tuple[int, AccountDraft]]:
    """Return ``(original_index, account)`` pairs matching *query* on username."""
    return [
        (index, account)
        for index, account in enumerate(accounts)
        if batch_username_matches_filter(account.username, query)
    ]


def stories_cell_text(download_stories: bool) -> str:
    return "✅" if download_stories else "❌"


def priority_cell_text(priority: int) -> str:
    return str(priority) if int(priority or 0) > 0 else ""


def _username_heading_title(ascending: bool | None) -> str:
    if ascending is True:
        return "Username ▲"
    if ascending is False:
        return "Username ▼"
    return "Username"


def _sort_accounts_by_username(
    accounts: list[AccountDraft],
    *,
    ascending: bool,
) -> list[AccountDraft]:
    ranked = [account for account in accounts if int(account.priority or 0) > 0]
    rest = [account for account in accounts if int(account.priority or 0) <= 0]
    ranked.sort(key=lambda account: int(account.priority or 0))
    rest.sort(
        key=lambda account: account.username.casefold(),
        reverse=not ascending,
    )
    return [*ranked, *rest]


def _catalog_width_chars(usernames: Iterable[str]) -> int:
    """Return the initial catalog width in Tk character units."""
    return max(
        (len(str(username)) for username in usernames),
        default=len("Catalogo"),
    )


def _batch_column_samples(usernames: Iterable[str]) -> dict[str, str]:
    """Return the longest expected visible value for every batch column."""
    username_values = ["Username", *(str(username) for username in usernames)]
    longest_username = max(username_values, key=lambda value: (len(value), value))
    return {
        "username": longest_username,
        "prio": "Prio",
        "urls": "9999",
        "status": "Completada 9999/9999",
        "stories": "Stories",
        "start_date": "0000-00-00",
    }


def _play_completion_sound(root: tk.Misc) -> None:
    """Play the native Windows completion sound, with Tk's bell as fallback."""
    try:
        import winsound

        winsound.MessageBeep(winsound.MB_OK)
        return
    except (ImportError, OSError, RuntimeError):
        pass
    try:
        root.bell()
    except tk.TclError:
        pass


def _instagram_profile_url(username: str) -> str:
    normalized = username.strip().lstrip("@").strip()
    return f"https://www.instagram.com/{normalized}/"


def _open_chrome_tab(url: str) -> bool:
    try:
        chrome = webbrowser.get("chrome")
    except webbrowser.Error:
        return webbrowser.open_new_tab(url)
    return chrome.open_new_tab(url)


def _open_path_in_explorer(path: Path) -> None:
    """Open a local directory in the OS file manager (Explorer on Windows)."""
    target = Path(path)
    if not target.is_dir():
        raise FileNotFoundError(f"Directory not found: {target}")
    if os.name == "nt":
        os.startfile(str(target))  # type: ignore[attr-defined]
        return
    import subprocess

    subprocess.run(["xdg-open", str(target)], check=False)


def _set_ttk_enabled(widget: ttk.Widget, enabled: bool) -> None:
    """Change a ttk state without using unsupported configure options."""
    widget.state(("!disabled",) if enabled else ("disabled",))


def _timestamp_console_text(text: str, *, now: datetime | None = None) -> str:
    """Prefix every GUI console line with a local timestamp including milliseconds."""
    if not text:
        return ""
    current = now or datetime.now()
    timestamp = current.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    return "".join(f"{timestamp} {line}" for line in text.splitlines(keepends=True))


def _latest_executed_batch_name(connection: Connection) -> str | None:
    row = connection.execute(
        """
        SELECT input_batches.batch_name
        FROM runs
        JOIN input_batches ON input_batches.id = runs.batch_id
        WHERE runs.batch_id IS NOT NULL
        ORDER BY runs.started_at DESC, runs.id DESC
        LIMIT 1
        """
    ).fetchone()
    if row is not None:
        return str(row[0])

    row = connection.execute(
        """
        SELECT batch_name
        FROM input_batches
        ORDER BY id DESC
        LIMIT 1
        """
    ).fetchone()
    if row is None:
        return None
    return str(row[0])


def _draft_signature(draft: BatchDraft) -> tuple[object, ...]:
    return (
        draft.batch_name,
        draft.default_start_now_date,
        tuple(
            (
                account.username,
                account.download_stories,
                tuple(account.urls),
                account.start_now_date,
                account.is_new_account,
                account.is_catalog_update,
                account.is_renew,
                account.owner_id,
                account.start_init_date,
                account.destination_path,
                int(account.priority or 0),
            )
            for account in draft.accounts
        ),
    )


def _new_account_rename_parameters(
    accounts: list[AccountDraft],
) -> tuple[NewAccountRenameParameters, ...]:
    return tuple(
        NewAccountRenameParameters(
            username=account.username,
            owner_id=account.owner_id,
            start_init_date=account.start_init_date,
            destination_path=account.destination_path,
            renew=account.is_renew,
        )
        for account in accounts
        if account.is_new_account or account.is_renew
    )


def _account_display_status(
    account: AccountDraft,
    runtime: AccountRuntimeProgress | None,
) -> tuple[str, str]:
    if runtime is None:
        if account.is_new_account:
            return "Nueva", "pending"
        if account.is_catalog_update:
            return "Catálogo", "pending"
        if account.is_renew:
            return "Renew", "pending"
        if account.download_stories or account.urls:
            return "Preparada", "pending"
        return "Vacia", "failed"
    if runtime.renamed:
        return t("acct.status.renamed", done=runtime.completed_items, total=runtime.total_items), "completed"
    if runtime.status == "QUARANTINED":
        return t("acct.status.quarantined", done=runtime.completed_items, total=runtime.total_items), "quarantine"
    if runtime.status == "COMPLETED":
        text = f"Completada {runtime.completed_items}/{runtime.total_items}"
        if runtime.failed_items:
            text += " · " + t("acct.status.failed_urls", count=runtime.failed_items)
        return text, "completed"
    if runtime.status == "INCOMPLETE":
        return (
            f"Incompleta {runtime.completed_items}/{runtime.total_items}",
            "processing",
        )
    if runtime.retry_items:
        return f"Reintento ({runtime.retry_items})", "retry"
    if runtime.status == "PROCESSING":
        return f"En curso {runtime.completed_items}/{runtime.total_items}", "processing"
    if runtime.status == "FAILED" or (
        runtime.failed_items and not runtime.pending_items
    ):
        return f"Fallida ({runtime.failed_items})", "failed"
    return f"Pendiente ({runtime.pending_items})", "pending"


def center_modal_on_parent(
    modal: tk.Toplevel,
    parent: tk.Tk | tk.Toplevel,
    is_parent_maximized: bool = False,
) -> None:
    from ig_orchestrator.gui.shared.window_position import center_on_monitor

    center_on_monitor(modal, parent)


def bind_escape_close(window: tk.Toplevel, on_close: callable = None) -> None:
    """Bind Escape key to close a modal window.

    Args:
        window: The Toplevel window to bind Escape to
        on_close: Optional callback to execute before closing
    """
    def _on_escape(event):
        if on_close:
            on_close()
        else:
            window.withdraw()
    window.bind("<Escape>", _on_escape)


def classify_log_level(line: str) -> str:
    """Classify a log line as 'warning', 'error', or 'normal'.

    Detects the log level from the format: "| LEVELNAME |"

    Args:
        line: The log line to classify

    Returns:
        'warning', 'error', or 'normal'
    """
    if "| WARNING" in line:
        return "warning"
    if "| ERROR" in line or "| CRITICAL" in line:
        return "error"
    return "normal"


def compute_toolbar_state(
    batch_accounts_count: int,
    is_running: bool,
    batch_ready_for_rename: bool,
    history_readonly: bool,
) -> dict[str, str]:
    """Compute enabled/disabled state for toolbar buttons.

    Pure function for testable button state logic.

    Args:
        batch_accounts_count: Number of accounts in current batch
        is_running: Whether a batch/rename process is currently running
        batch_ready_for_rename: Whether batch is ready for rename (completed successfully)
        history_readonly: Whether viewing a completed batch (read-only)

    Returns:
        Dict with button names and their states ('normal' or 'disabled')
    """
    # If in history mode, everything is disabled except specific buttons
    if history_readonly:
        return {
            "save": "disabled",
            "run": "disabled",
            "pause": "disabled",
            "stop": "disabled",
            "rename": "disabled",
            "rename_manual": "disabled",
            "stories": "normal",
        }

    # During execution
    if is_running:
        return {
            "save": "disabled",
            "run": "disabled",
            "pause": "normal",
            "stop": "normal",
            "rename": "disabled",
            "rename_manual": "disabled",
            "stories": "normal",
        }

    # Has accounts in batch (can save/run)
    has_accounts = batch_accounts_count >= 1
    rename_enabled = batch_ready_for_rename

    return {
        "save": "normal" if has_accounts else "disabled",
        "run": "normal" if has_accounts else "disabled",
        "pause": "disabled",
        "stop": "disabled",
        "rename": "normal" if rename_enabled else "disabled",
        "rename_manual": "normal" if rename_enabled else "disabled",
        "stories": "normal",
    }


__all__ = [
    "_ACCOUNT_PROGRESS_RE",
    "_BATCH_COLUMNS",
    "_CATALOG_COLORS",
    "_BOT_STATUS_RE",
    "_HTTP_STATUS_RE",
    "_ITEM_PROGRESS_RE",
    "_RUN_STOP_RE",
    "_URL_RESULT_RE",
    "_account_display_status",
    "_batch_column_samples",
    "_batch_mode_details",
    "_catalog_entry_colors",
    "_catalog_width_chars",
    "_draft_signature",
    "_generate_default_batch_name",
    "_gui_setting",
    "_half_screen_geometry",
    "_instagram_profile_url",
    "_latest_executed_batch_name",
    "_new_account_rename_parameters",
    "_open_chrome_tab",
    "_open_path_in_explorer",
    "_play_completion_sound",
    "_send_test_telegram",
    "_set_ttk_enabled",
    "_sort_accounts_by_username",
    "_suggest_batch_name",
    "_timestamp_console_text",
    "_username_heading_title",
    "_window_mode_title",
    "batch_username_matches_filter",
    "bind_escape_close",
    "catalog_focus_username",
    "center_modal_on_parent",
    "classify_log_level",
    "compute_toolbar_state",
    "filter_batch_accounts",
    "priority_cell_text",
    "stories_cell_text",
]
