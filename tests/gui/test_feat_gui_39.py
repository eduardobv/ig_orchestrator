from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

import pytest

from ig_orchestrator.gui.catalog.panel import CatalogPanelMixin
from ig_orchestrator.gui.shared import easy_mode
from ig_orchestrator.gui.shared.easy_mode import (
    install_easy_mode_hover,
    parse_easy_keys,
    serialize_easy_keys,
    tag_easy,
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
    hover = install_easy_mode_hover(root, lambda: on["v"], lambda: {"b", "c"})
    clicks = []
    button = ttk.Button(root, command=lambda: clicks.append(1))
    var = tk.BooleanVar(root, value=False)
    check = tag_easy(ttk.Checkbutton(root, variable=var), "c")
    tag_easy(button, "b")
    _enter(button, hover)
    _enter(check, hover)
    assert clicks == [] and var.get() is False  # off by default
    on["v"] = True
    _enter(check, hover)
    assert var.get() is True
    _enter(button, hover)
    assert clicks == [1]


def test_hover_ignores_disabled_exempt_and_still_cursor(root) -> None:
    hover = install_easy_mode_hover(root, lambda: True, lambda: {"d", "p"})
    clicks = []
    disabled = ttk.Button(root, command=lambda: clicks.append("d"))
    disabled.state(["disabled"])
    exempt = ttk.Button(root, command=lambda: clicks.append("e"))
    tag_easy(disabled, "d")
    tag_easy(exempt, "not_enabled")
    plain = tag_easy(ttk.Button(root, command=lambda: clicks.append("p")), "p")
    _enter(disabled, hover)
    _enter(exempt, hover)
    hover._last_motion = 0.0  # no recent motion: Enter caused by a modal opening
    hover._on_enter(SimpleNamespace(widget=plain))
    assert clicks == []


def test_hover_ignores_text_entries(root) -> None:
    hover = install_easy_mode_hover(root, lambda: True, lambda: set())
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


def test_untagged_widgets_never_react(root) -> None:
    hover = install_easy_mode_hover(root, lambda: True, lambda: {"b"})
    clicks = []
    other = ttk.Button(root, command=lambda: clicks.append(1))
    _enter(other, hover)
    assert clicks == []


def test_parse_and_serialize_easy_keys() -> None:
    assert parse_easy_keys("") == {"paste_add", "add_update", "stories"}
    assert parse_easy_keys(None) == {"paste_add", "add_update", "stories"}
    assert parse_easy_keys("-") == frozenset()
    assert parse_easy_keys("paste,bogus,priority") == {"paste", "priority"}
    assert serialize_easy_keys({"priority", "paste"}) == "paste,priority"
    assert serialize_easy_keys(set()) == "-"
    assert parse_easy_keys(serialize_easy_keys(set())) == frozenset()


def test_easy_locale_keys_exist_in_real_locales() -> None:
    from ig_orchestrator.gui.i18n import load_language, t
    from ig_orchestrator.gui.shared.easy_mode import EASY_ITEMS

    for lang in ("es", "en"):
        load_language(lang)
        for key, _kind, _on in EASY_ITEMS:
            assert t(f"easy.item.{key}") != f"easy.item.{key}"
        assert t("label.easy_mode") != "label.easy_mode"
        assert t("settings.tabs.easy") != "settings.tabs.easy"
    load_language("es")
