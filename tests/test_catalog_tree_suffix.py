from __future__ import annotations

from ig_orchestrator.gui.catalog.service import AccountCatalogEntry
from ig_orchestrator.gui.catalog.tree import build_catalog_tree, path_has_suffix


def _entries() -> list[AccountCatalogEntry]:
    return [
        AccountCatalogEntry(username="alive", destination_path="G:\\Cat\\Model"),
        AccountCatalogEntry(username="gone", destination_path="G:\\Cat\\Model-Deleted"),
        AccountCatalogEntry(username="sleepy", destination_path="G:\\Cat\\Model-Inactive"),
    ]


def _leaves(nodes) -> set[str]:
    found: set[str] = set()
    for node in nodes:
        if node.is_leaf:
            found.add(node.username)
        found |= _leaves(node.children)
    return found


def test_path_has_suffix_accepts_one_kind_or_several() -> None:
    assert path_has_suffix("G:\\A\\B-Deleted", "deleted")
    assert not path_has_suffix("G:\\A\\B-Deleted", "inactive")
    assert path_has_suffix("G:\\A\\B-Inactive", ("deleted", "inactive"))
    assert not path_has_suffix("G:\\A\\B", ("deleted", "inactive"))


def test_only_deleted_keeps_just_deleted_folders() -> None:
    tree = build_catalog_tree(_entries(), only_suffix="deleted")
    assert _leaves(tree) == {"gone"}


def test_only_inactive_keeps_just_inactive_folders() -> None:
    tree = build_catalog_tree(_entries(), only_suffix="inactive")
    assert _leaves(tree) == {"sleepy"}


def test_only_both_keeps_deleted_and_inactive() -> None:
    tree = build_catalog_tree(_entries(), only_suffix=("deleted", "inactive"))
    assert _leaves(tree) == {"gone", "sleepy"}


def test_only_suffix_also_filters_empty_folders() -> None:
    tree = build_catalog_tree(
        [],
        extra_folder_paths=["G:\\Cat\\Empty", "G:\\Cat\\Old-Deleted"],
        only_suffix="deleted",
    )
    names: set[str] = set()

    def walk(nodes) -> None:
        for node in nodes:
            names.add(node.name)
            walk(node.children)

    walk(tree)
    assert "Old-Deleted" in names and "Empty" not in names


def test_hide_flags_still_work_without_only_suffix() -> None:
    tree = build_catalog_tree(_entries(), hide_deleted=True, hide_inactive=True)
    assert _leaves(tree) == {"alive"}
    tree = build_catalog_tree(_entries())
    assert _leaves(tree) == {"alive", "gone", "sleepy"}
