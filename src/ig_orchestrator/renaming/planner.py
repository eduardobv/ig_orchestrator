"""Folder-tree processing of one account (port of ``sc2`` ``folder_processor.py`` + ``file_utils`` renaming).

All disk effects go through a ``FileOps`` object so the very same code path serves:

* ``DryOps`` - computes what would happen (preview) without touching the disk, and
* ``RealOps`` - applies it.

With the same random seed and clock both produce the same names.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from ig_orchestrator.renaming.files import (
    FILENAME_MANUAL_RE,
    ConsultItem,
    consult_files_structure,
    consult_items_from_names,
    find_media_files,
    group_manual_files_by_prefix,
)
from ig_orchestrator.renaming.timeline import (
    TimelineContext,
    assign_dates_for_new_entries,
    assign_dates_to_manual_tuples,
    build_combined_timeline,
    build_new_basename,
    generate_descending_times,
    user_id_of_entry,
)

Emit = Callable[[str], None]


class ConsultProvider(Protocol):
    def items(self, rel: str) -> list[ConsultItem] | None:
        """Reference files for the (sub)folder *rel* of the account, or ``None`` if that folder does not exist."""


class DiskConsultProvider:
    """Reference timeline read from the account folder in the library (what ``sc2`` does)."""

    def __init__(self, consult_folder: str) -> None:
        self.consult_folder = consult_folder

    def items(self, rel: str) -> list[ConsultItem] | None:
        path = os.path.join(self.consult_folder, rel) if rel else self.consult_folder
        if not os.path.isdir(path):
            return None
        return consult_files_structure(path)

    def raw_items(self, rel: str) -> list[dict]:
        """Library files named only by media id (``{id}.ext``): renamed in place together with the downloads."""

        path = os.path.join(self.consult_folder, rel) if rel else self.consult_folder
        if not os.path.isdir(path):
            return []
        return [
            {"filename": name, "num_id": int(m.group(1)), "ext": m.group(2), "folder": path}
            for name in find_media_files(path)
            if (m := FILENAME_MANUAL_RE.match(name))
        ]

    def diagnose(self, rel: str) -> str:
        """Why the reference looks empty: how many media files there are and which names do not fit the pattern."""

        path = os.path.join(self.consult_folder, rel) if rel else self.consult_folder
        if not os.path.isdir(path):
            return "la carpeta no existe en la biblioteca"
        names = find_media_files(path)
        if not names:
            return "la carpeta no tiene ficheros de imagen/video"
        shown = ", ".join(names[:3])
        return (
            f"{len(names)} ficheros de imagen/video, ninguno con el patron "
            f"'AAAA-MM-DD HH.MM.SS id_ownerid.ext' (ej.: {shown})"
        )


class FileOps(Protocol):
    def exists(self, path: str) -> bool: ...

    def rename(self, old: str, new: str) -> None: ...


class RealOps:
    def exists(self, path: str) -> bool:
        return os.path.exists(path)

    def rename(self, old: str, new: str) -> None:
        os.rename(old, new)


class DryOps:
    """Pretends to rename: remembers virtual names so later ``exists`` checks see them."""

    def __init__(self) -> None:
        self._created: set[str] = set()
        self._removed: set[str] = set()

    @staticmethod
    def _key(path: str) -> str:
        return os.path.normcase(os.path.normpath(path))

    def exists(self, path: str) -> bool:
        key = self._key(path)
        if key in self._created:
            return True
        return key not in self._removed and os.path.exists(path)

    def rename(self, old: str, new: str) -> None:
        self._removed.add(self._key(old))
        self._created.discard(self._key(old))
        self._removed.discard(self._key(new))
        self._created.add(self._key(new))


@dataclass(slots=True)
class FileAction:
    kind: str  # RENAME | DUPLICATE
    old: str
    new: str
    date: str = ""
    in_library: bool = False  # renew: the file was renamed in place inside the library folder


@dataclass(slots=True)
class NewUser:
    start_init: datetime | None
    user_id: str


@dataclass(slots=True)
class PendingFolder:
    """A folder whose files only have a media id and no dated reference: the user must pick a start date."""

    rel: str  # '' = account folder
    label: str  # folder name shown to the user
    count: int  # downloaded + library id-only files waiting
    suggested: str  # YYYY-MM-DD
    source: str  # media_id | mtime | today
    reason: str


@dataclass(slots=True)
class FolderPolicy:
    """Per-account decisions for folders without a dated reference (feat-run-43)."""

    label: str = ""  # account username, used in messages instead of '.'
    owner_id: str = ""  # owner id used when a folder is treated as new
    start_dates: dict[str, str] = field(default_factory=dict)  # rel -> YYYY-MM-DD chosen by the user

    def folder_label(self, rel: str) -> str:
        if not rel:
            return self.label or "."
        return f"{self.label}\\{rel}" if self.label else rel


@dataclass(slots=True)
class TreeResult:
    pending: list[PendingFolder] = field(default_factory=list)
    actions: list[FileAction] = field(default_factory=list)
    duplicated_files: list[str] = field(default_factory=list)
    renamed_files: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def rename_duplicate_manual_files(files, consult_num_ids, manual_path, ops: FileOps, result: TreeResult) -> list[dict]:
    """Downloaded files whose id already exists in the library become ``{id}_duplicated.ext``."""

    remaining = []
    for name in files:
        match = FILENAME_MANUAL_RE.match(name)
        if not match:
            continue
        num_id, ext = match.group(1), match.group(2)
        num_id_int = int(num_id)
        if num_id_int in consult_num_ids:
            old_path = os.path.join(manual_path, name)
            candidate = os.path.join(manual_path, f"{num_id}_duplicated.{ext}")
            k = 1
            while ops.exists(candidate):
                candidate = os.path.join(manual_path, f"{num_id}_duplicated({k}).{ext}")
                k += 1
            try:
                ops.rename(old_path, candidate)
                result.duplicated_files.append(candidate)
                result.actions.append(FileAction("DUPLICATE", old_path, candidate))
            except OSError as exc:
                result.errors.append(f"[Duplicado] Error renombrando {name} -> {os.path.basename(candidate)}: {exc}")
            continue
        remaining.append({"filename": name, "num_id": num_id_int, "ext": ext})
    return remaining


def build_manual_groups(manual_path, consult_num_ids, ops: FileOps, result: TreeResult) -> list[list[dict]]:
    files = find_media_files(manual_path)
    remaining = rename_duplicate_manual_files(files, consult_num_ids, manual_path, ops, result)
    return group_manual_files_by_prefix(remaining)


def find_unique_filepath(base_path: str, folder: str, ops: FileOps) -> str:
    if not ops.exists(base_path):
        return base_path
    base_name, ext = os.path.splitext(os.path.basename(base_path))
    i = 1
    while True:
        candidate = os.path.join(folder, f"{base_name}({i}){ext}")
        if not ops.exists(candidate):
            return candidate
        i += 1


def rename_manual_files(entries, manual_root, relpath, ops: FileOps, ctx: TimelineContext, result: TreeResult) -> None:
    for entry in entries:
        if entry["source"] != "manual":
            continue
        fecha = entry["fecha"]
        user_id = user_id_of_entry(entry, ctx)
        items = entry["items"]
        times = generate_descending_times(fecha, len(items))
        for item, item_time in zip(items, times):
            date_str = item_time.strftime("%Y-%m-%d %H.%M.%S")
            new_basename = build_new_basename(date_str, item["num_id"], user_id, item["ext"])
            folder = item.get("folder") or (os.path.join(manual_root, relpath) if relpath else manual_root)
            old_path = os.path.join(folder, item["filename"])
            new_path = find_unique_filepath(os.path.join(folder, new_basename), folder, ops)
            try:
                ops.rename(old_path, new_path)
                result.renamed_files.append(new_path)
                result.actions.append(FileAction("RENAME", old_path, new_path, date_str, in_library=bool(item.get("folder"))))
            except OSError as exc:
                result.errors.append(f"Error renombrando {item['filename']} -> {os.path.basename(new_path)}: {exc}")


def process_new_manual_files(manual_path, manual_root, relpath, new_user: NewUser, ops, ctx, result) -> None:
    start_date = new_user.start_init
    if not start_date:
        result.warnings.append("Cuenta nueva sin fecha de inicio: no se renombra")
        return
    end_date = ctx.now
    if end_date < start_date:
        result.warnings.append("startNowDate es anterior a la fecha de inicio de la cuenta: se usa la de inicio")
        end_date = start_date
    groups = build_manual_groups(manual_path, set(), ops, result)
    if not groups:
        return
    combined = build_combined_timeline([], groups)
    assign_dates_for_new_entries(combined, start_date, end_date)
    rename_manual_files(combined, manual_root, relpath, ops, ctx, result)


def _relative_dirs(root: str) -> set[str]:
    """Every sub-folder of *root* as a path relative to it, plus ``''`` for the root itself."""

    found = {""}
    for current, dirs, _files in os.walk(root):
        for name in dirs:
            found.add(os.path.relpath(os.path.join(current, name), root))
    return found


def process_renew_tree(
    manual_root: str, library_root: str, ops: FileOps, ctx: TimelineContext, new_user: NewUser, result: TreeResult
) -> TreeResult:
    """Renew: restart an account's rename from the First Post Date.

    Per folder, the files named only by media id (``{id}.ext``) in the library account folder are joined with the
    downloaded ones and renamed together as if the account were new (blocks spread between the first post date and
    ``startNowDate``). Library files are renamed in place; already-named library files are never touched, they only
    make a downloaded copy of the same id a duplicate.
    """

    start = new_user.start_init
    if not start:
        result.warnings.append("Renew sin fecha del primer post: no se renombra")
        return result
    end = ctx.now
    if end < start:
        result.warnings.append("startNowDate es anterior a la fecha del primer post: se usa la del primer post")
        end = start
    folders = _relative_dirs(manual_root) | _relative_dirs(library_root)
    for rel in sorted(folders, key=lambda r: (r.count(os.sep) if r else -1, r.casefold())):
        manual_dir = os.path.join(manual_root, rel) if rel else manual_root
        library_dir = os.path.join(library_root, rel) if rel else library_root
        manual_names = find_media_files(manual_dir) if os.path.isdir(manual_dir) else []
        library_names = find_media_files(library_dir) if os.path.isdir(library_dir) else []
        library_raw = [
            {"filename": name, "num_id": int(m.group(1)), "ext": m.group(2), "folder": library_dir}
            for name in library_names
            if (m := FILENAME_MANUAL_RE.match(name))
        ]
        named = consult_items_from_names(library_names)
        known_ids = {item.num_id for item in named} | {item["num_id"] for item in library_raw}
        downloaded = rename_duplicate_manual_files(manual_names, known_ids, manual_dir, ops, result)
        if named and (library_raw or downloaded):
            result.warnings.append(
                f"'{rel or '.'}': la biblioteca ya tiene {len(named)} ficheros renombrados; Renew no los toca "
                "ni los usa como referencia de fechas"
            )
        groups = group_manual_files_by_prefix(downloaded + library_raw)
        if not groups:
            continue
        combined = build_combined_timeline([], groups)
        assign_dates_for_new_entries(combined, start, end)
        rename_manual_files(combined, manual_root, rel, ops, ctx, result)
    return result


def _id_only_names(folder: str) -> list[str]:
    return [n for n in find_media_files(folder) if FILENAME_MANUAL_RE.match(n)]


def _treat_folder_as_new(manual_path, manual_root, relpath, raw_lib, start: datetime, ops, ctx, result, policy) -> None:
    """Downloaded + library id-only files are dated as a new account from *start*; the owner id comes from the policy."""

    from ig_orchestrator.renaming.owner_id import is_valid_owner_id

    if not is_valid_owner_id(policy.owner_id):
        result.warnings.append(
            f"Carpeta '{policy.folder_label(relpath)}': no se puede tratar como nueva, "
            "la cuenta no tiene un Owner Id valido"
        )
        return
    end = ctx.now if ctx.now >= start else start
    raw_ids = {item["num_id"] for item in raw_lib}
    downloaded = rename_duplicate_manual_files(find_media_files(manual_path), raw_ids, manual_path, ops, result)
    groups = group_manual_files_by_prefix(downloaded + raw_lib)
    if not groups:
        return
    combined = build_combined_timeline([], groups)
    assign_dates_for_new_entries(combined, start, end)
    saved = (ctx.forced_user_id, ctx.flag_new)
    ctx.forced_user_id, ctx.flag_new = policy.owner_id, True
    try:
        rename_manual_files(combined, manual_root, relpath, ops, ctx, result)
    finally:
        ctx.forced_user_id, ctx.flag_new = saved


def process_folder_tree(
    manual_root: str,
    provider: ConsultProvider,
    ops: FileOps,
    ctx: TimelineContext,
    new_user: NewUser | None,
    result: TreeResult | None = None,
    relpath: str = "",
    policy: FolderPolicy | None = None,
) -> TreeResult:
    """Rename one folder and its sub-folders.

    * Dated reference files exist (case 2): downloads and the library's id-only files are interleaved by media id.
    * No dated reference (cases 1 and 3, or the folder is missing): the folder needs a start date chosen by the
      user (``policy.start_dates``); without it the files are left untouched and reported in ``result.pending``.
    """

    policy = policy or FolderPolicy()
    result = result if result is not None else TreeResult()
    manual_path = os.path.join(manual_root, relpath) if relpath else manual_root
    if not os.path.isdir(manual_path):
        return result

    consult = provider.items(relpath)
    raw_lib = provider.raw_items(relpath) if hasattr(provider, "raw_items") else []
    name = policy.folder_label(relpath)
    flag_new = ctx.flag_new and new_user is not None
    if not consult:
        if flag_new:
            if consult is None:
                result.warnings.append(f"No existe la carpeta de referencia '{name}'")
            process_new_manual_files(manual_path, manual_root, relpath, new_user, ops, ctx, result)
        else:
            _undated_folder(manual_path, manual_root, relpath, raw_lib, provider, ops, ctx, result, policy)
    else:
        consult_ids = {item.num_id for item in consult} | {item["num_id"] for item in raw_lib}
        downloaded = rename_duplicate_manual_files(find_media_files(manual_path), consult_ids, manual_path, ops, result)
        groups = group_manual_files_by_prefix(downloaded + raw_lib)
        if raw_lib and groups:
            result.warnings.append(
                f"Carpeta '{name}': {len(raw_lib)} ficheros solo con media id en la biblioteca se renombran "
                "intercalados entre los ya renombrados, por orden de media id"
            )
        if groups:
            combined = build_combined_timeline(consult, groups)
            assign_dates_to_manual_tuples(combined, ctx)
            rename_manual_files(combined, manual_root, relpath, ops, ctx, result)

    try:
        for entry in os.listdir(manual_path):
            if entry in (".", ".."):
                continue
            if os.path.isdir(os.path.join(manual_path, entry)):
                process_folder_tree(
                    manual_root, provider, ops, ctx, new_user, result,
                    os.path.join(relpath, entry) if relpath else entry, policy,
                )
    except OSError as exc:
        result.errors.append(f"Error procesando subcarpetas de {manual_path}: {exc}")
    return result


def _undated_folder(manual_path, manual_root, relpath, raw_lib, provider, ops, ctx, result, policy) -> None:
    """Cases 1 and 3: no dated reference. Use the user's start date or ask for one (never rename blindly)."""

    from ig_orchestrator.renaming.suggest import suggest_start_date

    waiting = [os.path.join(manual_path, n) for n in _id_only_names(manual_path)]
    waiting += [os.path.join(item["folder"], item["filename"]) for item in raw_lib]
    if not waiting:
        return
    name = policy.folder_label(relpath)
    chosen = policy.start_dates.get(relpath)
    if chosen:
        try:
            start = datetime.strptime(chosen, "%Y-%m-%d")
        except ValueError:
            result.warnings.append(f"Carpeta '{name}': la fecha de inicio '{chosen}' no es valida (AAAA-MM-DD)")
        else:
            _treat_folder_as_new(manual_path, manual_root, relpath, raw_lib, start, ops, ctx, result, policy)
            return
    detail = getattr(provider, "diagnose", lambda _rel: "")(relpath)
    reason = f"La carpeta de referencia '{name}' no tiene ficheros con fecha en el nombre" + (f" ({detail})" if detail else "")
    suggested, source = suggest_start_date(waiting)
    result.pending.append(PendingFolder(relpath, name, len(waiting), suggested, source, reason))
    result.warnings.append(f"{reason}: hace falta una fecha de inicio para renombrar sus {len(waiting)} ficheros")
