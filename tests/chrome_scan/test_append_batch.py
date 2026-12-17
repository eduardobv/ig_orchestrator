"""feat-gui-57: add scanned accounts to a saved batch that never ran."""

from ig_orchestrator.db import connect, init_gui_database
from ig_orchestrator.gui.batches.manage import create_empty_draft_batch, list_appendable_batches
from ig_orchestrator.gui.batches.resume import load_batch_draft
from ig_orchestrator.gui.draft.merge import append_accounts
from ig_orchestrator.gui.draft.models import AccountDraft
from ig_orchestrator.gui.draft.service import save_batch_draft

A = "https://www.instagram.com/p/DXXXXXXXXXX/"
B = "https://www.instagram.com/p/DYYYYYYYYYY/"
C = "https://www.instagram.com/p/DZZZZZZZZZZ/"


def test_append_accounts_adds_new_and_merges_repeated():
    from ig_orchestrator.gui.draft.models import BatchDraft

    base = BatchDraft("b", "2026-12-17", [AccountDraft("ana", urls=[A])])
    out = append_accounts(base, [AccountDraft("@Ana", urls=[A, B]), AccountDraft("bea", urls=[C])])
    assert [a.username for a in out.accounts] == ["ana", "bea"]
    assert out.accounts[0].urls == [A, B]
    assert len(base.accounts) == 1  # the original is not touched


def test_append_to_saved_batch_and_eligibility(tmp_path):
    path = tmp_path / "gui.sqlite"
    init_gui_database(path)
    conn = connect(path)
    empty = create_empty_draft_batch(conn, "vacio")
    assert [i for i, _ in list_appendable_batches(conn)] == [empty]
    existing = load_batch_draft(conn, empty)
    save_batch_draft(append_accounts(existing, [AccountDraft("ana", urls=[A])]), conn, batch_id=empty)
    save_batch_draft(append_accounts(load_batch_draft(conn, empty), [AccountDraft("ana", urls=[B]),
                                                                    AccountDraft("bea", urls=[C])]),
                     conn, batch_id=empty)
    again = load_batch_draft(conn, empty)
    by_name = {a.username: a for a in again.accounts}  # the saved order is the batch's own (priority rules)
    assert set(by_name) == {"ana", "bea"}
    assert by_name["ana"].urls == [A, B]
    # a started batch is no longer a target
    conn.execute("UPDATE batch_urls SET status_id = (SELECT id FROM batch_url_statuses WHERE code = 'COMPLETED')")
    conn.commit()
    assert list_appendable_batches(conn) == []
    conn.close()
