"""feat-uc2-41: identical content by hash, with the hashes remembered. Temporary folders only."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from ig_orchestrator.media_viewer import content
from ig_orchestrator.media_viewer.collect import collect
from ig_orchestrator.media_viewer.duplicates import CONTENT, Finder, review
from ig_orchestrator.media_viewer.files import Entry

BIG = content.HEAD_BYTES + 1000  # more than the head: the whole file is hashed in stage 2


def _write(root: Path, rel: str, data: bytes) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    old = time.time() - 3600
    os.utime(path, (old, old))
    return path


def _finder(root: Path) -> Finder:
    finder = Finder(CONTENT, root)
    for _, _, found in collect([root], None, root):
        finder.add(found)
    return finder


def _compare(finder: Finder, store_path: Path, cancelled=lambda: False) -> bool:
    return finder.hash(store_path, cancelled, lambda *_: None)


@pytest.fixture()
def counting(monkeypatch):
    reads: list[tuple[str, int | None]] = []
    original = content.hash_file

    def hash_file(path, limit=None, cancelled=lambda: False, counter=None):
        reads.append((os.path.basename(path), limit))
        return original(path, limit, cancelled, counter)

    monkeypatch.setattr(content, "hash_file", hash_file)
    return reads


def test_identical_content_in_three_stages(tmp_path, counting) -> None:
    same = b"a" * BIG
    _write(tmp_path, "ana/uno.jpg", same)
    _write(tmp_path, "ana/story/dos.jpg", same)
    _write(tmp_path, "ana/otro_final.jpg", b"a" * (BIG - 1) + b"b")  # same size and head, differs at the end
    _write(tmp_path, "ana/otra_cabeza.jpg", b"b" + b"a" * (BIG - 1))  # differs in the head
    _write(tmp_path, "ana/solo.jpg", b"a" * (BIG + 5))  # no other of that size
    _write(tmp_path, "ana/pequeno1.jpg", b"xyz")
    _write(tmp_path, "ana/pequeno2.jpg", b"xyz")
    _write(tmp_path, "ana/vacio.jpg", b"")
    finder = _finder(tmp_path)

    assert _compare(finder, tmp_path / "h.sqlite")
    result = finder.result()

    assert sorted(sorted(e.name for e in g.entries) for g in result.groups) == [
        ["dos.jpg", "uno.jpg"], ["pequeno1.jpg", "pequeno2.jpg"]]
    assert result.criterion == CONTENT
    heads = {name for name, limit in counting if limit == content.HEAD_BYTES}
    wholes = {name for name, limit in counting if limit is None}
    assert "solo.jpg" not in heads | wholes and "vacio.jpg" not in heads | wholes
    assert wholes == {"uno.jpg", "dos.jpg", "otro_final.jpg", "otra_cabeza.jpg"} - {"otra_cabeza.jpg"}


def test_hashes_are_remembered_until_the_file_changes(tmp_path, counting) -> None:
    first = _write(tmp_path, "ana/uno.jpg", b"a" * BIG)
    _write(tmp_path, "ana/dos.jpg", b"a" * BIG)
    store = tmp_path / "data" / "h.sqlite"
    assert _compare(_finder(tmp_path), store)
    counting.clear()

    again = _finder(tmp_path)
    plan = again.plan(store)
    assert _compare(again, store) and len(again.result().groups) == 1
    assert counting == [] and (plan.files, plan.cached, plan.to_read) == (2, 2, 0)

    first.write_bytes(b"a" * (BIG - 1) + b"z")  # same size, new date
    os.utime(first, (time.time() - 1800,) * 2)
    third = _finder(tmp_path)
    assert third.plan(store).cached == 1
    assert _compare(third, store) and not third.result().groups
    assert counting


def test_cancelling_keeps_what_was_computed(tmp_path, counting) -> None:
    for number in range(6):
        _write(tmp_path, f"ana/f{number}.jpg", b"a" * BIG)
    store = tmp_path / "h.sqlite"
    seen = {"n": 0}

    def cancelled() -> bool:
        seen["n"] += 1
        return seen["n"] > 8

    assert not _compare(_finder(tmp_path), store, cancelled)
    assert counting  # it did start
    assert _finder(tmp_path).plan(store).cached >= 0
    reader = content.HashStore(store)
    try:
        assert reader.connection.execute("SELECT COUNT(*) FROM file_hashes").fetchone()[0] > 0
    finally:
        reader.close()


def test_recent_and_unreadable_files_are_left_out(tmp_path, monkeypatch) -> None:
    _write(tmp_path, "ana/uno.jpg", b"a" * BIG)
    _write(tmp_path, "ana/dos.jpg", b"a" * BIG)
    fresh = tmp_path / "ana" / "tres.jpg"
    fresh.write_bytes(b"a" * BIG)  # still being written
    finder = _finder(tmp_path)

    assert _compare(finder, tmp_path / "h.sqlite")
    result = finder.result()

    assert [len(g.entries) for g in result.groups] == [2] and result.unread == 1


def test_corrupt_cache_is_started_again(tmp_path) -> None:
    store = tmp_path / "h.sqlite"
    store.write_bytes(b"this is not a database" * 100)

    opened = content.HashStore(store)
    opened.close()

    assert (tmp_path / "h.sqlite.bad").exists()


def test_review_for_content_also_wants_the_same_date(tmp_path) -> None:
    keeper = _write(tmp_path, "ana/uno.jpg", b"a" * BIG)
    spare = _write(tmp_path, "ana/story/dos.jpg", b"a" * BIG)
    finder = _finder(tmp_path)
    assert _compare(finder, tmp_path / "h.sqlite")
    result = finder.result()
    key = next(e.key for e in result.entries if e.path == spare)
    assert review(result, {key}).allowed

    os.utime(keeper, (time.time() - 100,) * 2)  # same size, touched since the search

    assert not review(result, {key}).allowed


def test_window_compares_content_asks_first_and_forgets_deleted(tmp_path, monkeypatch) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.media_viewer import texts
    from ig_orchestrator.media_viewer.ui import window as window_module
    from ig_orchestrator.media_viewer.ui.window import ViewerWindow

    texts.load("es")
    application = QApplication.instance() or QApplication([])
    root = tmp_path / "Telegram_Desktop"
    keeper = _write(root, "ana/3701122334455660001.jpg", b"a" * BIG)
    spare = _write(root, "ana/story/3701122334455660002.jpg", b"a" * BIG)  # another id, same content
    _write(root, "ana/3701122334455660003.jpg", b"a" * (BIG - 1) + b"b")

    def wait(condition) -> None:
        deadline = time.monotonic() + 10
        while not condition():
            application.processEvents()
            assert time.monotonic() < deadline, "timeout"
            time.sleep(0.01)

    window = ViewerWindow(root, tmp_path / "data" / "ui.ini")
    questions: list[str] = []
    answers = [False, True]
    monkeypatch.setattr(window, "ask", lambda text: questions.append(text) or answers.pop(0))
    monkeypatch.setattr(window_module, "CONFIRM_BYTES", 1000)
    try:
        window.show()
        wait(lambda: len(window.model.rows) == 1)

        window.find_duplicates(CONTENT)  # asked, and the answer is no
        wait(lambda: len(questions) == 1)
        wait(lambda: not window.criterion)
        cache = content.HashStore(tmp_path / "data" / "media_hashes.sqlite")  # said no: nothing was read
        try:
            assert cache.connection.execute("SELECT COUNT(*) FROM file_hashes").fetchone()[0] == 0
        finally:
            cache.close()

        window.find_duplicates(CONTENT)  # yes
        wait(lambda: not window._listing and len(window.model.rows) == 2)
        assert "3 fotos y vídeos" in window.status.text()
        assert [e.keeper for e in window.model.rows] == [True, False]
        assert not window.mark_button.isHidden()

        window.mark_spare()
        window.delete_selected()  # different media id: it is discarded
        assert keeper.exists() and not spare.exists()
        store = content.HashStore(tmp_path / "data" / "media_hashes.sqlite")
        try:
            paths = [r[0] for r in store.connection.execute("SELECT path FROM file_hashes")]
        finally:
            store.close()
        assert not any("0002" in p for p in paths) and any("0001" in p for p in paths)
    finally:
        window.close()
