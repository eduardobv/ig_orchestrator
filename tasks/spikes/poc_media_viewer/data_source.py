"""Fuente de datos del prototipo: lecturas reales, acciones simuladas.

La interfaz no toca disco ni SQL: todo pasa por aquí. Nada de este módulo escribe,
mueve, renombra ni borra ficheros; la base se abre con ``mode=ro``.
"""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from dataclasses import dataclass, field, replace
from functools import cached_property
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DB_PATH = REPO / "data" / "orchestrator_gui.sqlite"

IMAGE_EXT = {"jpg", "jpeg", "png", "webp", "jfif", "jpe", "gif", "bmp"}
VIDEO_EXT = {"mp4", "mov", "wmv", "m4v", "webm"}
MEDIA_SUBFOLDERS = ("reels", "story", "highlights")
RESIDUAL_FILES = {"thumbs.db", "desktop.ini", ".ds_store"}  # del sistema: no son elementos


def is_residual(name: str) -> bool:
    return name.lower() in RESIDUAL_FILES or name.startswith("._")

LIBRARY_NAME = re.compile(r"^(\d{4}-\d\d-\d\d \d\d\.\d\d\.\d\d) (\d+)_(\d+)")
DOWNLOAD_NAME = re.compile(r"^(\d{15,})(?:\D|$)")
_DELETED = re.compile(r"-delete[d]?$", re.IGNORECASE)
_INACTIVE = re.compile(r"-inactiv(?:e|a|o)$", re.IGNORECASE)
_DELETED_PARENT = re.compile(r"[-.]delete[d]?$", re.IGNORECASE)  # incluye 09.DELETED

FOLDER_MODES = [
    ("normal", "Normal"),
    ("deleted", "+ Deleted"),
    ("inactive", "+ Inactive"),
    ("both", "+ Ambas"),
    ("only_deleted", "Solo Deleted"),
    ("only_inactive", "Solo Inactive"),
    ("only_both", "Solo ambas"),
]


def key(path: str) -> str:
    return os.path.normcase(os.path.normpath(path))


def file_kind(name: str) -> str:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext in IMAGE_EXT:
        return "image"
    if ext in VIDEO_EXT:
        return "video"
    return "other"


@dataclass
class Entry:
    path: str  # ruta real en disco (no cambia con las acciones simuladas)
    name: str  # nombre mostrado
    folder: str  # carpeta lógica en la que aparece
    is_dir: bool = False
    size: int = 0
    mtime: float = 0.0
    origin: str = ""  # raíz / reels / story / highlights en «ver todo junto»
    virtual: bool = False  # creado en la simulación
    dims: tuple[int, int] | None = None
    duration: int | None = None  # ms

    @cached_property
    def pkey(self) -> str:
        return key(self.path)

    @cached_property
    def fkey(self) -> str:
        return key(self.folder)

    @property
    def kind(self) -> str:
        return "dir" if self.is_dir else file_kind(self.name)

    @property
    def ext(self) -> str:
        return "" if self.is_dir or "." not in self.name else self.name.rsplit(".", 1)[1].lower()

    @property
    def media_id(self) -> str:
        match = LIBRARY_NAME.match(self.name)
        if match:
            return match.group(2)
        match = DOWNLOAD_NAME.match(self.name)
        return match.group(1) if match else ""

    @property
    def name_date(self) -> str:
        match = LIBRARY_NAME.match(self.name)
        return match.group(1).replace(".", ":") if match else ""

    @cached_property
    def age(self) -> float:
        """Antigüedad para ordenar: fecha del nombre, del media id o del fichero."""
        match = LIBRARY_NAME.match(self.name)
        if match:
            try:
                stamp = datetime.strptime(match.group(1), "%Y-%m-%d %H.%M.%S")
                return stamp.replace(tzinfo=timezone.utc).timestamp()
            except ValueError:
                pass
        elif self.media_id:
            seconds = ((int(self.media_id) >> 23) + 1314220021721) / 1000
            if 1.2e9 < seconds < 2.5e9:
                return seconds
        return self.mtime


@dataclass
class Node:
    label: str
    path: str  # "" en las secciones virtuales
    kind: str  # section | folder | account | sub
    ident: str = ""
    count: str = ""
    sublabel: str = ""
    tone: str = ""  # favorite | inactive | deleted | archived | disabled | changed
    disabled: bool = False
    account: dict | None = None
    children: list["Node"] = field(default_factory=list)


@dataclass
class TrashItem:
    ident: int
    name: str
    origin: str
    size: int
    date: str
    entry: Entry | None = None  # None: ejemplo


class DataSource:
    def __init__(self) -> None:
        self.roots = {"downloads": r"C:\Users\eduba\Downloads\DW\Telegram_Desktop", "library": r"G:\4K Stogram"}
        self.accounts: list[dict] = []
        self.folders: list[str] = []
        self.theme = "light"
        self.db_error = ""
        self.reload()

    # ------------------------------------------------------------------ lectura
    def reload(self) -> None:
        """Vuelve a leer la base y olvida todo lo simulado."""
        self._removed: set[tuple[str, str]] = set()
        self._added: dict[str, dict[str, Entry]] = {}
        self._marks: dict[str, dict] = {}
        self._undo: list[tuple[str, tuple]] = []
        self._trash_seq = 100
        self._dropped: set[str] = set()  # cuentas cuya ficha se elimina con su carpeta
        today = datetime.now().strftime("%Y-%m-%d")
        self.trash: list[TrashItem] = [
            TrashItem(1, "3701122334455667788.jpg", r"Telegram_Desktop\ejemplo\story", 184_320, today),
            TrashItem(2, "3701122334455667999.mp4", r"Telegram_Desktop\ejemplo\reels", 7_340_032, today),
            TrashItem(3, "2026-03-04 18.22.10 3588_1234.jpg", r"00.MODELS-A\ejemplo", 402_100, "2026-11-30"),
        ]
        self._load_db()

    def _load_db(self) -> None:
        try:
            con = sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True, timeout=2)
            con.row_factory = sqlite3.Row
            for row in con.execute("SELECT code, path FROM path_roots"):
                if row["code"] == "TELEGRAM_DESKTOP" and row["path"]:
                    self.roots["downloads"] = row["path"]
                if row["code"] == "LIBRARY" and row["path"]:
                    self.roots["library"] = row["path"]
            row = con.execute("SELECT value FROM app_settings WHERE key='ui.theme'").fetchone()
            self.theme = row["value"] if row else "light"
            self.accounts = [
                dict(r)
                for r in con.execute(
                    """SELECT a.id, a.username, a.instagram_user_id, a.rel_path, a.is_favorite, a.is_private,
                              s.code AS status, a.posts_count, a.reels_count, a.story_count,
                              a.highlights_count, a.last_media_at, a.last_scan_at, a.notes, a.deleted_at
                       FROM catalog_accounts a LEFT JOIN catalog_account_statuses s ON s.id = a.status_id
                       WHERE a.rel_path IS NOT NULL AND a.rel_path <> ''
                       ORDER BY a.username"""
                )
            ]
            self.folders = [
                r["rel_path"]
                for r in con.execute("SELECT rel_path FROM catalog_folders WHERE rel_path <> '' ORDER BY rel_path")
            ]
            con.close()
            self.db_error = ""
        except sqlite3.Error as exc:
            self.db_error = str(exc)

    def library_available(self) -> bool:
        return os.path.isdir(self.roots["library"])

    def list_folder(self, path: str, together: bool) -> list[Entry]:
        """Lectura real (segura desde un hilo). Los cambios simulados se aplican aparte."""
        entries = self._scan(path, "raíz" if together else "")
        if together:
            subs = [e for e in entries if e.is_dir and e.name.lower() in MEDIA_SUBFOLDERS]
            if subs:
                entries = [e for e in entries if e not in subs]
                for sub in subs:
                    entries += [e for e in self._scan(sub.path, sub.name.lower()) if not e.is_dir]
        return entries

    @staticmethod
    def _scan(path: str, origin: str) -> list[Entry]:
        out: list[Entry] = []
        try:
            with os.scandir(path) as it:
                for item in it:
                    try:
                        is_dir = item.is_dir()
                        stat = item.stat()
                    except OSError:
                        continue
                    if not is_dir and is_residual(item.name):
                        continue  # ni se listan ni impiden que la carpeta cuente como vacía
                    out.append(Entry(item.path, item.name, path, is_dir, 0 if is_dir else stat.st_size,
                                     stat.st_mtime, origin))
        except OSError:
            pass
        return out

    def apply_overlays(self, path: str, entries: list[Entry], together: bool) -> list[Entry]:
        folders = [path]
        if together:
            folders += [os.path.join(path, s) for s in MEDIA_SUBFOLDERS]
        out = [e for e in entries if (key(e.folder), key(e.path)) not in self._removed]
        for folder in folders:
            for added in self._added.get(key(folder), {}).values():
                if folder == path or not added.is_dir:
                    out.append(added)
        return out

    @staticmethod
    def find_duplicates(entries: list[Entry], criterion: str, progress=None, stop=None) -> dict[str, int]:
        """pkey -> número de grupo. Solo lee contenido en «content», y solo si coinciden los tamaños."""
        files = [e for e in entries if not e.is_dir]

        def group(items, getter) -> list[list[Entry]]:
            found: dict = {}
            for item in items:
                value = getter(item)
                if value:
                    found.setdefault(value, []).append(item)
            return [g for g in found.values() if len(g) > 1]

        if criterion == "media_id":
            groups = group(files, lambda e: e.media_id)
        elif criterion == "size":
            groups = group(files, lambda e: (e.size, e.ext) if e.size else None)
        else:
            candidates = group(files, lambda e: e.size)
            total, done = sum(len(g) for g in candidates), 0

            def digest(entry: Entry, limit: int = -1):
                sha = hashlib.sha1()
                try:
                    with open(entry.path, "rb") as handle:
                        while chunk := handle.read(1 << 20 if limit < 0 else limit):
                            sha.update(chunk)
                            if limit >= 0 or (stop and stop.is_set()):
                                break
                except OSError:
                    return None
                return sha.digest()

            groups = []
            for same_size in candidates:
                if stop and stop.is_set():
                    return {}
                for same_head in group(same_size, lambda e: digest(e, 65536)):
                    groups += group(same_head, digest)
                done += len(same_size)
                if progress:
                    progress(done, total)
        # el primero de cada grupo es el que «se queda»: el más grande y, a igualdad, el más antiguo
        groups.sort(key=lambda g: max(e.age for e in g), reverse=True)
        return {e.pkey: n for n, g in enumerate(groups, 1) for e in g}

    @staticmethod
    def read_bytes(path: str) -> bytes:
        with open(path, "rb") as handle:  # leer entero y cerrar
            return handle.read()

    # ------------------------------------------------------------------ árbol
    def build_tree(self, mode: str) -> list[Node]:
        downloads = self.roots["downloads"]
        node_down = self._disk_node(downloads, "Descargas", "downloads", depth=0)

        favs = Node("★ Favs", "", "section", "favs")
        inactive = Node("Inactivas", "", "section", "inactive")
        deleted = Node("Deleted", "", "section", "deleted")
        for section in (favs, inactive, deleted):
            section.children = [self._account_node(a, section.ident, show_path=True)
                                for a in self.section_accounts(section.ident)]
            section.count = str(len(section.children))

        return [node_down, favs, inactive, deleted, self._library_node(mode)]

    def section_accounts(self, section: str) -> list[dict]:
        def belongs(account: dict) -> bool:
            if account["deleted_at"] and section != "deleted":
                return False
            if account["username"] in self._dropped:
                return False
            marks = self.marks(account)
            if section == "favs":
                return marks["favorite"]
            parents = account["rel_path"].split("\\")[:-1]
            if section == "inactive":
                return marks["status"] == "INACTIVE" or self._in_inactive_folder(account["rel_path"])
            return bool(account["deleted_at"]) or marks["status"] == "DELETED" or any(_DELETED_PARENT.search(p) for p in parents)

        return [a for a in self.accounts if belongs(a)]

    # ------------------------------------------------------------------ «mostrar solo…»
    def category_targets(self, path: str, section: str | None, mode: str) -> list[tuple[str, str]]:
        """Carpetas a recorrer y nombre de cuenta de cada una ("" = sacarlo del disco)."""
        library = self.roots["library"]

        def target(account: dict) -> tuple[str, str]:
            return os.path.join(library, account["rel_path"]), account["username"]

        if section:
            return [target(a) for a in self.section_accounts(section)]
        base = key(path)
        downloads = key(self.roots["downloads"])
        if base == downloads or base.startswith(downloads + os.sep):
            return [(path, "" if base == downloads else os.path.basename(path))]
        inside = []
        for account in (a for a in self.accounts if a["username"] not in self._dropped):
            full = key(os.path.join(library, account["rel_path"]))
            if full == base:
                return [target(account)]
            if full.startswith(base + os.sep):
                inside.append(account)
        if not inside:
            return [(path, os.path.basename(path))]
        visible = [a for a in inside if self._visible(a["rel_path"], mode)]
        return [target(a) for a in (visible or inside)]

    def walk_category(self, start: str, label: str, category: str) -> list[Entry]:
        """Ficheros de un apartado bajo ``start``. posts = lo que no está en reels/story/highlights."""
        first = os.path.basename(start).lower()
        stack = [(start, label, first if first in MEDIA_SUBFOLDERS else "posts")]
        found: list[Entry] = []
        while stack:
            folder, owner, current = stack.pop()
            for entry in self._scan(folder, owner):
                if entry.is_dir:
                    name = entry.name.lower()
                    if name in MEDIA_SUBFOLDERS:
                        if category != "posts":
                            stack.append((entry.path, owner, name))
                    else:
                        stack.append((entry.path, owner or entry.name, current))
                elif current == category and entry.kind != "other":
                    found.append(entry)
        return found

    def apply_overlays_many(self, entries: list[Entry]) -> list[Entry]:
        if not self._removed and not self._added:
            return list(entries)
        out = [e for e in entries if (e.fkey, e.pkey) not in self._removed]
        if self._added:
            folders = {e.fkey for e in entries}
            for folder, added in self._added.items():
                if folder in folders:
                    out += [e for e in added.values() if not e.is_dir]
        return out

    def _disk_node(self, path: str, label: str, ident: str, depth: int) -> Node:
        node = Node(label, path, "folder", ident, disabled=depth == 0 and not os.path.isdir(path))
        entries = self.apply_overlays(path, self._scan(path, ""), False)
        node.count = str(len(entries))
        if depth < 3:
            for entry in sorted((e for e in entries if e.is_dir), key=lambda e: e.name.casefold()):
                node.children.append(self._disk_node(entry.path, entry.name, f"{ident}/{entry.name}", depth + 1))
        return node

    @staticmethod
    def _in_inactive_folder(rel: str) -> bool:
        return any(_INACTIVE.search(p) or p.upper() == "05.INACTIVE" for p in rel.split("\\")[:-1])

    @staticmethod
    def _visible(rel: str, mode: str) -> bool:
        parts = rel.split("\\")
        deleted = any(_DELETED.search(p) for p in parts)
        inactive = any(_INACTIVE.search(p) for p in parts)
        if mode == "only_deleted":
            return deleted
        if mode == "only_inactive":
            return inactive
        if mode == "only_both":
            return deleted or inactive
        return (not deleted or mode in ("deleted", "both")) and (not inactive or mode in ("inactive", "both"))

    def marks(self, account: dict) -> dict:
        base = {"favorite": bool(account["is_favorite"]), "private": bool(account["is_private"]),
                "status": account["status"] or "ENABLED"}
        return {**base, **self._marks.get(account["username"], {})}

    def _tone(self, account: dict) -> str:
        marks = self.marks(account)
        status = marks["status"]
        if status in ("DELETED", "ARCHIVED", "DISABLED", "INACTIVE"):
            return status.lower()
        if marks["favorite"]:
            return "favorite"
        return "changed" if status == "CHANGED" else ""

    def _account_node(self, account: dict, section: str, show_path: bool = False) -> Node:
        path = os.path.join(self.roots["library"], account["rel_path"])
        counts = [account.get(f"{k}_count") or 0 for k in ("posts", "reels", "story", "highlights")]
        node = Node(account["username"], path, "account", f"{section}/{account['username']}", str(sum(counts)),
                    tone=self._tone(account), account=account, disabled=not self._library_ok)
        if show_path:
            node.sublabel = os.path.dirname(account["rel_path"])
        for name, count in zip(MEDIA_SUBFOLDERS, counts[1:]):
            if count:
                node.children.append(Node(name, os.path.join(path, name), "sub", f"{node.ident}/{name}",
                                          str(count), disabled=not self._library_ok))
        return node

    @property
    def _library_ok(self) -> bool:
        return self.library_available()

    def _library_node(self, mode: str) -> Node:
        available = self.library_available()
        root_path = self.roots["library"]
        root = Node("Biblioteca (G:)", root_path, "folder", "library", disabled=not available)
        if not available:
            root.sublabel = "no disponible"
            return root
        nodes: dict[str, Node] = {"": root}
        totals: dict[str, int] = {}

        def folder(rel: str) -> Node:
            if rel not in nodes:
                parent, _, name = rel.rpartition("\\")
                tone = "deleted" if _DELETED.search(name) else "inactive" if _INACTIVE.search(name) else ""
                nodes[rel] = Node(name, os.path.join(root_path, rel), "folder", f"library/{rel}", tone=tone)
                folder(parent).children.append(nodes[rel])
            return nodes[rel]

        for rel in self.folders:
            if self._visible(rel, mode):
                folder(rel)
        for account in self.accounts:
            rel = account["rel_path"]
            if account["username"] in self._dropped or not self._visible(rel, mode):
                continue
            parent = rel.rpartition("\\")[0]
            folder(parent).children.append(self._account_node(account, "library"))
            while True:
                totals[parent] = totals.get(parent, 0) + 1
                if not parent:
                    break
                parent = parent.rpartition("\\")[0]
        for rel, node in nodes.items():
            node.count = f"{totals.get(rel, 0)} ctas"
        self._apply_tree_overlays(root)
        for node in nodes.values():
            node.children.sort(key=lambda n: (n.kind == "account", n.label.casefold()))
        return root

    def _apply_tree_overlays(self, root: Node) -> None:
        by_path: dict[str, Node] = {}
        detached: dict[str, Node] = {}

        def walk(node: Node, parent_path: str) -> None:
            by_path[key(node.path)] = node
            keep = []
            for child in node.children:
                walk(child, node.path)
                if (key(node.path), key(child.path)) in self._removed:
                    detached[key(child.path)] = child
                else:
                    keep.append(child)
            node.children = keep

        walk(root, "")
        for folder_key, added in self._added.items():
            target = by_path.get(folder_key)
            if target is None:
                continue
            for entry in added.values():
                if not entry.is_dir:
                    continue
                node = detached.get(key(entry.path))
                if node is None:
                    node = Node(entry.name, entry.path, "folder", f"new/{entry.path}", "0")
                    by_path[key(entry.path)] = node
                target.children.append(node)

    # ------------------------------------------------------------------ acciones simuladas
    def _snapshot(self) -> tuple:
        return (set(self._removed), {k: dict(v) for k, v in self._added.items()},
                {k: dict(v) for k, v in self._marks.items()}, list(self.trash), set(self._dropped))

    def _remember(self, label: str) -> None:
        self._undo.append((label, self._snapshot()))

    def undo(self) -> str:
        if not self._undo:
            return ""
        label, (self._removed, self._added, self._marks, self.trash, self._dropped) = self._undo.pop()
        return label

    def _take(self, entry: Entry) -> None:
        folder, path = key(entry.folder), key(entry.path)
        self._added.get(folder, {}).pop(path, None)
        self._removed.add((folder, path))

    def _put(self, entry: Entry) -> None:
        self._removed.discard((key(entry.folder), key(entry.path)))
        folder = entry.folder  # restaurar devuelve también las carpetas que se podaron
        while os.path.dirname(folder) != folder:
            self._removed.discard((key(os.path.dirname(folder)), key(folder)))
            folder = os.path.dirname(folder)
        real_parent = key(os.path.dirname(entry.path))
        if real_parent != key(entry.folder) or entry.virtual or entry.name != os.path.basename(entry.path):
            self._added.setdefault(key(entry.folder), {})[key(entry.path)] = entry

    def is_gone(self, path: str) -> bool:
        """¿La carpeta (o una que la contiene) está eliminada o movida en la simulación?"""
        while self._removed:
            parent = os.path.dirname(path)
            if parent == path:
                return False
            if (key(parent), key(path)) in self._removed:
                return True
            path = parent
        return False

    def _account_keys(self) -> set[str]:
        return {key(os.path.join(self.roots["library"], a["rel_path"])) for a in self.accounts}

    def _prunable(self, folder: str, accounts: set[str]) -> bool:
        """Solo la carpeta de una cuenta y lo que hay dentro; nunca raíces ni contenedoras."""
        current = key(folder)
        downloads = key(self.roots["downloads"])
        if current.startswith(downloads + os.sep):
            return True
        library = key(self.roots["library"])
        while current.startswith(library + os.sep):
            if current in accounts:
                return True
            current = os.path.dirname(current)
        return False

    def _prune(self, folders: set[str]) -> list[str]:
        accounts = self._account_keys()
        pruned: list[str] = []
        for folder in sorted(folders, key=len, reverse=True):
            while (self._prunable(folder, accounts) and not self.is_gone(folder) and os.path.isdir(folder)
                   and not self.apply_overlays(folder, self._scan(folder, ""), False)):
                parent = os.path.dirname(folder)
                self._added.get(key(parent), {}).pop(key(folder), None)
                self._removed.add((key(parent), key(folder)))
                pruned.append(folder)
                folder = parent
        return pruned

    def delete(self, entries: list[Entry]) -> list[str]:
        """Devuelve las carpetas que han quedado vacías y se han eliminado."""
        self._remember(f"eliminar {len(entries)}")
        today = datetime.now().strftime("%Y-%m-%d")
        for entry in entries:
            self._take(entry)
            self._trash_seq += 1
            self.trash = [*self.trash, TrashItem(self._trash_seq, entry.name, entry.folder, entry.size, today, entry)]
        pruned = self._prune({e.folder for e in entries})
        self._drop_accounts([e.path for e in entries if e.is_dir] + pruned)
        return pruned

    def _drop_accounts(self, folders: list[str]) -> None:
        """Carpeta de cuenta eliminada (vacía o entera): su ficha del catálogo se va con ella."""
        gone = [key(f) for f in folders]
        for account in self.accounts:
            full = key(os.path.join(self.roots["library"], account["rel_path"]))
            if any(full == f or full.startswith(f + os.sep) for f in gone):
                self._dropped.add(account["username"])

    def dropped_count(self) -> int:
        return len(self._dropped)

    def move(self, entries: list[Entry], dest: str) -> int:
        entries = [e for e in entries if key(e.folder) != key(dest) and not (key(dest) + os.sep).startswith(key(e.path) + os.sep)]
        if not entries:
            return 0
        self._remember(f"mover {len(entries)}")
        for entry in entries:
            self._take(entry)
            self._put(replace(entry, folder=dest))
        self._drop_accounts(self._prune({e.folder for e in entries}))
        return len(entries)

    def rename(self, renames: list[tuple[Entry, str]], label: str = "renombrar") -> None:
        self._remember(f"{label} {len(renames)}")
        for entry, name in renames:
            self._take(entry)
            new = replace(entry, name=name)
            self._removed.add((key(entry.folder), key(entry.path)))
            self._added.setdefault(key(entry.folder), {})[key(entry.path)] = new

    def new_folder(self, parent: str, name: str) -> None:
        self._remember("nueva carpeta")
        path = os.path.join(parent, name)
        self._added.setdefault(key(parent), {})[key(path)] = Entry(path, name, parent, True, virtual=True)

    def set_marks(self, username: str, **changes) -> None:
        self._remember("marca o estado")
        self._marks[username] = {**self._marks.get(username, {}), **changes}

    def folder_entry(self, path: str) -> Entry:
        return Entry(path, os.path.basename(path), os.path.dirname(path), True)

    def restore(self, idents: set[int]) -> None:
        self._remember(f"restaurar {len(idents)}")
        for item in self.trash:
            if item.ident in idents and item.entry:
                self._put(item.entry)
        self.trash = [i for i in self.trash if i.ident not in idents]
        for account in self.accounts:  # la ficha vuelve si su carpeta ha vuelto
            if not self.is_gone(os.path.join(self.roots["library"], account["rel_path"])):
                self._dropped.discard(account["username"])

    def empty_trash(self) -> None:
        self._remember("vaciar papelera")
        self.trash = []
