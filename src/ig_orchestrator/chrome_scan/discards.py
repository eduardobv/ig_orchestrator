"""Discarded media counts as present for the Chrome scan (feat-uc2-36). No Tk, no network.

Read on top of ``media_index``, never written into it: the scanner rebuilds that table from disk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from sqlite3 import Connection, OperationalError

from ig_orchestrator.db.discarded import DERIVED, DiscardedRepository

_PUBLICATION_KINDS = ("post", "reel")


@dataclass(frozen=True, slots=True)
class Discarded:
    ids: frozenset[int] = field(default_factory=frozenset)  # every kind: exact matches only
    publications: frozenset[int] = field(default_factory=frozenset)  # posts/reels: carousels, known ids
    # the publications that may raise the cutoff: only marks made in this instance (feat-uc4-10)
    cutoff: frozenset[int] = field(default_factory=frozenset)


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


def library_publications(connection: Connection, username: str) -> list[int]:
    """Posts and reels deleted from the library (feat-uc2-37): they keep the scan cutoff of an
    account that has no file left."""

    names = _usernames(connection, username)
    try:
        rows = connection.execute(
            "SELECT media_id FROM media_discarded WHERE origin = 'library' AND kind IN ('post', 'reel')"
            " AND username IN (%s)" % ",".join("?" * len(names)),
            names,
        ).fetchall()
    except OperationalError:
        return []
    return [int(r[0]) for r in rows if str(r[0]).isdigit()]


def discarded_for(connection: Connection, username: str) -> Discarded:
    ids: set[int] = set()
    publications: set[int] = set()
    cutoff: set[int] = set()
    # ``''``: files deleted outside an account folder. Their owner is unknown: exact id only.
    for owner, kind, media_id, origin in DiscardedRepository(connection).media_of([*_usernames(connection, username), ""]):
        if not media_id.isdigit():
            continue
        ids.add(int(media_id))
        if owner and kind in _PUBLICATION_KINDS:
            publications.add(int(media_id))
            if origin not in DERIVED:
                cutoff.add(int(media_id))
    return Discarded(frozenset(ids), frozenset(publications), frozenset(cutoff))
