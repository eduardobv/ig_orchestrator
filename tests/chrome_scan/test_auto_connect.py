"""Chrome opens and connects by itself, and a failed account does not stop the chain (feat-gui-76)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from ig_orchestrator.chrome_scan import launch
from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.chrome_scan.scan_dialog import ChromeScanDialog
from ig_orchestrator.gui.i18n import load_language


def test_link_carries_the_code_in_the_fragment() -> None:
    assert launch.link_url("5000:abc") == "https://www.instagram.com/robots.txt#tm-bridge=5000:abc"


def test_opens_chrome_when_found_and_the_default_browser_otherwise(tmp_path: Path, monkeypatch) -> None:
    exe = tmp_path / "Google" / "Chrome" / "Application" / "chrome.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    monkeypatch.setenv("PROGRAMFILES", str(tmp_path))
    calls: list = []
    monkeypatch.setattr(launch.subprocess, "Popen", lambda args: calls.append(args))
    monkeypatch.setattr(launch.webbrowser, "open_new_tab", lambda url: calls.append(url) or True)

    assert launch.open_scan_tab("5000:abc")
    assert calls == [[str(exe), launch.link_url("5000:abc")]]

    monkeypatch.setattr(launch, "find_chrome", lambda: None)
    assert launch.open_scan_tab("5000:abc")
    assert calls[-1] == launch.link_url("5000:abc")


def test_flags_are_off_until_ticked(tmp_path: Path) -> None:
    init_gui_database(tmp_path / "db.sqlite")
    conn = connect(tmp_path / "db.sqlite")
    assert not launch.load_flag(conn, launch.AUTO_CONNECT_SETTING)
    launch.save_flag(conn, launch.AUTO_CONNECT_SETTING, True)
    assert launch.load_flag(conn, launch.AUTO_CONNECT_SETTING)
    launch.save_flag(conn, launch.AUTO_CONNECT_SETTING, False)
    assert not launch.load_flag(conn, launch.AUTO_CONNECT_SETTING)
    conn.close()


def _flow(skip_failed: bool, aborted: str | None = None):
    """``auto_continue`` up to the creation of the batch, with one account OK and one failed."""

    load_language("es")

    stops: list[str] = []
    console: list[str] = []
    created: list[bool] = []
    rows = [SimpleNamespace(username="ana", status="OK"), SimpleNamespace(username="bea", status="NOT_FOUND")]
    dialog = SimpleNamespace(
        rows=rows,
        run_sent={"ana", "bea"},
        skip_failed_var=SimpleNamespace(get=lambda: skip_failed),
        app=SimpleNamespace(_write_console=console.append),
        auto_stop=lambda key, **_params: stops.append(key),
        target_var=SimpleNamespace(set=lambda _value: None),
        _refresh_target=lambda: None,
        name_var=SimpleNamespace(get=lambda: "batch"),
        create_batch=lambda: created.append(True) and False,
        status=SimpleNamespace(get=lambda: ""),
    )
    ChromeScanDialog.auto_continue(dialog, aborted, 3)
    return stops, console, created


def test_a_failed_account_stops_the_chain_unless_asked_to_go_on() -> None:
    stops, _console, created = _flow(False)
    assert stops == ["chrome.auto_stop_failed"] and not created
    stops, console, created = _flow(True)
    assert created and "@bea (NOT_FOUND)" in console[0]


def test_an_aborted_scan_always_stops() -> None:
    stops, _console, created = _flow(True, aborted="rate_limited")
    assert stops == ["chrome.auto_stop_aborted"] and not created
