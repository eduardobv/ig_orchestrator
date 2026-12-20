"""Discarded media counts as present for the Chrome scan (feat-uc2-36). No Tk, no network.

Read on top of ``media_index``, never written into it: the scanner rebuilds that table from disk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from sqlite3 import Connection, OperationalError

from ig_orchestrator.db.discarded import DiscardedRepository

_PUBLICATION_KINDS = ("post", "reel")


@dataclass(frozen=True, slots=True)
class Discarded:
    ids: frozenset[int] = field(default_factory=frozenset)  # every kind: exact matches only
    publications: frozenset[int] = field(default_factory=frozenset)  # posts/reels: cutoff and carousels


def _usernames(connection: Connection, username: str) -> list[str]:
    """The name and the former ones of its catalog account (discards are stored by name)."""

    try:
        rows = connection.execute(
            "SELECT u.username FROM account_usernames u JOIN catalog_accounts a ON a.id = u.catalog_account_id"
            " WHERE a.username = ? COLLATE NOCASE",
            (username,),
        ).fetchall()
    except OperationalError:
        rows = []
    return [username, *(str(r[0]) for r in rows if str(r[0]).casefold() != username.casefold())]


def discarded_for(connection: Connection, username: str) -> Discarded:
    ids: set[int] = set()
    publications: set[int] = set()
    # ``''``: files deleted outside an account folder. Their owner is unknown: exact id only.
    for owner, kind, media_id in DiscardedRepository(connection).media_of([*_usernames(connection, username), ""]):
        if not media_id.isdigit():
            continue
        ids.add(int(media_id))
        if owner and kind in _PUBLICATION_KINDS:
            publications.add(int(media_id))
    return Discarded(frozenset(ids), frozenset(publications))
