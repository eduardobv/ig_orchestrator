"""Open Chrome so the script connects to the bridge by itself (feat-gui-76). No Tk.

The link code travels in the URL fragment, which is never sent to Instagram; script >= 3.12.0
reads it, removes it from the address and connects.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import webbrowser
from pathlib import Path
from sqlite3 import Connection, Error

AUTO_CONNECT_SETTING = "chrome.auto_connect"
SKIP_FAILED_SETTING = "chrome.auto_skip_failed"
# A light Instagram page: no feed to load, and the script runs on it.
LINK_PAGE = "https://www.instagram.com/robots.txt"
CONNECT_WAIT_SECONDS = 60


def link_url(code: str) -> str:
    return f"{LINK_PAGE}#tm-bridge={code}"


def load_flag(connection: Connection, key: str) -> bool:
    try:
        row = connection.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    except Error:
        return False
    return row is not None and str(row[0]).strip().lower() in {"1", "true"}


def save_flag(connection: Connection, key: str, value: bool) -> None:
    connection.execute(
        "INSERT INTO app_settings (key, value, value_type, updated_at) VALUES (?, ?, 'BOOLEAN', datetime('now'))"
        " ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (key, "1" if value else "0"),
    )
    connection.commit()


def find_chrome() -> str | None:
    """Path of ``chrome.exe``; Windows does not put it on the PATH."""

    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(variable)
        if base:
            candidate = Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"
            if candidate.is_file():
                return str(candidate)
    return shutil.which("chrome") or shutil.which("google-chrome")


def open_scan_tab(code: str) -> bool:
    """Open the link in Chrome (in its default browser when Chrome is not found)."""

    url = link_url(code)
    chrome = find_chrome()
    try:
        if chrome is None:
            return webbrowser.open_new_tab(url)
        subprocess.Popen([chrome, url])
    except (OSError, webbrowser.Error):
        return False
    return True
