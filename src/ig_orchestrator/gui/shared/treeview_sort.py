from __future__ import annotations

from collections.abc import Callable
from tkinter import ttk


def bind_treeview_sort(
    tree: ttk.Treeview,
    columns: tuple[str, ...],
    *,
    title_for: Callable[[str], str] | None = None,
    key_for: Callable[[str, str], object] | None = None,
) -> Callable[[], None]:
    """Sort visible rows A↔Z by a column. Does not change underlying data.

    ``key_for(iid, column)`` may return a custom sort key (e.g. a number behind a
    formatted text). Returns a function that re-applies the current sort (after the
    rows were reloaded).
    """

    state = {"column": None, "ascending": True}

    def heading_title(column: str) -> str:
        base = title_for(column) if title_for is not None else column
        if state["column"] != column:
            return base
        return f"{base} {'▲' if state['ascending'] else '▼'}"

    def row_key(iid: str, column: str):
        if key_for is not None:
            return key_for(iid, column)
        return _sort_key(tree.set(iid, column))

    def apply(column: str, ascending: bool) -> None:
        items = [(row_key(iid, column), iid) for iid in tree.get_children("")]
        items.sort(key=lambda pair: pair[0], reverse=not ascending)
        for index, (_key, iid) in enumerate(items):
            tree.move(iid, "", index)

    def sort_by(column: str) -> None:
        ascending = not (state["column"] == column and state["ascending"])
        apply(column, ascending)
        state["column"] = column
        state["ascending"] = ascending
        for name in columns:
            tree.heading(name, text=heading_title(name), command=lambda c=name: sort_by(c))

    def reapply() -> None:
        if state["column"] is not None:
            apply(state["column"], state["ascending"])

    for column in columns:
        tree.heading(column, command=lambda c=column: sort_by(c))
    return reapply


def _sort_key(value: str) -> tuple[int, object]:
    text = str(value).strip()
    if text.isdigit():
        return (0, int(text))
    return (1, text.casefold())


__all__ = ["bind_treeview_sort"]
