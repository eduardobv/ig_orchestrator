"""Suite-wide fixtures."""

from __future__ import annotations

import gc
import sys

import pytest


@pytest.fixture(autouse=True)
def _collect_tk_objects_on_main_thread():
    """Free Tk leftovers here: if a server thread of a later test collects them, Tcl aborts the run
    (``Windows fatal exception 0x80000003``)."""

    yield
    if "tkinter" in sys.modules:
        gc.collect()
