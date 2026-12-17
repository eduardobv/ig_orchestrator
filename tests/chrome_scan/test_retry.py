"""feat-gui-56: reason of a failed scan and retry targets."""

from ig_orchestrator.gui.chrome_scan.table import TableRow, reason_text, retry_targets, row_values


def row(name, status, **kw):
    return TableRow(username=name, account_id=hash(name) % 1000, folder="", status=status, **kw)


def test_reason_by_status():
    assert reason_text("OK", "") == ""
    assert reason_text("PENDING", "") == ""
    assert "no existe" in reason_text("NOT_FOUND", "").lower()
    assert "privada" in reason_text("PRIVATE_NO_ACCESS", "").lower()


def test_reason_for_error_uses_notes():
    assert "no pudo abrir" in reason_text("ERROR", "NAVEGACION: no se pudo cargar x")
    assert "no terminó de cargar" in reason_text("ERROR", "PAGINA_NO_CARGO: el grid no apareció")
    assert "detuvo" in reason_text("ERROR", "Job detenido por el usuario")
    assert "boom" in reason_text("ERROR", "ERROR: boom; otra")


def test_reason_column_in_row_values():
    values = row_values(row("a", "NOT_FOUND"), False)
    assert values[-2] == reason_text("NOT_FOUND", "")


def test_retry_targets_marked_then_all_failed():
    rows = [row("a", "OK"), row("b", "ERROR"), row("c", "NOT_FOUND"), row("d", "PENDING"),
            row("e", "ERROR", deleted=True), row("f", "ERROR", selectable=False)]
    assert retry_targets(rows, [1]) == [1]
    assert retry_targets(rows, [0, 3]) == [1, 2]  # marked ones are not failed: all failed rows
    assert retry_targets(rows, []) == [1, 2]


def test_auto_flow_failures_only_counts_the_run_accounts():
    from ig_orchestrator.gui.chrome_scan.table import auto_flow_failures

    rows = [row("a", "OK"), row("b", "NOT_FOUND"), row("c", "PENDING"), row("old", "ERROR")]
    sent = {"a", "b", "c"}  # «old» failed in an earlier run: it does not stop this flow
    assert [r.username for r in auto_flow_failures(rows, sent)] == ["b", "c"]
    assert auto_flow_failures(rows[:1], sent) == []
