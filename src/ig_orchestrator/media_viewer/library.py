"""The library (G:) as a tree of the catalog (feat-gui-72). No Qt, writes nothing.

The tree comes from the database, so it is instant and does not walk the disk; the content of
a folder is always listed from disk. Accounts with ``deleted_at`` are included: they keep
their folder.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from ig_orchestrator.library.account_lifecycle import AccountLifecycleService
from ig_orchestrator.library.fsops import FsOperationService, FsOpsError
from ig_orchestrator.library.paths import rel_key
from ig_orchestrator.library.rules import quarantine_folder_rel
from ig_orchestrator.media_viewer.files import MEDIA_SUBFOLDERS, Entry
from ig_orchestrator.media_viewer.tree import FolderNode

FAVORITE, INACTIVE, DELETED = "favorite", "inactive", "deleted"


def library_root(connection: sqlite3.Connection) -> Path | None:
    """The configured library folder, mounted or not; ``None`` when there is none."""

    try:
        return Path(FsOperationService(connection).root)
    except (FsOpsError, sqlite3.Error):
        return None


def visible(entries: list[Entry]) -> list[Entry]:
    """Without the hidden folders of the library (``.trash``, ``.thumb.stogram``)."""

    return [e for e in entries if not (e.is_dir and e.name.startswith("."))]


def build_library_tree(connection: sqlite3.Connection, root: Path, label: str) -> FolderNode:
    """Groups and person folders, accounts and their media subfolders.

    A folder counts the accounts below it; an account and its subfolders, the files.
    """

    top = FolderNode(label, Path(root))
    top.enabled = Path(root).is_dir()
    if not top.enabled:
        return top
    lifecycle = AccountLifecycleService(connection, fs=FsOperationService(connection, root=str(root)))
    skipped = rel_key(quarantine_folder_rel(connection))
    nodes: dict[str, FolderNode] = {"": top}

    def hidden(rel: str) -> bool:
        key = rel_key(rel)
        return key == skipped or key.startswith(skipped + "\\") or key.startswith(".")

    def folder(rel: str) -> FolderNode:
        key = rel_key(rel)
        if key not in nodes:
            parent, _, name = rel.rpartition("\\")
            node = FolderNode(name, Path(root) / rel)
            kind = lifecycle.location_kind(rel + "\\x")  # the kind of what is inside it
            node.tone = "" if kind == "normal" else kind
            nodes[key] = node
            folder(parent).children.append(node)
        return nodes[key]

    accounts = connection.execute(
        "SELECT a.rel_path, a.is_favorite, a.posts_count, a.reels_count, a.story_count,"
        " a.highlights_count, s.code FROM catalog_accounts a"
        " JOIN catalog_account_statuses s ON s.id = a.status_id"
        " WHERE a.rel_path IS NOT NULL AND a.rel_path <> ''"
    ).fetchall()
    taken = {rel_key(str(row[0])) for row in accounts}
    for row in connection.execute(
        "SELECT rel_path FROM catalog_folders WHERE rel_path IS NOT NULL AND rel_path <> ''"
    ).fetchall():
        rel = str(row[0]).strip("\\")
        if rel and not hidden(rel) and rel_key(rel) not in taken:
            folder(rel)
    for rel_path, favorite, posts, reels, story, highlights, status in accounts:
        rel = str(rel_path).strip("\\")
        if hidden(rel):
            continue
        parent, _, name = rel.rpartition("\\")
        counts = [int(c or 0) for c in (posts, reels, story, highlights)]
        node = FolderNode(name, Path(root) / rel, sum(counts))
        kind = lifecycle.location_kind(rel)
        if status == "DELETED" or kind == "deleted":
            node.tone = DELETED
        elif status == "INACTIVE" or kind == "inactive":
            node.tone = INACTIVE
        elif favorite:
            node.tone = FAVORITE
        node.children = [
            FolderNode(sub, node.path / sub, count)
            for sub, count in zip(MEDIA_SUBFOLDERS, counts[1:])
            if count
        ]
        folder(parent).children.append(node)
        current = parent
        while True:  # every folder above counts this account
            nodes[rel_key(current)].count += 1
            if not current:
                break
            current = current.rpartition("\\")[0]

    for key, node in nodes.items():
        if key not in taken:
            node.children.sort(key=lambda n: n.label.casefold())
    return top
