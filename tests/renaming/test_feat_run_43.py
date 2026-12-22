"""feat-run-43: folders without a dated reference ask for a start date; id-only files never reach the library unasked."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from ig_orchestrator.library.fsops import FsOperationService
from ig_orchestrator.renaming import RenameJob
from ig_orchestrator.renaming.suggest import media_id_datetime, suggest_start_date
from tests.renaming.test_service import NOW, NOWSTR, consult_name, env, names, raw  # noqa: F401


def _register(conn, lib: Path, username: str, owner: str = "7000") -> Path:
    folder = lib / "00.MODELS" / username
    folder.mkdir(parents=True)
    fs = FsOperationService(conn)
    conn.execute(
        "INSERT INTO catalog_accounts (username, instagram_user_id, folder_id, status_id, created_at, updated_at,"
        " rel_path) VALUES (?, ?, ?, 1, 'x', 'x', ?)",
        (username, owner, fs.folder_id_for_rel("00.MODELS"), f"00.MODELS\\{username}"),
    )
    conn.commit()
    return folder


def _only(downloads: Path, keep: str) -> None:
    for child in downloads.iterdir():
        if child.name != keep:
            child.rename(downloads.parent / f"aside_{child.name}")


def test_media_id_gives_a_plausible_date_and_suggestion_uses_the_oldest(tmp_path: Path) -> None:
    assert media_id_datetime(3_500_000_000_000_000_000).year == 2024
    assert media_id_datetime(12345) is None
    old, new = tmp_path / f"{3_200_000_000_000_000_000}.jpg", tmp_path / f"{3_500_000_000_000_000_000}.jpg"
    old.write_bytes(b"x"), new.write_bytes(b"x")
    assert suggest_start_date([str(new), str(old)]) == ("2023-09-26", "media_id")


def test_case3_empty_reference_asks_for_a_date_and_does_not_move_anything(env) -> None:
    service, conn, lib, downloads = env
    bob = _register(conn, lib, "bob")
    (downloads / "bob").mkdir()
    for i in range(3):
        (downloads / "bob" / raw(2 + i)).write_bytes(b"d")
    _only(downloads, "bob")

    preview = service.preview(RenameJob(str(downloads), NOWSTR), seed=1, now=NOW)
    plan = preview.accounts[0]
    assert [p.username for p in preview.pending] == ["bob"]
    pending = plan.pending[0]
    assert pending.label == "bob" and pending.count == 3 and pending.suggested.startswith("202")
    assert "'bob'" in pending.reason and "'.'" not in pending.reason
    assert plan.blockers  # the user must decide

    result = service.run(preview)
    assert result.accounts[0].status == "NEEDS_DECISION" and not result.accounts[0].moved
    assert len(names(downloads / "bob")) == 3 and names(bob) == []


def test_case3_with_a_chosen_date_renames_as_new_and_moves(env) -> None:
    service, conn, lib, downloads = env
    bob = _register(conn, lib, "bob")
    (downloads / "bob").mkdir()
    for i in range(3):
        (downloads / "bob" / raw(2 + i)).write_bytes(b"d")
    _only(downloads, "bob")

    job = RenameJob(str(downloads), NOWSTR, folder_start_dates={"bob": {"": "2025-01-01"}})
    preview = service.preview(job, seed=1, now=NOW)
    assert not preview.pending and not preview.accounts[0].blockers
    result = service.run(preview)
    assert result.accounts[0].moved
    final = names(bob)
    assert len(final) == 3 and all(f.endswith("_7000_manual.jpg") and f.startswith("202") for f in final)


def test_case1_library_has_only_media_ids_they_are_renamed_in_place_with_the_downloads(env) -> None:
    service, conn, lib, downloads = env
    carl = _register(conn, lib, "carl")
    (carl / raw(1)).write_bytes(b"l")
    (downloads / "carl").mkdir()
    (downloads / "carl" / raw(2)).write_bytes(b"d")
    _only(downloads, "carl")

    job = RenameJob(str(downloads), NOWSTR, folder_start_dates={"carl": {"": "2025-01-01"}})
    result = service.run(service.preview(job, seed=1, now=NOW))
    assert result.accounts[0].moved
    final = names(carl)
    assert len(final) == 2 and all("_7000_manual" in f for f in final)


def test_case2_library_with_named_and_id_only_files_interleaves_without_asking(env) -> None:
    service, _conn, lib, downloads = env
    alice = lib / "00.MODELS" / "alice"
    (alice / raw(1, 500_000_000)).write_bytes(b"l")  # id-only file between named #1 and #2
    preview = service.preview(RenameJob(str(downloads), NOWSTR), seed=1, now=NOW)
    plan = preview.accounts[0]
    assert not plan.pending and not plan.blockers
    assert any("intercalados" in w for w in plan.tree.warnings)
    result = service.run(preview)
    assert result.accounts[0].moved
    assert not [f for f in names(alice) if f.startswith(str(3_500_000_000_000_000_000)[:6]) and " " not in f]


def test_missing_subfolder_in_library_is_pending_with_its_name(env) -> None:
    service, _conn, _lib, downloads = env
    (downloads / "alice" / "reels").mkdir()
    (downloads / "alice" / "reels" / raw(2, 0, "mp4")).write_bytes(b"d")
    preview = service.preview(RenameJob(str(downloads), NOWSTR), seed=1, now=NOW)
    plan = preview.accounts[0]
    assert [p.label for p in plan.pending] == ["alice\\reels"]
    result = service.run(preview)
    assert result.accounts[0].status == "NEEDS_DECISION"
    assert (downloads / "alice" / "reels" / raw(2, 0, "mp4")).exists()


def test_user_accepting_move_only_is_the_only_way_id_files_reach_the_library(env) -> None:
    service, conn, lib, downloads = env
    bob = _register(conn, lib, "bob")
    (downloads / "bob").mkdir()
    (downloads / "bob" / raw(2)).write_bytes(b"d")
    _only(downloads, "bob")
    job = RenameJob(str(downloads), NOWSTR)
    preview = service.preview(job, seed=1, now=NOW)
    job.move_only_usernames = ("bob",)
    result = service.run(preview)
    assert result.accounts[0].moved and names(bob) == [raw(2)]


# -- fix v5.44.1: the gate sees ``{id}`` with any extension, not only what the renamer takes ----

def _with(conn, lib, downloads, username: str, extensions: tuple[str, ...]) -> Path:
    folder = _register(conn, lib, username)
    (downloads / username).mkdir()
    for i, ext in enumerate(extensions):
        (downloads / username / raw(2 + i, 0, ext)).write_bytes(b"d")
    _only(downloads, username)
    return folder


@pytest.mark.parametrize("extension", ["webp", "mov", "jfif", "PNG"])
def test_id_files_the_renamer_does_not_take_are_held_too(env, extension: str) -> None:
    service, conn, lib, downloads = env
    bob = _with(conn, lib, downloads, "bob", ("jpg", extension))
    job = RenameJob(str(downloads), NOWSTR, folder_start_dates={"bob": {"": "2025-01-01"}})

    preview = service.preview(job, seed=1, now=NOW)
    assert any("1 ficheros" in b and "extension" in b for b in preview.accounts[0].blockers)
    result = service.run(preview)

    assert not result.accounts[0].moved and names(bob) == []
    assert len(names(downloads / "bob")) == 2


def test_a_folder_with_only_those_files_never_moves_unasked_but_can_be_allowed(env) -> None:
    service, conn, lib, downloads = env
    bob = _with(conn, lib, downloads, "bob", ("webp", "mov"))
    job = RenameJob(str(downloads), NOWSTR)

    preview = service.preview(job, seed=1, now=NOW)
    assert not service.run(preview).accounts[0].moved and names(bob) == []

    job.move_only_usernames = ("bob",)
    assert service.run(service.preview(job, seed=1, now=NOW)).accounts[0].moved
    assert len(names(bob)) == 2
