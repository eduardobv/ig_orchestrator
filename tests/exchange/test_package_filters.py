from __future__ import annotations

import json
from pathlib import Path

from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.exchange.manifest import IMPORTED_NAME, MANIFEST_NAME, read_package, scan_packages
from ig_orchestrator.exchange.package_filters import (
    filter_new_packages,
    imported_package_ids,
    is_package_imported,
    plan_cleanup,
    remove_packages,
)


def make_package(root: Path, name: str, package_id: str, *, imported: bool = False, data: bool = False):
    folder = root / name
    folder.mkdir(parents=True)
    files = []
    if data:
        (folder / "data" / "alice").mkdir(parents=True)
        (folder / "data" / "alice" / "a.jpg").write_bytes(b"x")
        files = [{"path": "data/alice/a.jpg", "size": 1}]
    manifest = {
        "format": "ig_orchestrator.batch_result",
        "format_version": "1",
        "package_id": package_id,
        "min_reader_version": "3.6.0",
        "source": {"instance": "inst1"},
        "batches": [{"batch_name": "b", "accounts": []}],
        "files": files,
    }
    (folder / MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    if imported:
        (folder / IMPORTED_NAME).write_text("{}", encoding="utf-8")
    return read_package(folder)


def test_filter_new_hides_marker_and_database_imports(tmp_path: Path) -> None:
    new = make_package(tmp_path, "new", "p_new")
    marked = make_package(tmp_path, "marked", "p_marked", imported=True)
    in_db = make_package(tmp_path, "indb", "p_db")
    broken = tmp_path / "broken.partial"
    broken.mkdir()
    packages = scan_packages(tmp_path)

    visible = filter_new_packages(packages, {"p_db"})

    names = {p.path.name for p in visible}
    assert names == {"new", "broken.partial"}  # incomplete packages stay visible
    assert is_package_imported(marked, set()) and is_package_imported(in_db, {"p_db"})
    assert not is_package_imported(new, {"p_db"})


def test_cleanup_only_removes_imported_without_data(tmp_path: Path) -> None:
    make_package(tmp_path, "done", "p1", imported=True)
    make_package(tmp_path, "kept", "p2", imported=True, data=True)
    make_package(tmp_path, "fresh", "p3", data=True)
    packages = scan_packages(tmp_path)

    plan = plan_cleanup(packages, set())

    assert [p.path.name for p in plan.removable] == ["done"]
    assert [p.path.name for p in plan.with_data] == ["kept"]
    removed, errors = remove_packages(plan.removable)
    assert (removed, errors) == (1, [])
    assert not (tmp_path / "done").exists()
    assert (tmp_path / "kept").exists() and (tmp_path / "fresh").exists()


def test_remove_refuses_folders_without_manifest(tmp_path: Path) -> None:
    package = make_package(tmp_path, "done", "p1", imported=True)
    (package.path / MANIFEST_NAME).unlink()

    removed, errors = remove_packages([package])

    assert removed == 0 and errors and package.path.exists()


def test_imported_package_ids_reads_exchange_imports(tmp_path: Path) -> None:
    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    with connect(db) as conn:
        conn.execute(
            "INSERT INTO exchange_imports (package_id, source_instance, batch_id, imported_at, files, bytes)"
            " VALUES ('abc', 'inst1', NULL, '2026-01-01', 0, 0)"
        )
        conn.commit()
        assert imported_package_ids(conn) == {"abc"}
