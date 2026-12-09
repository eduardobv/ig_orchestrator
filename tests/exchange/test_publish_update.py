from __future__ import annotations

import json
import shutil
from pathlib import Path

from test_publish_import import add_batch, main, publish, worker, write_files  # noqa: F401  (fixtures)

from ig_orchestrator.exchange.manifest import read_package, scan_packages
from ig_orchestrator.exchange.package_filters import filter_new_packages, imported_revisions, plan_cleanup
from ig_orchestrator.exchange.publish_update import find_published_package, update_published_package
from ig_orchestrator.exchange.result_import import import_package


def _complete_more(conn, working: Path, batch_id: int) -> None:
    """INST1 completes 2 more URLs of alice after the batch was published (files land in the folder)."""

    ba = conn.execute(
        "SELECT ba.id FROM batch_accounts ba JOIN catalog_accounts a ON a.id = ba.catalog_account_id"
        " WHERE ba.batch_id = ? AND a.username = 'alice'", (batch_id,)).fetchone()[0]
    conn.execute(
        "UPDATE batch_urls SET status_id = (SELECT id FROM batch_url_statuses WHERE code = 'COMPLETED')"
        " WHERE batch_account_id = ? AND url LIKE '%stories%'", (ba,))
    conn.commit()
    write_files(working, {"alice": {"story/s2.mp4": b"4" * 40, "a2.jpg": b"5" * 5}})


def test_update_adds_only_new_files_and_bumps_revision(worker) -> None:  # noqa: F811
    conn, working, exchange, batch_id = worker
    published = publish(worker)
    _complete_more(conn, working, batch_id)
    package = find_published_package(conn, batch_id)
    assert package is not None and package.revision == 1

    result = update_published_package(conn, package, "alice", working, mode="MOVE")

    assert result.ok and result.revision == 2 and result.files == 2 and result.bytes == 45
    assert "ha sido agregada al package" in result.message()
    assert (published.path / "data/alice/story/s2.mp4").read_bytes() == b"4" * 40
    assert not (working / "alice").exists()  # MOVE consumed the new files
    info = read_package(published.path)
    assert info.problem == "" and info.revision == 2
    account = next(a for a in info.manifest["batches"][0]["accounts"] if a["username"] == "alice")
    assert account["updated_revision"] == 2 and account["files"] == {"count": 4, "bytes": 75}
    assert {u["status"] for u in account["urls"]} == {"COMPLETED"}
    assert sorted(f.get("rev", 1) for f in info.manifest["files"]) == [1, 1, 1, 2, 2]
    row = conn.execute("SELECT revision, files FROM exchange_publications").fetchone()
    assert (row["revision"], row["files"]) == (2, 5)


def test_update_without_new_files_changes_nothing(worker) -> None:  # noqa: F811
    conn, working, exchange, batch_id = worker
    published = publish(worker, mode="COPY")  # sources stay: all of them are already in the package
    package = find_published_package(conn, batch_id)

    result = update_published_package(conn, package, "alice", working, mode="COPY")

    assert not result.ok and result.nothing_new
    assert read_package(published.path).revision == 1


def test_update_cut_leaves_manifest_and_no_orphans(worker, monkeypatch) -> None:  # noqa: F811
    from ig_orchestrator.exchange import publish_update as module

    conn, working, exchange, batch_id = worker
    published = publish(worker)
    _complete_more(conn, working, batch_id)
    package = find_published_package(conn, batch_id)
    real = module._copy_verified
    calls = {"n": 0}

    def flaky(source, destination, size):
        calls["n"] += 1
        if calls["n"] == 2:
            raise OSError("network down")
        real(source, destination, size)

    monkeypatch.setattr(module, "_copy_verified", flaky)

    result = update_published_package(conn, package, "alice", working, mode="MOVE")

    assert not result.ok and "network down" in result.error
    assert read_package(published.path).revision == 1
    assert not (published.path / "data/alice/story/s2.mp4").exists() and not (published.path / "data/alice/a2.jpg").exists()
    assert (working / "alice/story/s2.mp4").exists()  # sources untouched


def test_main_imports_only_the_delta_as_an_update(worker, main) -> None:  # noqa: F811
    wconn, wworking, exchange, batch_id = worker
    mconn, mworking = main
    published = publish(worker)
    first = import_package(mconn, read_package(published.path), mworking)
    assert first.ok and not first.is_update
    mconn.execute("UPDATE batch_accounts SET renamed_at = '2026-10-11T00:00:00'")
    mconn.commit()
    (mworking / "alice/story/s1.mp4").unlink()  # MAIN already worked with revision 1 files
    _complete_more(wconn, wworking, batch_id)
    update_published_package(wconn, find_published_package(wconn, batch_id), "alice", wworking, mode="MOVE")

    package = read_package(published.path)
    assert package.update_available(1) and package.imported
    result = import_package(mconn, package, mworking)

    assert result.ok and result.is_update and result.updated_accounts == ["alice"] and result.revision == 2
    assert "Actualizado el package" in result.summary() and "@alice" in result.summary()
    assert (mworking / "alice/story/s2.mp4").exists() and (mworking / "alice/a2.jpg").exists()
    assert not (mworking / "alice/story/s1.mp4").exists()  # revision 1 files are not brought again
    assert mconn.execute("SELECT COUNT(*) FROM batches").fetchone()[0] == 1
    status = mconn.execute("SELECT status FROM url_jobs WHERE url LIKE '%stories%'").fetchone()[0]
    assert status == "COMPLETED"
    renamed = {r[0]: r[1] for r in mconn.execute(
        "SELECT a.username, ba.renamed_at FROM batch_accounts ba JOIN catalog_accounts a"
        " ON a.id = ba.catalog_account_id")}
    assert renamed["alice"] is None and renamed["newgirl"] is not None  # only the updated account reopens
    assert mconn.execute("SELECT revision FROM exchange_imports").fetchone()[0] == 2
    again = import_package(mconn, read_package(published.path), mworking)
    assert again.ok and again.skipped_duplicate  # same revision: nothing to do


def test_updated_package_counts_as_new_and_is_not_cleaned(worker, main) -> None:  # noqa: F811
    wconn, wworking, exchange, batch_id = worker
    mconn, mworking = main
    published = publish(worker)
    import_package(mconn, read_package(published.path), mworking, keep_source=True)
    ids = {read_package(published.path).package_id}
    assert filter_new_packages(scan_packages(exchange), ids, imported_revisions(mconn)) == []

    _complete_more(wconn, wworking, batch_id)
    update_published_package(wconn, find_published_package(wconn, batch_id), "alice", wworking, mode="MOVE")

    packages = scan_packages(exchange)
    assert len(filter_new_packages(packages, ids, imported_revisions(mconn))) == 1
    assert plan_cleanup(packages, ids, imported_revisions(mconn)).removable == []


def test_find_published_package_ignores_missing_or_unpublished(worker) -> None:  # noqa: F811
    conn, working, exchange, batch_id = worker
    assert find_published_package(conn, batch_id) is None
    published = publish(worker)
    assert find_published_package(conn, batch_id).path == published.path
    shutil.rmtree(published.path)
    assert find_published_package(conn, batch_id) is None
    assert json.loads(conn.execute("SELECT batch_ids FROM exchange_publications").fetchone()[0]) == [batch_id]
