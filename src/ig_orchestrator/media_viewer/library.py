"""The library (G:) seen from the catalog (feat-gui-72; sections and filter feat-gui-73).

No Qt, writes nothing. The trees come from the database, so they are instant and do not walk
the disk; the content of a folder is always listed from disk. Accounts with ``deleted_at``
are included: they keep their folder.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from ig_orchestrator.library.account_lifecycle import AccountLifecycleService
from ig_orchestrator.library.fsops import FsOperationService, FsOpsError
from ig_orchestrator.library.paths import rel_key
from ig_orchestrator.library.rules import quarantine_folder_rel
from ig_orchestrator.media_viewer.collect import Unit
from ig_orchestrator.media_viewer.files import MEDIA_SUBFOLDERS, Entry, path_key
from ig_orchestrator.media_viewer.tree import FolderNode

FAVORITE, INACTIVE, DELETED = "favorite", "inactive", "deleted"
SECTIONS = (FAVORITE, INACTIVE, DELETED)

# «Carpetas», as in the catalog: the classes of accounts and folders each mode shows
MODES = {
    "normal": ("",),
    "deleted": ("", DELETED),
    "inactive": ("", INACTIVE),
    "both": ("", DELETED, INACTIVE),
    "only_deleted": (DELETED,),
    "only_inactive": (INACTIVE,),
    "only_both": (DELETED, INACTIVE),
}
ALL = "both"


@dataclass(frozen=True)
class Account:
    rel: str
    path: Path
    counts: tuple[int, int, int, int]  # posts, reels, story, highlights
    favorite: bool
    deleted: bool
    inactive: bool

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def parent(self) -> str:
        return self.rel.rpartition("\\")[0]

    @property
    def kind(self) -> str:
        return DELETED if self.deleted else INACTIVE if self.inactive else ""

    @property
    def tone(self) -> str:
        return self.kind or (FAVORITE if self.favorite else "")


@dataclass
class LibraryIndex:
    root: Path
    online: bool
    accounts: list[Account] = field(default_factory=list)  # by name
    folders: dict[str, tuple[str, str]] = field(default_factory=dict)  # key -> (rel, class)


def library_root(connection: sqlite3.Connection) -> Path | None:
    """The configured library folder, mounted or not; ``None`` when there is none."""

    try:
        return Path(FsOperationService(connection).root)
    except (FsOpsError, sqlite3.Error):
        return None


def section_path(section: str) -> Path:
    """Stands for a group in the tree; ``?`` cannot be part of a real folder name."""

    return Path(f"?{section}")


def section_of(path: Path) -> str:
    name = str(path)
    return name[1:] if name.startswith("?") else ""


def load_library(connection: sqlite3.Connection, root: Path) -> LibraryIndex:
    index = LibraryIndex(Path(root), Path(root).is_dir())
    if not index.online:
        return index
    lifecycle = AccountLifecycleService(connection, fs=FsOperationService(connection, root=str(root)))
    quarantine = rel_key(quarantine_folder_rel(connection))

    def hidden(rel: str) -> bool:
        key = rel_key(rel)
        return key == quarantine or key.startswith(quarantine + "\\") or key.startswith(".")

    rows = connection.execute(
        "SELECT a.rel_path, a.is_favorite, a.posts_count, a.reels_count, a.story_count,"
        " a.highlights_count, s.code FROM catalog_accounts a"
        " JOIN catalog_account_statuses s ON s.id = a.status_id"
        " WHERE a.rel_path IS NOT NULL AND a.rel_path <> ''"
    ).fetchall()
    for rel_path, favorite, posts, reels, story, highlights, status in rows:
        rel = str(rel_path).strip("\\")
        if hidden(rel):
            continue
        kind = lifecycle.location_kind(rel)
        index.accounts.append(Account(
            rel, Path(root) / rel, tuple(int(c or 0) for c in (posts, reels, story, highlights)),
            bool(favorite), status == "DELETED" or kind == DELETED,
            status == "INACTIVE" or kind == INACTIVE))
    index.accounts.sort(key=lambda a: a.name.casefold())

    taken = {rel_key(a.rel) for a in index.accounts}
    groups = [str(r[0]) for r in connection.execute(
        "SELECT rel_path FROM catalog_folders WHERE rel_path IS NOT NULL AND rel_path <> ''")]
    groups += [a.parent for a in index.accounts]
    for rel in groups:
        rel = rel.strip("\\")
        while rel and not hidden(rel) and rel_key(rel) not in taken and rel_key(rel) not in index.folders:
            kind = lifecycle.location_kind(rel + "\\x")  # the class of what is inside it
            index.folders[rel_key(rel)] = (rel, "" if kind == "normal" else kind)
            rel = rel.rpartition("\\")[0]
    return index


def _account_node(account: Account) -> FolderNode:
    node = FolderNode(account.name, account.path, sum(account.counts))
    node.tone = account.tone
    node.children = [FolderNode(sub, account.path / sub, count)
                     for sub, count in zip(MEDIA_SUBFOLDERS, account.counts[1:]) if count]
    return node


def library_tree(index: LibraryIndex, label: str, mode: str = ALL) -> FolderNode:
    """Groups and person folders, accounts and their media subfolders.

    A folder counts the accounts below it; an account and its subfolders, the files.
    """

    top = FolderNode(label, index.root, enabled=index.online)
    nodes: dict[str, FolderNode] = {"": top}
    shown = MODES[mode]

    def folder(rel: str) -> FolderNode:
        key = rel_key(rel)
        if key not in nodes:
            parent, _, name = rel.rpartition("\\")
            nodes[key] = FolderNode(name, index.root / rel)
            nodes[key].tone = index.folders.get(key, (rel, ""))[1]
            folder(parent).children.append(nodes[key])
        return nodes[key]

    for rel, kind in index.folders.values():  # also the empty ones, unless the mode is «only»
        if "" in shown and kind in shown:
            folder(rel)
    leaves = set()
    for account in index.accounts:
        if account.kind not in shown:
            continue
        node = _account_node(account)
        leaves.add(id(node))
        folder(account.parent).children.append(node)
        current = account.parent
        while True:  # every folder above counts this account
            nodes[rel_key(current)].count += 1
            if not current:
                break
            current = current.rpartition("\\")[0]
    for node in nodes.values():
        if id(node) not in leaves:
            node.children.sort(key=lambda n: n.label.casefold())
    return top


def section_accounts(index: LibraryIndex, section: str, mode: str = ALL) -> list[Account]:
    """Favs follows the folder filter; Inactivas and Deleted are what they say."""

    if section == FAVORITE:
        return [a for a in index.accounts if a.favorite and a.kind in MODES[mode]]
    if section == INACTIVE:
        return [a for a in index.accounts if a.inactive]
    return [a for a in index.accounts if a.deleted]


def section_tree(index: LibraryIndex, section: str, label: str, mode: str = ALL) -> FolderNode:
    accounts = section_accounts(index, section, mode)
    node = FolderNode(label, section_path(section), len(accounts), enabled=index.online)
    node.children = [_account_node(a) for a in accounts]
    return node


def section_entries(index: LibraryIndex, section: str, mode: str = ALL) -> list[Entry]:
    """The accounts of a group, tagged with the folder they are really in."""

    return [Entry(a.path, True, origin=a.parent) for a in section_accounts(index, section, mode)]


def hidden_keys(index: LibraryIndex, mode: str) -> set[str]:
    """Catalog folders and accounts the filter leaves out."""

    shown = set()
    pending = [library_tree(index, "", mode)]
    while pending:
        node = pending.pop()
        shown.add(path_key(node.path))
        pending += node.children
    known = [a.path for a in index.accounts] + [index.root / rel for rel, _ in index.folders.values()]
    return {path_key(p) for p in known} - shown


def is_hidden(path: Path, hidden: set[str]) -> bool:
    return any(path_key(p) in hidden for p in (path, *path.parents))


def visible(entries: list[Entry], hidden: set[str] = frozenset()) -> list[Entry]:
    """Without the hidden folders of the library (``.trash``, ``.thumb.stogram``) nor the ones
    the filter leaves out."""

    return [e for e in entries
            if not (e.is_dir and (e.name.startswith(".") or e.key in hidden))]


def _inside(account: Account, folder: Path) -> Unit:
    """A folder within an account, e.g. its ``story``."""

    parts = [p.lower() for p in folder.relative_to(account.path).parts]
    category = next((p for p in parts if p in MEDIA_SUBFOLDERS), "")
    return Unit(folder, account.name, category)


def library_units(index: LibraryIndex, folders: list[Path], mode: str = ALL) -> list[Unit]:
    """What «Mostrar solo» has to read below ``folders`` (library folders or groups), by account
    name. A folder the user picked is read even if the filter hides it."""

    hidden = hidden_keys(index, mode)
    by_path = {path_key(a.path): a for a in index.accounts}
    units: dict[str, Unit] = {}
    for folder in folders:
        if section := section_of(folder):
            chosen = section_accounts(index, section, mode)
        else:
            chosen = [a for a in index.accounts if a.path == folder or folder in a.path.parents]
            if not is_hidden(folder, hidden):
                chosen = [a for a in chosen
                          if a.kind in MODES[mode] or path_key(a.path) == path_key(folder)]
            owner = next((by_path[k] for p in folder.parents if (k := path_key(p)) in by_path), None)
            if not chosen and owner:
                units[path_key(folder)] = _inside(owner, folder)
        for account in chosen:
            units[path_key(account.path)] = Unit(account.path, account.name)
    return sorted(units.values(), key=lambda u: u.account.casefold())
