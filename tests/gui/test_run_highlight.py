"""feat-gui-32: the account being downloaded is highlighted in the bar colour."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

import pytest

from ig_orchestrator.gui.chrome.statusbar import RUN_HIGHLIGHT_TAG, StatusBarMixin


@pytest.fixture
def tree():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    widget = ttk.Treeview(root, columns=("u",))
    widget.insert("", "end", iid="0", values=("Ana",), tags=("pending",))
    widget.insert("", "end", iid="1", values=("bea",), tags=("completed",))
    yield widget
    root.destroy()


def test_highlight_follows_the_current_account_and_keeps_status_tags(tree) -> None:
    app = SimpleNamespace(tree=tree)
    StatusBarMixin._update_run_highlight(app, "ana", "#2e9e4f")
    assert RUN_HIGHLIGHT_TAG in tree.item("0", "tags") and "pending" in tree.item("0", "tags")
    assert RUN_HIGHLIGHT_TAG not in tree.item("1", "tags")
    assert str(tree.tag_configure(RUN_HIGHLIGHT_TAG, "background")) == "#2e9e4f"

    StatusBarMixin._update_run_highlight(app, "bea", "#9be3ae")  # next account, same colour
    assert RUN_HIGHLIGHT_TAG not in tree.item("0", "tags")
    assert RUN_HIGHLIGHT_TAG in tree.item("1", "tags")
    assert str(tree.tag_configure(RUN_HIGHLIGHT_TAG, "background")) == "#9be3ae"

    StatusBarMixin._update_run_highlight(app, "", None)  # run finished
    assert all(RUN_HIGHLIGHT_TAG not in tree.item(i, "tags") for i in ("0", "1"))
    assert tree.item("1", "tags") == ("completed",)
    assert tree.selection() == ()  # never touches the user's selection
