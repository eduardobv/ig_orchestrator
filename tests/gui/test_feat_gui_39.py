from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

import pytest

from ig_orchestrator.gui.catalog.panel import CatalogPanelMixin
from ig_orchestrator.gui.shared import easy_mode
from ig_orchestrator.gui.shared.easy_mode import (
    install_easy_mode_hover,
    mark_easy_exempt,
)


@pytest.fixture()
def root():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    yield r
    r.destroy()


def _enter(widget, hover):
    hover._last_motion = easy_mode.time.monotonic()
    hover._on_enter(SimpleNamespace(widget=widget))


def test_hover_invokes_buttons_and_checks_only_when_enabled(root) -> None:
    on = {"v": False}
    hover = install_easy_mode_hover(root, lambda: on["v"])
    clicks = []
    button = ttk.Button(root, command=lambda: clicks.append(1))
    var = tk.BooleanVar(root, value=False)
    check = ttk.Checkbutton(root, variable=var)
    _enter(button, hover)
    _enter(check, hover)
    assert clicks == [] and var.get() is False  # off by default
    on["v"] = True
    _enter(check, hover)
    assert var.get() is True
    _enter(button, hover)
    assert clicks == [1]


def test_hover_ignores_disabled_exempt_and_still_cursor(root) -> None:
    hover = install_easy_mode_hover(root, lambda: True)
    clicks = []
    disabled = ttk.Button(root, command=lambda: clicks.append("d"))
    disabled.state(["disabled"])
    exempt = ttk.Button(root, command=lambda: clicks.append("e"))
    mark_easy_exempt(exempt)
    plain = ttk.Button(root, command=lambda: clicks.append("p"))
    _enter(disabled, hover)
    _enter(exempt, hover)
    hover._last_motion = 0.0  # no recent motion: Enter caused by a modal opening
    hover._on_enter(SimpleNamespace(widget=plain))
    assert clicks == []


def test_hover_ignores_text_entries(root) -> None:
    hover = install_easy_mode_hover(root, lambda: True)
    entry = ttk.Entry(root)
    _enter(entry, hover)
    assert root.focus_get() is not entry


def test_tree_single_click_toggles_container_and_opens_account(root) -> None:
    tree = ttk.Treeview(root)
    tree.insert("", "end", iid="folder:a", text="A")
    tree.insert("folder:a", "end", iid="user:bob", text="bob")
    tree.pack()
    root.update()
    opened = []
    app = SimpleNamespace(
        catalog_tree=tree,
        _easy=True,
        _catalog_easy_on=lambda: app._easy,
        _load_catalog=lambda: None,
        _open_catalog_account=lambda: opened.append(1),
    )
    app._catalog_easy_repeat = lambda key: CatalogPanelMixin._catalog_easy_repeat(app, key)
    app.catalog_tree.identify_row = lambda y: app._row
    tree.identify = lambda *a: "text"
    event = SimpleNamespace(x=5, y=5, state=0)
    app._row = "folder:a"
    CatalogPanelMixin._on_catalog_tree_release(app, event)
    assert bool(tree.item("folder:a", "open")) is True
    app._catalog_easy_last = ("", 0.0)
    CatalogPanelMixin._on_catalog_tree_release(app, event)
    assert bool(tree.item("folder:a", "open")) is False
    app._row = "user:bob"
    CatalogPanelMixin._on_catalog_tree_release(app, event)
    assert opened == [1]
    app._easy = False
    app._catalog_easy_last = ("", 0.0)
    CatalogPanelMixin._on_catalog_tree_release(app, event)
    assert opened == [1]
