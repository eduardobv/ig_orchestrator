from ig_orchestrator.gui.run.selective_rename_dialog import EXISTING, NEW, SelectiveEntry, build_selection


def test_build_selection_validates_new_and_existing() -> None:
    entries = [
        SelectiveEntry("ok_new", False, mode=NEW, owner_id="123", start_init_date="2025-01-02", folder="C:/lib/x"),
        SelectiveEntry("bad_owner", False, mode=NEW, owner_id="12x", start_init_date="2025-01-02", folder="C:/lib/x"),
        SelectiveEntry("unreg", False, mode=EXISTING),
        SelectiveEntry("skipped", False, checked=False, mode=NEW),
        SelectiveEntry("reg", True, mode=EXISTING),
    ]
    problems, specs = build_selection(entries)
    assert [s.username for s in specs] == ["ok_new"]
    assert any("bad_owner" in p for p in problems) and any("unreg" in p for p in problems)
    assert not any("skipped" in p or "reg:" in p for p in problems)
