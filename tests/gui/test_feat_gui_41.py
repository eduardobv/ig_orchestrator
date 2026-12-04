"""feat-gui-41: repeated accounts are merged on add; username boxes reject links."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import pytest

from ig_orchestrator.gui.app import InstagramOrchestratorApp
from ig_orchestrator.gui.batch_draft import AccountDraft
from ig_orchestrator.gui.draft.merge import find_account_index, merge_account_drafts, preview_merge
from ig_orchestrator.gui.editor import panel as editor_panel
from ig_orchestrator.gui.shared import username_entry

URL_A = "https://www.instagram.com/p/AAA/"
URL_B = "https://www.instagram.com/reel/BBB/"


def test_find_account_index_ignores_case_at_and_the_edited_row() -> None:
    accounts = [AccountDraft(username="Alpha"), AccountDraft(username="beta")]

    assert find_account_index(accounts, " @alpha ") == 0
    assert find_account_index(accounts, "alpha", exclude=0) is None
    assert find_account_index(accounts, "gamma") is None


def test_merge_adds_urls_once_and_stories() -> None:
    existing = AccountDraft(username="alpha", urls=[URL_A], start_now_date="2026-01-01")
    incoming = AccountDraft(
        username="ALPHA", urls=[URL_A + "?igsh=1", URL_B], download_stories=True, priority=1
    )

    merged = merge_account_drafts(existing, incoming)
    preview = preview_merge(existing, incoming)

    assert merged.username == "alpha"
    assert merged.urls == [URL_A, URL_B]
    assert merged.download_stories is True
    assert merged.priority == 1
    assert merged.start_now_date == "2026-01-01"
    assert (preview.existing_urls, preview.added_urls, preview.repeated_urls) == (1, 1, 1)
    assert preview.adds_stories is True


def test_merge_takes_catalog_data_only_when_the_row_has_none() -> None:
    incoming = AccountDraft(
        username="alpha", is_new_account=True, owner_id="111111", destination_path="x"
    )

    adopted = merge_account_drafts(AccountDraft(username="alpha"), incoming)
    kept = merge_account_drafts(
        AccountDraft(username="alpha", is_renew=True, start_init_date="2025-05-05"), incoming
    )

    assert (adopted.is_new_account, adopted.owner_id) == (True, "111111")
    assert (kept.is_new_account, kept.is_renew, kept.start_init_date) == (False, True, "2025-05-05")


class _Var:
    def __init__(self, value=None) -> None:
        self.value = value

    def get(self):
        return self.value

    def set(self, value) -> None:
        self.value = value


def _app(monkeypatch, accounts, incoming, *, answer: bool, selected: int | None = None):
    app = object.__new__(InstagramOrchestratorApp)
    app.accounts = list(accounts)
    app.selected_index = selected
    app.connection = None
    app.batch_name_var = _Var("batch")
    app.default_date_var = _Var("2026-01-01")
    app.username_var = _Var(incoming.username)
    app._history_guard = lambda _action: False
    app._editor_account = lambda: incoming
    app._block_private_urls = lambda _account: False
    app._resolve_editor_alias = lambda username: username
    app._confirm_if_deleted = lambda _username: True
    app._editor_quarantine_block = lambda _account: False
    for name in ("_refresh_table", "_refresh_catalog", "_update_batch_context", "_clear_editor"):
        setattr(app, name, lambda: None)
    app._reveal_batch_row = lambda _index: None
    asked: list[str] = []

    def ask(_title, text):
        asked.append(text)
        return answer

    monkeypatch.setattr(editor_panel.messagebox, "askyesno", ask)
    monkeypatch.setattr(editor_panel, "save_catalog_metadata_to_history", lambda *_: None)
    return app, asked


@pytest.mark.parametrize(("answer", "urls"), [(True, [URL_A, URL_B]), (False, [URL_A])])
def test_adding_a_repeated_account_asks_and_never_duplicates(monkeypatch, answer, urls) -> None:
    app, asked = _app(
        monkeypatch,
        [AccountDraft(username="alpha", urls=[URL_A])],
        AccountDraft(username="Alpha", urls=[URL_B]),
        answer=answer,
    )

    app._upsert_account()

    assert len(asked) == 1
    assert [account.username for account in app.accounts] == ["alpha"]
    assert app.accounts[0].urls == urls


def test_renaming_a_row_into_another_account_merges_both(monkeypatch) -> None:
    app, _asked = _app(
        monkeypatch,
        [AccountDraft(username="alpha", urls=[URL_A]), AccountDraft(username="beta", urls=[URL_B])],
        AccountDraft(username="alpha", urls=[URL_B]),
        answer=True,
        selected=1,
    )

    app._upsert_account()

    assert [account.username for account in app.accounts] == ["alpha"]
    assert app.accounts[0].urls == [URL_A, URL_B]


def test_updating_the_selected_row_does_not_ask(monkeypatch) -> None:
    app, asked = _app(
        monkeypatch,
        [AccountDraft(username="alpha", urls=[URL_A])],
        AccountDraft(username="alpha", urls=[URL_B]),
        answer=False,
        selected=0,
    )

    app._upsert_account()

    assert asked == []
    assert app.accounts[0].urls == [URL_B]


@pytest.mark.parametrize("value", ["", "a", "@best.slips", "A_b.9", "x" * 30])
def test_username_input_allows_usernames(value) -> None:
    assert username_entry.is_allowed_username_input(value)


@pytest.mark.parametrize(
    "value", [URL_A, "www.instagram.com/alpha", "al pha", "a-b", "ñ", "x" * 31, "a@b"]
)
def test_username_input_rejects_links_and_other_characters(value) -> None:
    assert not username_entry.is_allowed_username_input(value)


def test_username_boxes_reject_a_pasted_link_and_clean_spaces(monkeypatch) -> None:
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk is not available")
    root.withdraw()
    warned: list[str] = []
    monkeypatch.setattr(username_entry, "warn_invalid_username", lambda _p, v: warned.append(v))
    try:
        for factory in (ttk.Entry, ttk.Combobox):
            variable = tk.StringVar(root)
            widget = factory(root, textvariable=variable)
            username_entry.attach_username_validation(widget, variable)

            widget.insert(0, URL_A)
            root.update()
            assert variable.get() == ""

            widget.insert(0, "  alpha\n")
            root.update()
            assert variable.get() == "alpha"

            widget.insert("end", "/")
            widget.insert("end", "_1")
            assert variable.get() == "alpha_1"

            variable.set("legacy name")  # programmatic values are not intercepted
            widget.delete(0, 1)
            assert variable.get() == "egacy name"
    finally:
        root.destroy()
    assert warned == [URL_A, URL_A]


def test_pasting_a_link_with_the_button_changes_nothing(monkeypatch) -> None:
    app = object.__new__(InstagramOrchestratorApp)
    app.username_var = _Var("keep")
    app.root = type("Root", (), {"clipboard_get": staticmethod(lambda: URL_A)})()
    warned: list[str] = []
    monkeypatch.setattr(editor_panel, "warn_invalid_username", lambda _p, v: warned.append(v))

    assert app._paste_username() is False
    assert app.username_var.value == "keep"
    assert warned == [URL_A]
