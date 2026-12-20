"""feat-uc2-34: the status of an account follows the folder it is already in."""

from __future__ import annotations

from pathlib import Path

import pytest

from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.library.account_lifecycle import AccountLifecycleService
from ig_orchestrator.library.scanner import ACCOUNT, ALL, LibraryScanner, accept_finding

SQL = Path(__file__).resolve().parents[2] / "inst_sync" / "sql" / "003_status_follows_folder.sql"

# username: (parent folder, status before, favorite, status after)
CASES = {
    "arch_del": ("00.MODELS\\Ana-Deleted", "ARCHIVED", 0, "DELETED"),
    "hidden_del": ("09.DELETED", "DISABLED", 1, "DELETED"),
    "nested_del": ("09.DELETED\\Ana", "ENABLED", 0, "DELETED"),
    "arch_inact": ("00.MODELS\\Ana-Inactive", "ARCHIVED", 0, "INACTIVE"),
    "active_inact": ("05.INACTIVE", "ENABLED", 1, "INACTIVE"),
    "both": ("00.MODELS\\Ana-Inactive\\x-Deleted", "ENABLED", 0, "DELETED"),
    "deleted_in_inactive": ("05.INACTIVE", "DELETED", 0, "DELETED"),
    "marked_outside": ("00.MODELS\\Ana", "INACTIVE", 0, "INACTIVE"),
    "own_name_suffix-Deleted": ("00.MODELS", "ENABLED", 0, "ENABLED"),
}


@pytest.fixture()
def env(tmp_path: Path):
    lib = tmp_path / "lib"
    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    conn.execute("UPDATE path_roots SET path = ? WHERE code = 'LIBRARY'", (str(lib),))
    for name, (parent, status, favorite, _after) in CASES.items():
        rel = f"{parent}\\{name}"
        folder = lib.joinpath(*rel.split("\\"))
        folder.mkdir(parents=True)
        (folder / "a.jpg").write_bytes(b"x")
        conn.execute(
            "INSERT INTO catalog_accounts (username, status_id, is_favorite, created_at, updated_at, rel_path)"
            " VALUES (?, (SELECT id FROM catalog_account_statuses WHERE code = ?), ?,"
            " '2026-01-01T00:00:00', '2026-01-01T00:00:00', ?)",
            (name, status, favorite, rel),
        )
    conn.commit()
    yield conn, lib
    conn.close()


def rows(conn) -> dict[str, tuple[str, int, bool]]:
    return {
        r[0]: (r[1], r[2], r[3] is not None)
        for r in conn.execute(
            "SELECT a.username, s.code, a.is_favorite, a.deleted_at FROM catalog_accounts a"
            " JOIN catalog_account_statuses s ON s.id = a.status_id"
        )
    }


def expected() -> dict[str, tuple[str, int, bool]]:
    result = {}
    for name, (_parent, before, favorite, after) in CASES.items():
        newly_deleted = after == "DELETED" and before != "DELETED"
        result[name] = (after, 0 if newly_deleted else favorite, newly_deleted)
    return result


def journal(conn) -> list[tuple[str, str, int]]:
    return sorted(
        tuple(r)
        for r in conn.execute(
            "SELECT a.username, l.kind, l.prev_status_id FROM account_lifecycle l"
            " JOIN catalog_accounts a ON a.id = l.account_id"
        )
    )


def test_align_follows_folder_and_is_idempotent(env) -> None:
    conn, _lib = env
    service = AccountLifecycleService(conn)

    fixes = service.align_statuses()

    assert len(fixes) == 6 and rows(conn) == expected()
    assert len(journal(conn)) == 6
    assert service.align_statuses() == [] and service.align_statuses([]) == []


def test_inst_sync_sql_matches_the_service(env) -> None:
    conn, _lib = env
    script = SQL.read_text(encoding="utf-8")

    conn.executescript(script)
    first = journal(conn)
    conn.executescript(script)

    assert rows(conn) == expected() and journal(conn) == first and len(first) == 6
    assert AccountLifecycleService(conn).find_status_mismatches() == []


def test_full_scan_applies_the_rule_and_reports_it(env) -> None:
    conn, _lib = env

    report = LibraryScanner(conn).scan(ALL)

    assert len(report.status_fixes) == 6 and rows(conn) == expected()
    assert "6 estados corregidos" in report.summary()


def test_account_scan_only_touches_that_account(env) -> None:
    conn, _lib = env
    account_id = conn.execute("SELECT id FROM catalog_accounts WHERE username = 'arch_del'").fetchone()[0]

    report = LibraryScanner(conn).scan(ACCOUNT, account_id=account_id)

    assert [f.username for f in report.status_fixes] == ["arch_del"]
    assert rows(conn)["arch_inact"][0] == "ARCHIVED"


def test_accepted_new_folder_takes_the_status_of_its_folder(env) -> None:
    conn, lib = env
    folder = lib / "09.DELETED" / "brand_new"
    folder.mkdir()
    (folder / "a.jpg").write_bytes(b"x")
    report = LibraryScanner(conn).scan(ALL)
    assert [f.kind for f in report.findings] == ["NEW_FOLDER"]
    finding_id = conn.execute("SELECT id FROM scan_findings WHERE resolved = 0").fetchone()[0]

    message = accept_finding(conn, finding_id)

    assert rows(conn)["brand_new"][0] == "DELETED" and "eliminada" in message
