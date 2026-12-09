"""Which packages of the exchange folder are new, and cleanup of the imported ones (feat-gui-36).

Importing a package removes its data (unless «keep source» is on) and leaves ``manifest.json`` +
``imported.json``; the listing keeps showing it forever. This module tells which ones are done
(``imported.json`` on disk or ``exchange_imports`` in this instance's database) and removes the
ones that no longer hold data. Disk work: call it from a worker thread.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from ig_orchestrator.exchange.inbox_scan import long_path
from ig_orchestrator.exchange.manifest import MANIFEST_NAME, PARTIAL_SUFFIX, PackageInfo


@dataclass(slots=True)
class CleanupPlan:
    """``removable`` is imported and holds no data; ``with_data`` is imported but still has files."""

    removable: list[PackageInfo] = field(default_factory=list)
    with_data: list[PackageInfo] = field(default_factory=list)


def imported_package_ids(conn: sqlite3.Connection) -> set[str]:
    """Package ids this instance has already imported (``exchange_imports``)."""

    try:
        return {str(row[0]) for row in conn.execute("SELECT package_id FROM exchange_imports")}
    except sqlite3.Error:
        return set()


def imported_revisions(conn: sqlite3.Connection) -> dict[str, int]:
    """``{package_id: revision this instance imported}`` (feat-gui-38)."""

    try:
        return {str(r[0]): int(r[1] or 1) for r in conn.execute("SELECT package_id, revision FROM exchange_imports")}
    except sqlite3.Error:
        return {}


def is_package_imported(package: PackageInfo, imported_ids: set[str]) -> bool:
    return package.imported or bool(package.package_id and package.package_id in imported_ids)


def is_package_updated(
    package: PackageInfo, imported_ids: set[str], revisions: dict[str, int] | None = None
) -> bool:
    """Imported before, but the package now holds a newer revision (an account was added to it)."""

    if package.problem or not is_package_imported(package, imported_ids):
        return False
    db_revision = (revisions or {}).get(package.package_id)
    if db_revision is None and package.imported_revision == 0:
        db_revision = 1  # known only by the database (no marker): revision 1 was imported
    return package.update_available(db_revision)


def filter_new_packages(
    packages: list[PackageInfo], imported_ids: set[str], revisions: dict[str, int] | None = None
) -> list[PackageInfo]:
    """Packages not imported yet or updated since (broken or incomplete ones stay visible)."""

    return [
        p
        for p in packages
        if not is_package_imported(p, imported_ids) or is_package_updated(p, imported_ids, revisions)
    ]


def package_has_data(package: PackageInfo) -> bool:
    """True when any file listed in the manifest is still inside the package."""

    for entry in package.manifest.get("files", []):
        target = package.path / Path(*str(entry.get("path", "")).split("/"))
        if os.path.exists(long_path(target)):
            return True
    return False


def plan_cleanup(
    packages: list[PackageInfo], imported_ids: set[str], revisions: dict[str, int] | None = None
) -> CleanupPlan:
    plan = CleanupPlan()
    for package in packages:
        if package.problem or not is_package_imported(package, imported_ids):
            continue
        if is_package_updated(package, imported_ids, revisions):
            continue  # a newer revision still waits to be imported
        (plan.with_data if package_has_data(package) else plan.removable).append(package)
    return plan


def remove_packages(packages: list[PackageInfo]) -> tuple[int, list[str]]:
    """Delete the package folders; returns ``(removed, errors)``.

    Only folders that still hold a ``manifest.json`` (a real package) and are not ``.partial``.
    """

    removed = 0
    errors: list[str] = []
    for package in packages:
        path = package.path
        if path.name.endswith(PARTIAL_SUFFIX) or not os.path.isfile(long_path(path / MANIFEST_NAME)):
            errors.append(f"{path.name}: no es un paquete")
            continue
        try:
            shutil.rmtree(long_path(path))
            removed += 1
        except OSError as exc:
            errors.append(f"{path.name}: {exc}")
    return removed, errors
