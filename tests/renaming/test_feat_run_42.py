"""feat-run-42: owner id rules, rename blockers (user decides), forced new, selective rename."""

from __future__ import annotations

import pytest

from ig_orchestrator.renaming import NewAccountSpec, RenameJob
from ig_orchestrator.renaming.owner_id import is_valid_owner_id, owner_id_problem
from tests.renaming.test_service import NOW, NOWSTR, env, names, raw  # noqa: F401


@pytest.mark.parametrize("value,ok", [("123", True), ("", False), ("12 3", False), ("abc", False), ("12a", False), ("١٢٣", False), ("https://x", False)])
def test_owner_id_must_be_digits_only(value: str, ok: bool) -> None:
    assert is_valid_owner_id(value) is ok
    assert (owner_id_problem(value) is None) is ok


def _new_folder(downloads, name="newgirl"):
    (downloads / name).mkdir()
    for i in range(3):
        (downloads / name / raw(2 + i)).write_bytes(b"d")


def test_invalid_owner_id_blocks_and_unaccepted_account_is_not_touched(env) -> None:
    service, conn, lib, downloads = env
    _new_folder(downloads)
    (downloads / "alice").rename(downloads.parent / "aside")
    spec = NewAccountSpec("newgirl", "abc!", "2025-12-14", str(lib / "00.MODELS"))
    preview = service.preview(RenameJob(str(downloads), NOWSTR, (spec,)), seed=1, now=NOW)
    assert [p.username for p in preview.blocked] == ["newgirl"]
    result = service.run(preview)
    assert result.accounts[0].status == "SKIPPED"
    assert len(names(downloads / "newgirl")) == 3 and not (lib / "00.MODELS" / "newgirl").exists()


def test_accepted_blocked_account_is_only_moved_without_renaming_or_registering(env) -> None:
    service, conn, lib, downloads = env
    _new_folder(downloads)
    (downloads / "alice").rename(downloads.parent / "aside")
    spec = NewAccountSpec("newgirl", "", "2025-12-14", str(lib / "00.MODELS"))
    job = RenameJob(str(downloads), NOWSTR, (spec,))
    preview = service.preview(job, seed=1, now=NOW)
    job.move_only_usernames = ("newgirl",)
    result = service.run(preview)
    assert result.accounts[0].moved and result.accounts[0].renamed == 0
    assert sorted(names(lib / "00.MODELS" / "newgirl")) == sorted(raw(2 + i) for i in range(3))
    assert conn.execute("SELECT 1 FROM catalog_accounts WHERE username = 'newgirl'").fetchone() is None


def test_force_new_renames_a_registered_account_as_new(env) -> None:
    service, conn, lib, downloads = env
    spec = NewAccountSpec("alice", "5000", "2025-01-01", str(lib / "00.MODELS"))
    plain = service.preview(RenameJob(str(downloads), NOWSTR, (spec,)), seed=1, now=NOW)
    assert plain.accounts[0].status == "SKIPPED" and "ya esta registrada" in plain.accounts[0].reason
    forced = service.preview(RenameJob(str(downloads), NOWSTR, (spec,), force_new=True), seed=1, now=NOW)
    plan = forced.accounts[0]
    assert plan.status == "NEW" and not plan.blockers and plan.renamed + plan.duplicated == 3
    result = service.run(forced)
    assert result.accounts[0].status == "NEW" and result.accounts[0].moved
    assert conn.execute("SELECT COUNT(*) FROM catalog_accounts WHERE username = 'alice'").fetchone()[0] == 1
    assert all(f.endswith("_5000_manual.jpg") or "_duplicated" in f or f.startswith("2025") for f in names(lib / "00.MODELS" / "alice"))


def test_only_selected_accounts_are_renamed(env) -> None:
    service, _conn, _lib, downloads = env
    (downloads / "other").mkdir()
    (downloads / "other" / raw(1)).write_bytes(b"d")
    preview = service.preview(RenameJob(str(downloads), NOWSTR, only_usernames=("alice",), move_renamed=False), seed=1, now=NOW)
    assert [p.username for p in preview.accounts] == ["alice"]
