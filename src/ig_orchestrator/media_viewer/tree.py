"""Folder tree of one root, with the number of elements of each folder."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ig_orchestrator.media_viewer.files import scan_folder

MAX_DEPTH = 3


@dataclass
class FolderNode:
    label: str
    path: Path
    count: int = 0
    children: list["FolderNode"] = field(default_factory=list)
    tone: str = ""  # favorite / inactive / deleted (library)
    enabled: bool = True  # False: the folder is not there (G: disconnected)


def build_tree(root: Path, label: str, depth: int = MAX_DEPTH) -> FolderNode:
    entries = scan_folder(root)
    node = FolderNode(label, root, len(entries))
    if depth > 0:
        folders = sorted((e for e in entries if e.is_dir), key=lambda e: e.name.casefold())
        node.children = [build_tree(e.path, e.name, depth - 1) for e in folders]
    return node
