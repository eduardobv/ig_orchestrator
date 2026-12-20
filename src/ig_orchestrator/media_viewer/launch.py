"""Start the viewer in its own process (used by the Tk GUI; no Qt import here)."""

from __future__ import annotations

import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

REQUIRED_MODULES = ("PySide6", "PIL", "watchdog")
INSTALL_HINT = "pip install -r requirements-viewer.txt"


def missing_dependencies() -> list[str]:
    return [name for name in REQUIRED_MODULES if find_spec(name) is None]


def request_folder(requests: Path, folder: Path | None) -> None:
    """Ask the viewer that is already open to come to the front, on ``folder`` if given."""

    if sys.platform == "win32":  # or Windows only lets it blink in the taskbar
        import ctypes

        ctypes.windll.user32.AllowSetForegroundWindow(-1)
    partial = requests.with_suffix(".tmp")
    partial.write_text(str(folder or ""), encoding="utf-8")
    os.replace(partial, requests)


def build_command(folder: Path, state_file: Path, language: str, database: Path,
                  open_folder: Path | None = None, requests: Path | None = None) -> list[str]:
    command = [
        sys.executable, "-m", "ig_orchestrator.media_viewer",
        "--folder", str(folder),
        "--state", str(state_file),
        "--language", language,
        "--database", str(database),
    ]
    if open_folder:
        command += ["--open", str(open_folder)]
    if requests:
        command += ["--requests", str(requests)]
    return command


def launch(
    folder: Path, state_file: Path, language: str, log_file: Path, database: Path,
    open_folder: Path | None = None, requests: Path | None = None,
) -> subprocess.Popen:
    """Popen the viewer; its output (and any crash) goes to ``log_file``."""

    source_root = str(Path(__file__).resolve().parents[2])
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (source_root, env.get("PYTHONPATH"))))
    env["PYTHONIOENCODING"] = "utf-8"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("w", encoding="utf-8") as log:
        return subprocess.Popen(
            build_command(folder, state_file, language, database, open_folder, requests),
            stdout=log,
            stderr=subprocess.STDOUT,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
