"""feat-uc4-10: texts and actions of the «Descartes entre instancias» window (no Tk)."""

from __future__ import annotations

import time
from pathlib import Path
from types import SimpleNamespace

from ig_orchestrator.db import Instance, InstanceRepository, connect, init_gui_database
from ig_orchestrator.db.discarded import Discard, DiscardedRepository
from ig_orchestrator.gui.exchange.discards_dialog import (
    DiscardsDialogMixin,
    auto_discards_role,
    describe_discards,
    run_discards,
)
from ig_orchestrator.gui.i18n import load_language


def test_main_describes_and_sends_and_worker_applies(tmp_path: Path) -> None:
    load_language("es")
    share = tmp_path / "shared"
    share.mkdir()
    connections = {}
    for name, role in (("pc1", "MAIN"), ("inst1", "WORKER")):
        path = tmp_path / f"{name}.sqlite"
        init_gui_database(path)
        connections[name] = conn = connect(path)
        InstanceRepository(conn).save(Instance(None, name, role, True, exchange_local_path=str(share)))
    pc1, inst1 = connections["pc1"], connections["inst1"]
    assert describe_discards(pc1, tmp_path)[1] == ""  # no worker registered
    InstanceRepository(pc1).save(Instance(None, "inst1", "WORKER", exchange_path=str(share)))
    DiscardedRepository(pc1).add([Discard("ana", "post", "3512345678901234567", "a.jpg", "op/1")])

    lines, action = describe_discards(pc1, tmp_path)
    assert action == "send" and "Marcas que se enviarían: 1" in lines
    assert run_discards(pc1, tmp_path, action) == ["Enviadas 1 marcas a: inst1"]
    assert any(line.startswith("Último envío") for line in describe_discards(pc1, tmp_path)[0])

    lines, action = describe_discards(inst1, tmp_path)
    assert action == "apply" and "    Sin aplicar." in lines
    assert run_discards(inst1, tmp_path, action)[0].startswith("Aplicado lo de pc1: 1 marcas")
    assert "    Ya aplicado." in describe_discards(inst1, tmp_path)[0]
    for conn in connections.values():
        conn.close()


class _Root:
    def __init__(self) -> None:
        self.pending = []

    def after(self, _ms, callback, *args) -> None:
        self.pending.append(lambda: callback(*args))

    def run(self) -> None:
        while self.pending:
            time.sleep(0.01)
            self.pending.pop(0)()


def test_automatic_sends_on_a_thread_and_a_worker_applies_before_scanning(tmp_path: Path) -> None:
    load_language("es")
    share = tmp_path / "shared"
    share.mkdir()

    class App(DiscardsDialogMixin):
        def __init__(self, name: str, role: str) -> None:
            path = tmp_path / f"{name}.sqlite"
            init_gui_database(path)
            self.connection = connect(path)
            InstanceRepository(self.connection).save(
                Instance(None, name, role, True, exchange_local_path=str(share)))
            self.root, self.console = _Root(), []
            self.settings = SimpleNamespace(working_folder=tmp_path)

        def _write_console(self, text: str) -> None:
            self.console.append(text)

    pc1, inst1 = App("pc1", "MAIN"), App("inst1", "WORKER")
    assert auto_discards_role(pc1.connection) == ""  # nowhere to send yet
    InstanceRepository(pc1.connection).save(Instance(None, "inst1", "WORKER", exchange_path=str(share)))
    DiscardedRepository(pc1.connection).add(
        [Discard("ana", "post", "3512345678901234567", "a.jpg", "op/1")])

    order: list[str] = []
    pc1._discards_before_scan(lambda: order.append("main does not wait"))
    assert order and not pc1.root.pending
    pc1._auto_discards()
    pc1.root.run()
    assert pc1.console == ["Enviadas 1 marcas a: inst1\nEstado de escaneo de 0 cuentas enviado a: inst1\n"]

    inst1._discards_before_scan(lambda: order.append(f"scan after {len(inst1.console)}"))
    inst1.root.run()
    assert order[-1] == "scan after 1" and inst1.console[0].startswith("Aplicado lo de pc1")
    pc1.connection.close()
    inst1.connection.close()
