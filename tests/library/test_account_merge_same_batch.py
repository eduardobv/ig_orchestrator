"""Merging two accounts that are in the same batch, and removing the leftover of a failed merge."""

from __future__ import annotations

from pathlib import Path

import pytest

from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.exchange.result_import import ImportResult, _resolve_account
from ig_orchestrator.library.account_rename import AccountRenameService
from ig_orchestrator.library.fsops import FsOperationService, FsOpsError
from ig_orchestrator.library.fsops_plan import OpType, Plan, Step

NOW = "2026-01-01T00:00:00"
URLS = ("https://www.instagram.com/p/AAA/", "https://www.instagram.com/p/BBB/")


def build(tmp_path: Path):
    """``09.DELETED\\oldname`` and ``02.NEWS\\newname`` share an id and are both in one batch."""

    lib = tmp_path / "lib"
    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    conn.execute("UPDATE path_roots SET path = ? WHERE code = 'LIBRARY'", (str(lib),))
    ids = {}
    for name, category, status in (("oldname", "09.DELETED", "ARCHIVED"), ("newname", "02.NEWS", "ENABLED")):
        (lib / category / name).mkdir(parents=True)
        (lib / category / name / f"{name}.jpg").write_bytes(name.encode())
        fs = FsOperationService(conn)
        fs.ensure_folder_rows("")
        fs.ensure_folder_rows(category)
        ids[name] = conn.execute(
            "INSERT INTO catalog_accounts (username, instagram_user_id, folder_id, status_id, posts_count,"
            " created_at, updated_at, rel_path) VALUES (?, '5', ?,"
            " (SELECT id FROM catalog_account_statuses WHERE code = ?), 1, ?, ?, ?)",
            (name, fs.folder_id_for_rel(category), status, NOW, NOW, f"{category}\\{name}"),
        ).lastrowid
    batch = conn.execute(
        "INSERT INTO batches (name, schema_version, status_id, start_date, created_at, updated_at)"
        " VALUES ('b', '1.0', (SELECT id FROM batch_statuses WHERE code = 'COMPLETED'), ?, ?, ?)", (NOW, NOW, NOW)
    ).lastrowid
    rows = {}
    for order, (name, status) in enumerate((("newname", "PENDING"), ("oldname", "COMPLETED")), start=1):
        rows[name] = conn.execute(
            "INSERT INTO batch_accounts (batch_id, catalog_account_id, status_id, sort_order, created_at, updated_at)"
            " VALUES (?, ?, (SELECT id FROM batch_account_statuses WHERE code = ?), ?, ?, ?)",
            (batch, ids[name], status, order, NOW, NOW),
        ).lastrowid
        for url in URLS:
            conn.execute(
                "INSERT INTO batch_urls (batch_account_id, url, publication_type_id, source_id, status_id,"
                " created_at, updated_at) VALUES (?, ?, 1, 1,"
                " (SELECT id FROM batch_url_statuses WHERE code = ?), ?, ?)",
                (rows[name], url, status, NOW, NOW),
            )
    conn.commit()
    return conn, lib, ids, rows


def usernames(conn) -> list[str]:
    return [r[0] for r in conn.execute("SELECT username FROM catalog_accounts ORDER BY username")]


def batch_state(conn):
    accounts = conn.execute(
        "SELECT ba.id, ba.catalog_account_id, s.code FROM batch_accounts ba"
        " JOIN batch_account_statuses s ON s.id = ba.status_id"
    ).fetchall()
    urls = conn.execute(
        "SELECT bu.batch_account_id, bu.url, s.code FROM batch_urls bu"
        " JOIN batch_url_statuses s ON s.id = bu.status_id ORDER BY bu.url"
    ).fetchall()
    return [tuple(r) for r in accounts], [tuple(r) for r in urls]


def test_merge_keeps_the_completed_copy_of_urls_repeated_in_the_same_batch(tmp_path: Path) -> None:
    conn, lib, ids, rows = build(tmp_path)
    service = AccountRenameService(conn)

    service.execute(service.plan_rename(ids["oldname"], "newname", survivor="new"))

    assert usernames(conn) == ["newname"]
    accounts, urls = batch_state(conn)
    assert accounts == [(rows["newname"], ids["newname"], "COMPLETED")]
    assert urls == [(rows["newname"], url, "COMPLETED") for url in URLS]
    assert (lib / "02.NEWS" / "newname" / "oldname.jpg").exists()
    assert not (lib / "09.DELETED" / "oldname").exists()


def test_database_failure_puts_the_folders_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    conn, lib, ids, _rows = build(tmp_path)
    service = AccountRenameService(conn)

    def boom(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(service, "_apply_db", boom)

    with pytest.raises(FsOpsError, match="boom"):
        service.execute(service.plan_rename(ids["oldname"], "newname", survivor="new"))

    assert (lib / "09.DELETED" / "oldname" / "oldname.jpg").exists()
    assert not (lib / "02.NEWS" / "newname" / "oldname.jpg").exists()
    rel = conn.execute("SELECT rel_path FROM catalog_accounts WHERE id = ?", (ids["oldname"],)).fetchone()[0]
    assert rel == "09.DELETED\\oldname"


def leave_half_merged(conn, ids) -> None:
    """The state the old code left behind: folders merged on disk, both catalog rows still there."""

    plan = Plan("merge")
    plan.steps.append(Step(OpType.MERGE_DIR, "09.DELETED\\oldname", "02.NEWS\\newname", ids["oldname"]))
    conn.execute("UPDATE catalog_accounts SET rel_path = NULL WHERE id = ?", (ids["oldname"],))
    conn.commit()
    FsOperationService(conn).execute(plan)


def test_leftover_of_a_merge_can_be_removed_from_the_catalog(tmp_path: Path) -> None:
    conn, _lib, ids, rows = build(tmp_path)
    leave_half_merged(conn, ids)
    service = AccountRenameService(conn)

    plan = service.plan_remove_leftover(ids["oldname"])
    assert not plan.plan.blocking
    service.execute(plan)

    assert usernames(conn) == ["newname"]
    assert batch_state(conn)[0] == [(rows["newname"], ids["newname"], "COMPLETED")]
    assert conn.execute("SELECT posts_count FROM catalog_accounts").fetchone()[0] == 1  # not added twice
    assert service.resolve_alias("oldname") == [(ids["newname"], "newname")]


def test_leftover_removal_needs_the_folder_to_be_gone(tmp_path: Path) -> None:
    conn, _lib, ids, _rows = build(tmp_path)

    plan = AccountRenameService(conn).plan_remove_leftover(ids["oldname"])

    assert [c.code for c in plan.plan.blocking] == ["FOLDER_ON_DISK"]
    assert not plan.can_execute


def test_leftover_removal_needs_a_previous_merge(tmp_path: Path) -> None:
    conn, lib, ids, _rows = build(tmp_path)
    (lib / "09.DELETED" / "oldname" / "oldname.jpg").unlink()
    (lib / "09.DELETED" / "oldname").rmdir()

    plan = AccountRenameService(conn).plan_remove_leftover(ids["oldname"])

    assert [c.code for c in plan.plan.blocking] == ["NOT_MERGED"]


def test_import_prefers_the_same_username_among_accounts_sharing_an_id(tmp_path: Path) -> None:
    conn, _lib, ids, _rows = build(tmp_path)

    same_name = _resolve_account(conn, {"username": "newname", "instagram_user_id": "5"}, ImportResult.__new__(ImportResult))

    assert same_name == ids["newname"]


def test_import_prefers_a_living_account_when_no_name_matches(tmp_path: Path) -> None:
    conn, _lib, ids, _rows = build(tmp_path)
    result = type("Result", (), {"warnings": []})()

    assert _resolve_account(conn, {"username": "third", "instagram_user_id": "5"}, result) == ids["newname"]
