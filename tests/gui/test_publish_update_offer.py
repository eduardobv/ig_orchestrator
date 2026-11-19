from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from ig_orchestrator.db import Instance, InstanceRepository, connect, init_gui_database
from ig_orchestrator.exchange.publish_update import UpdateResult
from ig_orchestrator.gui.exchange import publish_dialog
from ig_orchestrator.gui.exchange.publish_dialog import PublishDialogMixin

NOW = "2026-10-10T10:00:00"


class Host(PublishDialogMixin):
    def __init__(self, conn, db_path: Path, work: Path) -> None:
        self.connection = conn
        self.settings = SimpleNamespace(sqlite_gui_db_path=str(db_path), working_folder=str(work))
        self.console: list[str] = []
        self.status: list[str] = []
        self.pending: list = []
        self.root = SimpleNamespace(after=lambda _ms, fn: self.pending.append(fn))

    def _write_console(self, text: str, **_kw) -> None:
        self.console.append(text)

    def _set_status(self, text: str) -> None:
        self.status.append(text)

    def drain(self) -> None:
        for _ in range(200):  # poll() re-schedules itself until the worker thread answers
            if not self.pending:
                return
            self.pending.pop(0)()
            time.sleep(0.01)


@pytest.fixture()
def env(tmp_path: Path):
    db = tmp_path / "gui.sqlite"
    init_gui_database(db)
    conn = connect(db)
    exchange = tmp_path / "shared"
    package = exchange / "inst1_descargas_1_x"
    package.mkdir(parents=True)
    (package / "manifest.json").write_text("{}", encoding="utf-8")
    batch_id = conn.execute(
        "INSERT INTO batches (name, schema_version, status_id, start_date, created_at, updated_at)"
        " VALUES ('descargas_1', '1.0', (SELECT id FROM batch_statuses WHERE code = 'AWAITING_RENAME'),"
        " '2026-10-10', ?, ?)", (NOW, NOW)).lastrowid
    conn.execute(
        "INSERT INTO exchange_publications (package_id, batch_ids, status, path, files, bytes, created_at, updated_at)"
        " VALUES ('pkg1', ?, 'PUBLISHED', ?, 1, 1, ?, ?)", (json.dumps([batch_id]), str(package), NOW, NOW))
    conn.commit()

    def set_role(role: str) -> None:
        conn.execute("DELETE FROM instances")
        InstanceRepository(conn).save(Instance(None, "inst1", role, is_local=True, exchange_local_path=str(exchange)))

    set_role("WORKER")
    host = Host(conn, db, tmp_path / "work")
    yield host, batch_id, set_role
    conn.close()


def test_worker_asks_and_updates_the_same_package(env, monkeypatch) -> None:
    host, batch_id, _set_role = env
    asked: list[str] = []
    shown: list[str] = []
    monkeypatch.setattr(publish_dialog.messagebox, "askyesno", lambda _t, text, **_k: asked.append(text) or True)
    monkeypatch.setattr(publish_dialog.messagebox, "showinfo", lambda _t, text, **_k: shown.append(text))
    calls: list[tuple] = []

    def fake_update(_conn, package, username, working, *, mode):
        calls.append((package.package_id, username, mode))
        return UpdateResult(ok=True, package_name=package.path.name, username=username, revision=2, files=3)

    monkeypatch.setattr(publish_dialog, "update_published_package", fake_update)

    host._offer_publish_update(batch_id, "alice")
    host.drain()

    assert "inst1_descargas_1_x" in asked[0] and "@alice" in asked[0]
    assert calls == [("pkg1", "alice", "MOVE")]
    assert shown and "La cuenta @alice ha sido agregada al package inst1_descargas_1_x" in shown[0]
    assert any("agregada al package" in line for line in host.console)


def test_no_answer_does_nothing(env, monkeypatch) -> None:
    host, batch_id, _ = env
    monkeypatch.setattr(publish_dialog.messagebox, "askyesno", lambda *_a, **_k: False)
    monkeypatch.setattr(publish_dialog, "update_published_package", lambda *a, **k: pytest.fail("must not publish"))

    host._offer_publish_update(batch_id, "alice")
    host.drain()

    assert host.console == []


def test_silent_on_main_or_without_a_published_package(env, monkeypatch) -> None:
    host, batch_id, set_role = env
    monkeypatch.setattr(publish_dialog.messagebox, "askyesno", lambda *_a, **_k: pytest.fail("must not ask"))

    host._offer_publish_update(batch_id + 99, "alice")  # a batch that was never published
    host._offer_publish_update(None, "alice")
    set_role("MAIN")  # nothing is published from MAIN
    host._offer_publish_update(batch_id, "alice")

    assert host.pending == [] and host.console == []


def test_failure_is_reported_as_a_warning(env, monkeypatch) -> None:
    host, batch_id, _ = env
    warned: list[str] = []
    monkeypatch.setattr(publish_dialog.messagebox, "askyesno", lambda *_a, **_k: True)
    monkeypatch.setattr(publish_dialog.messagebox, "showwarning", lambda _t, text, **_k: warned.append(text))
    monkeypatch.setattr(
        publish_dialog, "update_published_package",
        lambda *_a, **_k: UpdateResult(username="alice", package_name="p", error="network down"),
    )

    host._offer_publish_update(batch_id, "alice")
    host.drain()

    assert warned and "network down" in warned[0]
