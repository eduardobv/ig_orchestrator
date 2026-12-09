from __future__ import annotations

import inspect
from types import SimpleNamespace

import pytest

from ig_orchestrator.gui.batch_accounts.panel import BatchAccountsPanelMixin
from ig_orchestrator.gui.editor import panel as editor_panel
from ig_orchestrator.gui.i18n import load_language
from ig_orchestrator.gui.log_window import LogWindow


class _Var:
    def __init__(self) -> None:
        self.value = ""

    def set(self, value: str) -> None:
        self.value = value

    def get(self) -> str:
        return self.value


def test_batch_urls_label_sums_urls_of_all_accounts() -> None:
    load_language("es")
    app = SimpleNamespace(
        accounts=[
            SimpleNamespace(urls=["u1", " ", "u2"]),
            SimpleNamespace(urls=["u3"]),
            SimpleNamespace(urls=[]),
        ],
        tree=None,
        batch_filter_var=_Var(),
        batch_count_var=_Var(),
        batch_urls_var=_Var(),
        _update_batch_eta=lambda: None,
    )
    BatchAccountsPanelMixin._update_batch_count(app)
    assert app.batch_urls_var.value == "URLs: 3"
    assert app.batch_count_var.value == "Cuentas: 3"


def test_normalize_button_is_packed_above_clear_editor() -> None:
    source = inspect.getsource(editor_panel)
    pack = source.index("self.normalize_button.pack(")
    eraser = source.index('self.icons.get("eraser")')
    assert pack < eraser


def test_run_status_window_shows_all_buttons_at_first_open() -> None:
    tk = pytest.importorskip("tkinter")
    ttk = pytest.importorskip("tkinter.ttk")
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk display is not available")
    root.withdraw()
    try:
        load_language("es")
        log = LogWindow(root)
        log.toggle()
        window = log._window
        window.update()
        assert window.winfo_width() >= 900 and window.winfo_height() >= 560
        buttons = []
        stack = [window]
        while stack:
            widget = stack.pop()
            stack.extend(widget.winfo_children())
            if isinstance(widget, ttk.Button):
                buttons.append(widget)
        assert len(buttons) == 4
        for button in buttons:
            assert button.winfo_ismapped()
            assert button.winfo_rooty() + button.winfo_height() <= window.winfo_rooty() + window.winfo_height()
    finally:
        root.destroy()
