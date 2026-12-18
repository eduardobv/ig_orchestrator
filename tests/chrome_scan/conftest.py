"""Shared fixtures of tests/chrome_scan."""

from __future__ import annotations

import tkinter as tk

import pytest


@pytest.fixture(scope="session")
def tk_root():  # one root per process: creating several Tk roots (one per module) is flaky on Windows
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk is not available")
    root.withdraw()
    yield root
    root.destroy()
