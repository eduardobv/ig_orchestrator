"""feat-gui-71: «Mostrar solo»."""

from __future__ import annotations

from pathlib import Path

from ig_orchestrator.media_viewer.collect import collect, place_of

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
