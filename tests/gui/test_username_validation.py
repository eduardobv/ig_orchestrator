from __future__ import annotations

import pytest

from ig_orchestrator.gui.batch_draft import AccountDraft, BatchDraft
from ig_orchestrator.gui.batch_draft_service import (
    BatchDraftValidationError,
    is_valid_username,
    validate_batch_draft,
    validate_username,
)


@pytest.mark.parametrize("name", ["natynaturista", "asmr.rosee0", "a_b.c9", "@user_1", " user "])
def test_valid_usernames(name):
    assert is_valid_username(validate_username(name))


@pytest.mark.parametrize(
    "name",
    [
        "https://www.instagram.com/natynaturista",
        "www.instagram.com/x",
        "a/b",
        "a\b",
        "with space",
        "ñandú",
        "a-b",
        "x" * 31,
        "",
        "@",
    ],
)
def test_invalid_usernames(name):
    with pytest.raises(BatchDraftValidationError):
        validate_username(name)


def test_batch_draft_rejects_link_as_username():
    draft = BatchDraft(
        batch_name="b",
        default_start_now_date="2026-01-01",
        accounts=[
            AccountDraft(
                username="https://www.instagram.com/natynaturista",
                download_stories=True,
                urls=[],
            )
        ],
    )
    with pytest.raises(BatchDraftValidationError, match="invalid username"):
        validate_batch_draft(draft)
