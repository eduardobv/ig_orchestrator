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


def build_command(folder: Path, state_file: Path, language: str, database: Path) -> list[str]:
    return [
        sys.executable, "-m", "ig_orchestrator.media_viewer",
        "--folder", str(folder),
        "--state", str(state_file),
        "--language", language,
        "--database", str(database),
    ]


def launch(
    folder: Path, state_file: Path, language: str, log_file: Path, database: Path
) -> subprocess.Popen:
    """Popen the viewer; its output (and any crash) goes to ``log_file``."""

    source_root = str(Path(__file__).resolve().parents[2])
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (source_root, env.get("PYTHONPATH"))))
    env["PYTHONIOENCODING"] = "utf-8"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("w", encoding="utf-8") as log:
        return subprocess.Popen(
            build_command(folder, state_file, language, database),
            stdout=log,
            stderr=subprocess.STDOUT,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
