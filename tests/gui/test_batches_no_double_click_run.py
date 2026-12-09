from pathlib import Path

import ig_orchestrator.gui.batches.dialog as dialog


def test_active_batches_tree_has_no_double_click_run():
    source = Path(dialog.__file__).read_text(encoding="utf-8")
    assert "active_tree.bind(\"<Double-Button-1>\"" not in source
    assert "history_tree.bind(\"<Double-Button-1>\"" in source
