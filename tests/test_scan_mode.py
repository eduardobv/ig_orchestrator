"""«Scan mode» (feat-gui-52): prepared accounts and the automatic switch-off rules (no real Tk window)."""

from __future__ import annotations


from ig_orchestrator.gui.chrome_scan import scan_mode
from ig_orchestrator.gui.chrome_scan.scan_mode import PreparedAccounts, ScanModeMixin


def test_prepared_accounts_accumulate_without_duplicates() -> None:
    prepared = PreparedAccounts()
    assert prepared.add_many(["Alice", "bob"]) == 2
    assert prepared.add_many(["alice", "carol"]) == 1
    assert prepared.usernames() == ["Alice", "bob", "carol"]
    assert "ALICE" in prepared and "zed" not in prepared
    assert prepared.discard("BOB") and not prepared.discard("bob")
    prepared.clear()
    assert len(prepared) == 0


class _Var:
    def __init__(self, value=False) -> None:
        self.value = value

    def get(self):
        return self.value

    def set(self, value) -> None:
        self.value = value


class _Fake(ScanModeMixin):
    def __init__(self) -> None:
        self.scan_prepared = PreparedAccounts()
        self._scan_mode_batch_ids: set[int] = set()
        self.scan_mode_var = _Var(True)
        self.scan_mode_text_var = _Var("")
        self.root = None
        self.refreshed = 0
        self.console: list[str] = []
        self.selected: list[str] = []

    def _refresh_catalog(self) -> None:
        self.refreshed += 1

    def _write_console(self, text: str) -> None:
        self.console.append(text)

    def _selected_catalog_usernames(self) -> list[str]:
        return self.selected

    def _scan_mode_paint(self) -> None:
        pass


def test_capture_adds_selection_and_ignores_when_off() -> None:
    app = _Fake()
    app.selected = ["a", "b"]
    app._scan_mode_capture(None)
    app.selected = ["c"]
    app._scan_mode_capture(None)
    assert app.scan_prepared.usernames() == ["a", "b", "c"]
    app.scan_mode_var.set(False)
    app.selected = ["d"]
    app._scan_mode_capture(None)
    assert "d" not in app.scan_prepared


def test_loading_another_batch_switches_off_and_warns(monkeypatch) -> None:
    shown: list[str] = []
    monkeypatch.setattr(scan_mode.messagebox, "showinfo", lambda *a, **k: shown.append(a[1]))
    app = _Fake()
    app.scan_prepared.add_many(["a", "b"])
    app._scan_mode_on_batch_loaded(7)
    assert shown and not app.scan_mode_var.get() and len(app.scan_prepared) == 0


def test_batch_created_by_the_scan_keeps_mode_until_it_finishes(monkeypatch) -> None:
    monkeypatch.setattr(scan_mode.messagebox, "showinfo", lambda *a, **k: None)
    app = _Fake()
    app.scan_prepared.add_many(["a"])
    app._scan_mode_register_batch(5)
    app._scan_mode_on_batch_loaded(5)
    assert app.scan_mode_var.get() and len(app.scan_prepared) == 1
    app._scan_mode_on_run_finished(5, completed=False)  # cancelled / paused: keeps it
    assert app.scan_mode_var.get()
    app._scan_mode_on_run_finished(9, completed=True)  # another batch: keeps it
    assert app.scan_mode_var.get()
    app._scan_mode_on_run_finished(5, completed=True)
    assert not app.scan_mode_var.get() and len(app.scan_prepared) == 0 and app.console


def test_untick_asks_before_discarding(monkeypatch) -> None:
    app = _Fake()
    app.scan_prepared.add_many(["a"])
    app.scan_mode_var.set(False)  # the user unticked it
    monkeypatch.setattr(scan_mode.messagebox, "askyesno", lambda *a, **k: False)
    app._on_scan_mode_toggled()
    assert app.scan_mode_var.get() and len(app.scan_prepared) == 1  # kept, ticked again
    app.scan_mode_var.set(False)
    monkeypatch.setattr(scan_mode.messagebox, "askyesno", lambda *a, **k: True)
    app._on_scan_mode_toggled()
    assert not app.scan_mode_var.get() and len(app.scan_prepared) == 0


def test_catalog_menu_adds_and_removes_prepared_accounts() -> None:
    app = _Fake()
    app.scan_mode_var.set(True)
    app._scan_mode_paint = lambda: None
    app._scan_mode_update_label = lambda: None
    app.selected = ["Alice", "bob"]
    app._scan_mode_menu_add()
    assert app.scan_prepared.usernames() == ["Alice", "bob"]
    app.selected = ["alice"]
    app._scan_mode_menu_remove()
    assert app.scan_prepared.usernames() == ["bob"]
    assert app.refreshed == 1
