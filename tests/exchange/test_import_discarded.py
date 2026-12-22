"""Discarded media brought from another instance goes to the viewer's trash (feat-uc4-9)."""

from __future__ import annotations

from pathlib import Path

from test_publish_import import main, publish, worker, write_files  # noqa: F401  (fixtures)

from ig_orchestrator.db.discarded import Discard, DiscardedRepository
from ig_orchestrator.exchange.inbox_scan import scan_exchange
from ig_orchestrator.exchange.manifest import read_package
from ig_orchestrator.exchange.pull import copied_files, execute_pull, plan_pull
from ig_orchestrator.exchange.result_import import import_package
from ig_orchestrator.media_viewer.arrivals import sweep_files
from ig_orchestrator.media_viewer.trash import TrashService

GONE = "3512345678901234567.jpg"
KEPT = "3512345678901234999.jpg"


def discard(conn, name: str, username: str = "alice") -> None:
    DiscardedRepository(conn).add([Discard(username, "post", name.partition(".")[0], name, "old/1")])


def test_package_import_trashes_the_discarded_files(worker, main) -> None:  # noqa: F811
    write_files(worker[1], {"alice": {GONE: b"g", KEPT: b"k"}})
    published = publish(worker, mode="COPY")
    conn, working = main
    discard(conn, GONE)

    result = import_package(conn, read_package(published.path), working)

    assert result.ok and result.discarded == 1 and "papelera" in result.summary()
    assert not (working / "alice" / GONE).exists() and (working / "alice" / KEPT).exists()
    trash = TrashService(working, discards=DiscardedRepository(conn))
    assert [i.original for i in trash.items()] == [f"alice/{GONE}"]
    assert trash.restore([trash.items()[0].ref]).restored
    assert not DiscardedRepository(conn).is_discarded(GONE.partition(".")[0])


def test_pull_only_touches_what_it_copied(main, tmp_path: Path) -> None:  # noqa: F811
    conn, working = main
    source = tmp_path / "remote"
    write_files(source, {"alice": {GONE: b"g", KEPT: b"k"}})
    write_files(working, {"alice": {KEPT: b"k"}})  # already here: identical, skipped
    discard(conn, GONE)
    discard(conn, KEPT)
    plan = plan_pull(scan_exchange(source, stable_seconds=0), working)
    execute_pull(plan)

    moved = sweep_files(conn, copied_files(plan), working)

    assert moved == [working / "alice" / GONE] and (working / "alice" / KEPT).exists()
