"""feat-gui-71: «Mostrar solo»."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ig_orchestrator.media_viewer.collect import Unit, collect, collect_units, place_of
from ig_orchestrator.media_viewer.files import Entry

A, B, C, D, E = (f"370112233445566{n}.jpg" for n in (7001, 7002, 7003, 7004, 7005))


def tree(root: Path) -> Path:
    for rel in (A, f"ana/{B}", f"ana/story/{C}", f"ana/reels/{D}", f"grupo/eva/story/{E}", "ana/Thumbs.db"):
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"x")
    return root


def found(folders, category, root) -> dict[str, str]:
    return {e.name: e.origin for _n, _m, entries in collect(folders, category, root) for e in entries}


def test_each_category_below_the_root(tmp_path) -> None:
    root = tree(tmp_path)
    assert found([root], "story", root) == {C: "ana", E: "eva"}
    assert found([root], "reels", root) == {D: "ana"}
    assert found([root], "posts", root) == {A: "", B: "ana"}  # loose files have no account
    assert found([root], "highlights", root) == {}


def test_scope_folders_progress_and_cancel(tmp_path) -> None:
    root = tree(tmp_path)
    # a folder inside another one of the scope is not read twice
    steps = list(collect([root / "ana", root / "ana" / "story", root / "grupo"], "story", root))
    assert [(n, m) for n, m, _ in steps] == [(1, 3), (2, 3), (3, 3)]
    assert sorted(e.name for *_, entries in steps for e in entries) == [C, E]
    assert found([root / "ana" / "story"], "story", root) == {C: "ana"}
    assert found([root / "ana" / "story"], "posts", root) == {}
    assert list(collect([root], "story", root, lambda: True)) == []
    assert place_of(root / "grupo" / "eva", root) == ("eva", "posts")


def test_account_folders_known_beforehand(tmp_path) -> None:
    root = tree(tmp_path)
    units = [Unit(root / "ana", "ana"), Unit(root / "grupo" / "eva" / "story", "eva", "story")]
    found_ = [(n, m, [(e.name, e.origin) for e in entries])
              for n, m, entries in collect_units(units, "story")]
    assert found_ == [(1, 2, [(C, "ana")]), (2, 2, [(E, "eva")])]
    assert [e.name for *_, entries in collect_units(units[:1], "posts") for e in entries] == [B]


def test_appended_rows_tell_whether_they_kept_the_order() -> None:
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from ig_orchestrator.media_viewer.ui.center import EntryModel
    from ig_orchestrator.media_viewer.ui.loading import Thumbnails

    _application = QApplication.instance() or QApplication([])
    thumbs = Thumbnails()
    try:
        model = EntryModel(thumbs)
        model.sort_field, model.descending = "origin", False
        model.append([Entry(Path(B), size=2, origin="ana"), Entry(Path(A), size=1, origin="ana")])
        model.append([Entry(Path(C), size=4, origin="eva")])
        assert [e.name for e in model.rows] == [B, A, C]  # by account, newest first
        assert (model.in_order, model.size, model.row_of(model.rows[2].key)) == (True, 7, 2)
        model.append([Entry(Path(D), origin="bea")])
        assert not model.in_order
        model.refresh()
        assert [e.name for e in model.rows] == [B, A, D, C] and model.in_order
    finally:
        thumbs.stop()
