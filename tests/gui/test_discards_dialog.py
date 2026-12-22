"""feat-uc4-10: texts and actions of the «Descartes entre instancias» window (no Tk)."""

from __future__ import annotations

from pathlib import Path

from ig_orchestrator.db import Instance, InstanceRepository, connect, init_gui_database
from ig_orchestrator.db.discarded import Discard, DiscardedRepository
from ig_orchestrator.gui.exchange.discards_dialog import describe_discards, run_discards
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
