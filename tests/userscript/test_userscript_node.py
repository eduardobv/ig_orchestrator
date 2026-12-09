"""Lanza las pruebas Node del núcleo puro del userscript (se omite si no hay Node)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "userscript" / "tampermonkey-save-url.js"
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node no está instalado")
def test_userscript_syntax() -> None:
    result = subprocess.run([NODE, "--check", str(SCRIPT)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(NODE is None, reason="node no está instalado")
def test_userscript_pure_core() -> None:
    test = ROOT / "userscript" / "tests" / "test_pure_core.js"
    result = subprocess.run([NODE, str(test)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
