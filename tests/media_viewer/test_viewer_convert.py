"""feat-uc2-47: convert images to JPEG and videos to MP4. Fake trees in ``tmp_path``."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

Image = pytest.importorskip("PIL.Image")

from ig_orchestrator.db.connection import connect  # noqa: E402
from ig_orchestrator.db.discarded import DiscardedRepository, ensure_discarded_schema  # noqa: E402
from ig_orchestrator.db.gui_migrations import init_gui_database  # noqa: E402
from ig_orchestrator.media_viewer import convert as conv  # noqa: E402
from ig_orchestrator.media_viewer import file_ops as ops  # noqa: E402
from ig_orchestrator.media_viewer.library_trash import LibraryTrash  # noqa: E402
from ig_orchestrator.media_viewer.trash import TrashService  # noqa: E402

ID = "3701122334455660001"
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def _old(path: Path) -> Path:
    stamp = time.time() - 3600
    os.utime(path, (stamp, stamp))
    return path


def _image(path: Path, mode: str = "RGB", kind: str = "WEBP") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new(mode, (20, 30), (200, 10, 10, 0)[:len(mode)]).save(path, kind)
    return _old(path)


def _video(path: Path, codec: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=32x32:rate=5:duration=1",
                    "-c:v", codec, str(path)], check=True)
    return _old(path)


def _converter(tmp_path, running=lambda: False) -> conv.Converter:
    root = tmp_path / "TD"
    renamer = ops.FileRenamer(root, tmp_path / ops.DOWNLOADS_JOURNAL, running=running)
    return conv.Converter(renamer, TrashService(root, running=running))


def _convert(converter, plans, reencode=True) -> str:
    operation = converter.start()
    for number, plan in enumerate(plans, 1):
        converter.commit(plan, operation, converter.produce(plan, operation, number, reencode))
    converter.finish(operation)
    return operation


def test_image_to_jpeg_keeps_date_and_original_and_undoes(tmp_path) -> None:
    converter = _converter(tmp_path)
    source = _image(converter.renamer.root / "ana" / f"{ID}.webp", "RGBA")
    data, mtime = source.read_bytes(), source.stat().st_mtime_ns
    [plan] = converter.plan([source])
    assert plan.can_run and plan.warnings == (conv.ALPHA,)

    operation = _convert(converter, [plan])
    target = source.with_suffix(".jpeg")
    assert ops.content_of(target) == "jpeg" and not source.exists()
    assert target.stat().st_mtime_ns == mtime
    with Image.open(target) as image:
        assert image.getpixel((5, 5)) >= (250, 250, 250)  # transparent became white
    assert [i.name for i in converter.trash.items()] == [source.name]
    assert not list(converter.renamer.journal.rglob("*.part"))

    batch = converter.undo(operation)
    assert not batch.failed and source.read_bytes() == data and not target.exists()
    with pytest.raises(ops.RenameError):
        converter.undo(operation)


def test_same_name_when_only_the_content_is_wrong(tmp_path) -> None:
    converter = _converter(tmp_path)
    source = _image(converter.renamer.root / "ana" / "foto.jpg")  # WEBP inside
    [plan] = converter.plan([source])
    assert plan.target == source
    operation = _convert(converter, [plan])
    assert ops.content_of(source) == "jpeg"
    converter.undo(operation)
    assert ops.content_of(source) == "webp"


def test_what_is_not_converted(tmp_path) -> None:
    converter = _converter(tmp_path)
    folder = converter.renamer.root / "ana"
    done = _image(folder / "ok.jpg", kind="JPEG")
    clash = _image(folder / "a.webp")
    _image(folder / "a.jpeg", kind="JPEG")
    moving = folder / "gif.gif"
    Image.new("RGB", (8, 8), "red").save(moving, save_all=True, append_images=[Image.new("RGB", (8, 8), "blue")])
    _old(moving)
    note = folder / "nota.txt"
    note.write_text("x")
    _old(note)
    converter.ffmpeg = None
    video = folder / "v.mov"
    video.write_bytes(b"0000ftypqt  ")
    _old(video)
    assert [p.problems for p in converter.plan([done, clash, moving, note, video])] == [
        (conv.ALREADY,), (ops.EXISTS,), (conv.ANIMATED,), (conv.NOT_MEDIA,), (conv.NO_FFMPEG,)]


def test_damaged_file_changed_source_and_cancel_leave_everything(tmp_path) -> None:
    converter = _converter(tmp_path)
    folder = converter.renamer.root / "ana"
    broken = folder / "roto.webp"
    folder.mkdir(parents=True)
    broken.write_bytes(b"not an image")
    _old(broken)
    good = _image(folder / "b.webp")
    broken_plan, good_plan = converter.plan([broken, good])
    operation = converter.start()
    with pytest.raises(ops.RenameError) as error:
        converter.produce(broken_plan, operation, 1)
    assert error.value.code == conv.FAILED
    with pytest.raises(conv.Cancelled):
        converter.produce(good_plan, operation, 2, cancelled=lambda: True)
    product = converter.produce(good_plan, operation, 2)
    # written again after the preview: another date, set on purpose (two «an hour ago» can be equal)
    stamp = good.stat().st_mtime - 60
    os.utime(good, (stamp, stamp))
    with pytest.raises(ops.RenameError) as error:
        converter.commit(good_plan, operation, product)
    assert error.value.code == conv.CHANGED and good.exists() and not product.file.exists()
    assert converter.finish(operation) is False
    assert not (converter.renamer.journal / operation).exists() and converter.trash.items() == []


def test_library_keeps_the_account_folder_and_records_no_discard(tmp_path) -> None:
    root = tmp_path / "Library"
    name = f"2026-01-02 10.00.00 {ID}_555"
    source = _image(root / "00.MODELS" / "ana" / f"{name}.webp")  # the only file of the account
    database = tmp_path / "gui.sqlite"
    init_gui_database(database)
    connection = connect(database)
    ensure_discarded_schema(connection)
    try:
        connection.execute(
            "INSERT INTO catalog_accounts (username, rel_path, status_id, created_at, updated_at)"
            " VALUES ('ana', '00.MODELS\\ana', 1, '', '')")
        discards = DiscardedRepository(connection)
        trash = LibraryTrash(root, connection, discards)
        trash.load_accounts()
        renamer = ops.FileRenamer(root, root / ops.LIBRARY_JOURNAL, account_of=trash.account_of)
        converter = conv.Converter(renamer, trash)
        operation = _convert(converter, converter.plan([source]))
        assert (source.parent / f"{name}.jpeg").exists() and discards.media_of(["ana"]) == []
        assert connection.execute("SELECT COUNT(*) FROM catalog_accounts").fetchone()[0] == 1
        assert not converter.undo(operation).failed and source.exists()
    finally:
        connection.close()


@needs_ffmpeg
@pytest.mark.parametrize("codec, container, encoded", [("libx264", "mov", False), ("ffv1", "mov", True)])
def test_video_copies_when_it_can_and_encodes_when_not(tmp_path, codec, container, encoded) -> None:
    converter = _converter(tmp_path)
    source = _video(converter.renamer.root / "ana" / f"v.{container}", codec)
    [plan] = converter.plan([source])
    operation = converter.start()
    if encoded:
        with pytest.raises(ops.RenameError) as error:
            converter.produce(plan, operation, 1, reencode=False)
        assert error.value.code == conv.NEEDS_ENCODING
    product = converter.produce(plan, operation, 1)
    assert product.encoded is encoded and ops.content_of(product.file) == "mp4"
    converter.commit(plan, operation, product)
    assert plan.target.name == "v.mp4" and plan.target.exists() and not source.exists()


def test_window_converts_from_the_menu_and_undoes(tmp_path, monkeypatch) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.ui import window as module
    from ig_orchestrator.media_viewer.ui.convert_dialog import ConvertDialog

    texts.load("es")
    application = QApplication.instance() or QApplication([])
    root = tmp_path / "Telegram_Desktop"
    for name in ("a.webp", "b.webp"):
        _image(root / name)

    def accept(plans, parent):
        dialog = ConvertDialog(plans, parent)
        assert dialog.run.isEnabled() and dialog.table.rowCount() == 2 and dialog.reencode.isHidden()
        return dialog.plans, True

    monkeypatch.setattr(module, "ask_convert", accept)
    window = module.ViewerWindow(root, tmp_path / "ui.ini")
    try:
        deadline = time.monotonic() + 10
        while len(window.model.rows) != 2:
            application.processEvents()
            assert time.monotonic() < deadline, "timeout"
            time.sleep(0.01)
        window._select_keys({e.key for e in window.model.rows})
        menu = window.file_menu(window.selected())
        next(a for a in menu.actions() if a.text() == "Convertir… (2)").trigger()
        assert sorted(p.name for p in root.iterdir()) == ["a.jpeg", "b.jpeg"]
        assert sorted(e.name for e in window.model.rows) == ["a.jpeg", "b.jpeg"]
        window.undo()
        assert sorted(p.name for p in root.iterdir()) == ["a.webp", "b.webp"]
    finally:
        window.close()
