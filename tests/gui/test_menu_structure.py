from __future__ import annotations

import pytest

from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.i18n import load_language
from ig_orchestrator.gui.shell.app import InstagramOrchestratorApp
from ig_orchestrator.gui.theme import apply_light_theme
from ig_orchestrator.settings import Settings


def _walk(menu):
    """Yield ``(menu, index, type, label)`` for every entry, descending into cascades."""

    for index in range(menu.index("end") + 1):
        kind = menu.type(index)
        if kind == "tearoff":
            continue
        label = menu.entrycget(index, "label") if kind != "separator" else ""
        yield menu, index, kind, label
        if kind == "cascade":
            yield from _walk(menu.nametowidget(menu.entrycget(index, "menu")))


@pytest.fixture()
def app(tmp_path):
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk display is not available")
    root.withdraw()
    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    connection = connect(db)
    settings = Settings(
        telegram_api_id=1,
        telegram_api_hash="hash",
        telethon_session_name="session",
        telegram_download_bot_username="@bot",
        telegram_desktop_download_folder=tmp_path / "tg",
        working_folder=tmp_path / "work",
        reports_folder=tmp_path / "reports",
        sqlite_db_path=db,
        max_retries=3,
        retry_base_seconds=90,
        retry_max_seconds=900,
        download_wait_timeout_seconds=300,
        download_stable_seconds=10,
    )
    load_language("es")
    apply_light_theme(root)
    try:
        yield InstagramOrchestratorApp(
            root, connection=connection, settings=settings, batch_json_path=tmp_path / "b.json"
        )
    finally:
        connection.close()
        root.destroy()


def test_menubar_is_grouped(app) -> None:
    menubar = app.root.nametowidget(app.root.cget("menu"))
    tops = {
        menubar.entrycget(i, "label"): menubar.nametowidget(menubar.entrycget(i, "menu"))
        for i in range(menubar.index("end") + 1)
        if menubar.type(i) == "cascade"
    }
    assert list(tops) == [
        "Archivo", "Edición", "Ver", "Lote", "Catálogo", "Escaneo", "Biblioteca",
        "Configuración", "Ayuda",
    ]
    for name, menu in tops.items():
        direct = [e for e in _walk(menu) if e[0] is menu and e[2] != "separator"]
        assert len(direct) <= 9, f"{name} is overloaded: {len(direct)} direct entries"
        for _menu, _i, kind, label in _walk(menu):
            assert kind == "separator" or label, f"empty label in {name}"


def test_batch_context_menu_entries_resolve(app) -> None:
    assert app._batch_menu_entries
    for key, (menu, index) in app._batch_menu_entries.items():
        assert menu.type(index) == "command", key
        menu.entryconfigure(index, state="disabled")  # must not raise
    top = [e for e in _walk(app.batch_menu) if e[0] is app.batch_menu and e[2] != "separator"]
    assert len(top) <= 10


def test_catalog_context_menu_move_label_updates(app) -> None:
    top = [e for e in _walk(app.catalog_menu) if e[0] is app.catalog_menu and e[2] != "separator"]
    assert len(top) <= 10
    app._update_catalog_menu_labels()
    menu, index = app._catalog_move_menu_entry
    assert menu.type(index) == "command"


def test_media_viewer_in_the_context_menus(app) -> None:
    """feat-gui-74: account of the batch and account of the catalog, both inside «Carpeta»."""

    for key in ("viewer_downloads", "viewer_library"):
        menu, index = app._batch_menu_entries[key]
        assert menu is not app.batch_menu
        assert "visor" in menu.entrycget(index, "label")
    labels = [e[3] for e in _walk(app.catalog_menu)]
    assert [label for label in labels if "visor" in label] == [
        "Ver en el visor: biblioteca", "Ver en el visor: descargas"]
