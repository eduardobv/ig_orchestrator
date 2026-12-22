"""feat-uc2-45: rename single files with preview, journal and undo. Fake trees in ``tmp_path``."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from ig_orchestrator.db.connection import connect
from ig_orchestrator.db.gui_migrations import init_gui_database
from ig_orchestrator.media_viewer import file_ops as ops
from ig_orchestrator.media_viewer.library_trash import LibraryTrash

ID = "3701122334455660001"
NAME = f"{ID}.jpg"
LIBRARY_NAME = f"2026-01-02 10.00.00 {ID}_555.jpg"
JPEG, WEBP = b"\xff\xd8\xff\xe0 jpeg", b"RIFF\x00\x00\x00\x00WEBPVP8 "


def _file(path: Path, data: bytes = JPEG, old: bool = True) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    if old:
        stamp = time.time() - 3600
        os.utime(path, (stamp, stamp))
    return path


def _renamer(tmp_path, running=lambda: False) -> ops.FileRenamer:
    return ops.FileRenamer(tmp_path / "TD", tmp_path / ops.DOWNLOADS_JOURNAL, running=running)


def test_rename_writes_the_journal_and_undo_gives_the_name_back(tmp_path) -> None:
    renamer = _renamer(tmp_path)
    source = _file(renamer.root / "ana" / "foto.webp", WEBP)
    plan = renamer.plan(source, "foto.jpeg")
    assert plan.can_run and plan.warnings == (ops.CONTENT,) and plan.content == "webp"

    done = renamer.execute(plan)
    assert done.target.read_bytes() == WEBP and not source.exists()
    manifest = json.loads((renamer.journal / done.operation / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["items"] == [{"from": "ana/foto.webp", "to": "ana/foto.jpeg"}]

    renamer.undo(done.operation)
    assert source.exists() and not done.target.exists()
    with pytest.raises(ops.RenameError) as error:
        renamer.undo(done.operation)
    assert error.value.code == ops.GONE


def test_downloads_never_overwrite_nor_add_a_suffix(tmp_path) -> None:
    renamer = _renamer(tmp_path)
    source = _file(renamer.root / "ana" / "a.jpg")
    _file(renamer.root / "ana" / "b.jpg", b"other")
    plan = renamer.plan(source, "b.jpg")
    assert plan.problems == (ops.EXISTS,)
    with pytest.raises(ops.RenameError):
        renamer.execute(plan)
    assert (renamer.root / "ana" / "b.jpg").read_bytes() == b"other"


def test_change_of_case_only(tmp_path) -> None:
    renamer = _renamer(tmp_path)
    source = _file(renamer.root / "ana" / "Foto.JPG")
    plan = renamer.plan(source, "foto.jpg")
    assert plan.can_run
    renamer.execute(plan)
    assert [p.name for p in (renamer.root / "ana").iterdir()] == ["foto.jpg"]


@pytest.mark.parametrize("old, new, expected", [
    (NAME, "playa.jpg", {ops.UNGATED, ops.MEDIA_ID}),
    (f"{ID}.webp", f"{ID}.jpeg", set()),  # held before and after
    (f"{ID}.webp", "x.webp", {ops.UNGATED, ops.MEDIA_ID}),
    (NAME, f"{ID}.png", {ops.NOT_RENAMER, ops.CONTENT}),
    ("playa.jpg", NAME, {ops.GATED}),
])
def test_download_warnings(tmp_path, old, new, expected) -> None:
    renamer = _renamer(tmp_path)
    source = _file(renamer.root / "ana" / old, WEBP if old.endswith("webp") else JPEG)
    found = set(renamer.plan(source, new).warnings) - ({ops.CONTENT} if old.endswith("webp") else set())
    assert found == expected


@pytest.mark.parametrize("name, code", [
    ("", ops.INVALID), ("a/b.jpg", ops.INVALID), ("con.jpg", ops.INVALID), (NAME, ops.NO_CHANGE)])
def test_bad_names(tmp_path, name, code) -> None:
    renamer = _renamer(tmp_path)
    assert renamer.plan(_file(renamer.root / "ana" / NAME), name).problems == (code,)


def test_guards(tmp_path) -> None:
    running = [False]
    renamer = _renamer(tmp_path, lambda: running[0])
    fresh = _file(renamer.root / "ana" / "nuevo.jpg", old=False)
    partial = _file(renamer.root / "ana" / "video.part")
    loose = _file(renamer.root / "suelto.jpg")
    inside = _file(renamer.root / "ana" / "dentro.jpg")
    assert renamer.plan(fresh, "x.jpg").problems == (ops.WRITING,)
    assert renamer.plan(partial, "x.mp4").problems == (ops.WRITING,)
    assert renamer.plan(_file(tmp_path / "fuera.jpg"), "x.jpg").problems == (ops.OUTSIDE,)
    assert renamer.plan(renamer.root / "ana", "x").problems == (ops.FOLDER,)
    assert renamer.plan(renamer.root / "no.jpg", "x.jpg").problems == (ops.MISSING,)
    plan = renamer.plan(loose, "x.jpg")
    running[0] = True  # a run starts after the preview: checked again
    with pytest.raises(ops.RenameError) as error:
        renamer.execute(plan)
    assert error.value.code == ops.PROTECTED and loose.exists()
    assert renamer.plan(inside, "x.jpg").can_run


def test_library_account_files_only_with_suffix_and_warnings(tmp_path) -> None:
    root = tmp_path / "Library"
    source = _file(root / "00.MODELS" / "ana" / "suelta.jpg")
    taken = _file(root / "00.MODELS" / "ana" / LIBRARY_NAME, b"other")
    database = tmp_path / "gui.sqlite"
    init_gui_database(database)
    connection = connect(database)
    try:
        connection.execute(
            "INSERT INTO catalog_accounts (username, rel_path, status_id, created_at, updated_at)"
            " VALUES ('ana', '00.MODELS\\ana', 1, '', '')")
        trash = LibraryTrash(root, connection)
        trash.load_accounts()
        renamer = ops.FileRenamer(root, root / ops.LIBRARY_JOURNAL, account_of=trash.account_of)

        plan = renamer.plan(source, LIBRARY_NAME)
        assert plan.can_run and plan.target.name == LIBRARY_NAME.replace(".jpg", " (1).jpg")
        assert plan.warnings == (ops.SUFFIXED,) and plan.account_id == 1
        renamer.execute(plan)
        assert taken.read_bytes() == b"other" and plan.target.exists()

        assert set(renamer.plan(taken, "x.jpg").warnings) == {ops.NOT_LIBRARY, ops.MEDIA_ID}
        outside = _file(root / "00.MODELS" / "contenedora.jpg")
        assert renamer.plan(outside, "y.jpg").problems == (ops.OUTSIDE,)
    finally:
        connection.close()


def test_window_renames_from_the_menu_and_undoes(tmp_path, monkeypatch) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PIL import Image
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.ui import window as module
    from ig_orchestrator.media_viewer.ui.rename_dialog import RenameDialog

    texts.load("es")
    application = QApplication.instance() or QApplication([])
    root = tmp_path / "Telegram_Desktop"
    root.mkdir()
    Image.new("RGB", (40, 80), "red").save(root / f"{ID}.jpg")
    stamp = time.time() - 3600
    os.utime(root / f"{ID}.jpg", (stamp, stamp))

    def accept(name, initial, plan, select_extension, parent):
        dialog = RenameDialog(name, initial, plan, select_extension, parent)
        assert dialog.run.isEnabled() and "→" in dialog.preview.text()
        return dialog.plan

    monkeypatch.setattr(module, "ask_rename", accept)
    window = module.ViewerWindow(root, tmp_path / "ui.ini")

    def wait(condition) -> None:
        deadline = time.monotonic() + 10
        while not condition():
            application.processEvents()
            assert time.monotonic() < deadline, "timeout"
            time.sleep(0.01)

    try:
        wait(lambda: len(window.model.rows) == 1)
        window.current_view().setCurrentIndex(window.model.index(0, 0))
        assert window.rename_button.isEnabled()
        menu = window.file_menu(window.selected())
        extensions = next(a.menu() for a in menu.actions() if a.menu() and a.text() == "Cambiar extensión")
        next(a for a in extensions.actions() if a.text() == ".jpeg").trigger()
        assert (root / f"{ID}.jpeg").exists()
        assert [e.name for e in window.model.rows] == [f"{ID}.jpeg"]
        assert [e.name for e in window.selected()] == [f"{ID}.jpeg"]
        window.undo()
        assert (root / f"{ID}.jpg").exists()
        assert [e.name for e in window.model.rows] == [f"{ID}.jpg"]
    finally:
        window.close()


# -- several files by a pattern (feat-uc2-46) ---------------------------------
@pytest.mark.parametrize("pattern, extension, expected", [
    ("{nombre}", "", (NAME, "")),
    ("{name}_{nnn}", ".jpeg", (f"{ID}_007.jpeg", "")),
    ("x {id} {n}", "", (f"x {ID} 7.jpg", "")),
    ("{fecha}", "", ("", ops.PATTERN)),
    ("{n}", "j/p", ("", ops.PATTERN)),
    ("  ", "", ("", ops.INVALID)),
])
def test_pattern(pattern, extension, expected) -> None:
    assert ops.pattern_name(Path(NAME), pattern, extension, 7) == expected
    assert ops.pattern_name(Path("sin.jpg"), "{id}", "", 1) == ("", ops.NO_ID)


def test_batch_downloads_leaves_out_clashes_and_undoes_together(tmp_path) -> None:
    renamer = _renamer(tmp_path)
    folder = renamer.root / "ana"
    a, b, c = (_file(folder / f"{n}.webp", WEBP) for n in "abc")
    _file(folder / "f2.webp", b"other")
    plans = renamer.plan_batch([a, b, c], "f{n}")
    assert [p.problems for p in plans] == [(), (ops.EXISTS,), ()]
    assert all(p.problems == (ops.EXISTS,) for p in renamer.plan_batch([a, c], "igual")[1:])

    batch = renamer.execute_batch([p for p in plans if p.can_run])
    assert sorted(p.name for p in folder.iterdir()) == ["b.webp", "f1.webp", "f2.webp", "f3.webp"]
    assert (folder / "f2.webp").read_bytes() == b"other" and not batch.failed

    _file(a)  # the old name of the first one is taken again: that one waits
    undone = renamer.undo_batch(batch.operation)
    assert [p.target.name for p in undone.done] == ["c.webp"] and undone.left == 1
    assert undone.failed == (("f1.webp", ops.EXISTS),)
    a.unlink()
    assert renamer.undo_batch(batch.operation).left == 0
    assert a.read_bytes() == WEBP
    with pytest.raises(ops.RenameError):
        renamer.undo_batch(batch.operation)


def test_batch_checks_again_before_each_file(tmp_path) -> None:
    renamer = _renamer(tmp_path)
    folder = renamer.root / "ana"
    a, b = _file(folder / "a.jpg"), _file(folder / "b.jpg")
    plans = renamer.plan_batch([a, b], "x{n}")
    _file(folder / "x2.jpg", b"new")  # appears after the preview
    batch = renamer.execute_batch(plans)
    assert [p.target.name for p in batch.done] == ["x1.jpg"] and batch.failed == (("b.jpg", ops.EXISTS),)
    assert b.exists()
    assert renamer.execute_batch(plans).operation == ""  # nothing left to do


def test_batch_library_adds_suffixes(tmp_path) -> None:
    root = tmp_path / "Library"
    a, b = _file(root / "ana" / "a.jpg"), _file(root / "ana" / "b.jpg")
    renamer = ops.FileRenamer(root, root / ops.LIBRARY_JOURNAL, account_of=lambda p: (1, "ana", root / "ana"))
    plans = renamer.plan_batch([a, b], "igual")
    assert [p.target.name for p in plans] == ["igual.jpg", "igual (1).jpg"]
    assert plans[1].warnings == (ops.SUFFIXED,)


def test_window_renames_a_selection_and_undoes(tmp_path, monkeypatch) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.ui import window as module
    from ig_orchestrator.media_viewer.ui.rename_many_dialog import RenameManyDialog

    texts.load("es")
    application = QApplication.instance() or QApplication([])
    root = tmp_path / "Telegram_Desktop"
    for name in ("a.webp", "b.webp"):
        _file(root / name, WEBP)

    def accept(count, plan, extension, focus_extension, parent):
        dialog = RenameManyDialog(count, plan, extension, focus_extension, parent)
        assert dialog.run.isEnabled() and dialog.table.rowCount() == 2
        dialog.pattern.setText("foto_{nn}")
        assert not dialog.run.isEnabled()  # until the preview is worked out again
        dialog.refresh()
        assert "WEBP" in dialog.table.item(0, 2).text() and "2 ficheros" in dialog.notes.text()
        return dialog.plans

    monkeypatch.setattr(module, "ask_rename_many", accept)
    window = module.ViewerWindow(root, tmp_path / "ui.ini")
    try:
        deadline = time.monotonic() + 10
        while len(window.model.rows) != 2:
            application.processEvents()
            assert time.monotonic() < deadline, "timeout"
            time.sleep(0.01)
        window._select_keys({e.key for e in window.model.rows})
        assert window.rename_button.isEnabled()
        menu = window.file_menu(window.selected())
        assert "Renombrar… (2)\tF2" in [a.text() for a in menu.actions()]
        extensions = next(a.menu() for a in menu.actions() if a.text() == "Cambiar extensión")
        next(a for a in extensions.actions() if a.text() == ".jpeg").trigger()
        assert sorted(p.name for p in root.iterdir()) == ["foto_01.jpeg", "foto_02.jpeg"]
        assert sorted(e.name for e in window.selected()) == ["foto_01.jpeg", "foto_02.jpeg"]
        window.undo()
        assert sorted(p.name for p in root.iterdir()) == ["a.webp", "b.webp"]
        assert sorted(e.name for e in window.model.rows) == ["a.webp", "b.webp"]
    finally:
        window.close()
