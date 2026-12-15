"""«Scan mode» (feat-gui-52): every account clicked in the catalog is prepared for a Chrome scan.

``PreparedAccounts`` has no Tk (easy to test). ``ScanModeMixin`` is the glue with the main window:
the checkbox under «Easy mode», the catalog clicks, the warnings and the automatic switch-off
(a batch is loaded, or the batch created from the prepared accounts finishes running).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox

from ig_orchestrator.gui.i18n import t

SCAN_PREPARED_COLOR = "#b3e5fc"


class PreparedAccounts:
    """Ordered set of usernames (case-insensitive) prepared for the next scan."""

    def __init__(self) -> None:
        self._items: dict[str, str] = {}

    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, username: object) -> bool:
        return isinstance(username, str) and username.casefold() in self._items

    @property
    def keys(self) -> set[str]:
        return set(self._items)

    def usernames(self) -> list[str]:
        return list(self._items.values())

    def add_many(self, usernames) -> int:
        """Add the usernames not yet prepared; returns how many were new."""

        added = 0
        for username in usernames:
            key = str(username).casefold()
            if key and key not in self._items:
                self._items[key] = str(username)
                added += 1
        return added

    def discard(self, username: str) -> bool:
        return self._items.pop(username.casefold(), None) is not None

    def clear(self) -> None:
        self._items.clear()


class ScanModeMixin:
    """Mixin of ``InstagramOrchestratorApp``: state and behaviour of «Scan mode»."""

    scan_prepared: PreparedAccounts
    _scan_mode_batch_ids: set[int]

    def _scan_mode_init(self) -> None:
        self.scan_prepared = PreparedAccounts()
        self._scan_mode_batch_ids = set()
        self.scan_mode_var = tk.BooleanVar(value=False)  # session-only, off at startup
        self.scan_mode_text_var = tk.StringVar(value=t("label.scan_mode"))

    def _scan_mode_on(self) -> bool:
        try:
            return bool(self.scan_mode_var.get())
        except (tk.TclError, AttributeError):
            return False

    def _scan_mode_keys(self) -> set[str]:
        prepared = getattr(self, "scan_prepared", None)
        return prepared.keys if prepared is not None and self._scan_mode_on() else set()

    def _scan_mode_update_label(self) -> None:
        count = len(self.scan_prepared)
        text = t("label.scan_mode_count", count=count) if count else t("label.scan_mode")
        self.scan_mode_text_var.set(text)

    # ------------------------------------------------------------ checkbox
    def _on_scan_mode_toggled(self) -> None:
        """The user ticked / unticked the checkbox."""

        if self._scan_mode_on():
            self._scan_mode_update_label()
            self._set_status(t("scan_mode.on"))
            return
        count = len(self.scan_prepared)
        if count and not messagebox.askyesno(
            t("label.scan_mode"), t("scan_mode.off_confirm", count=count), parent=self.root
        ):
            self.scan_mode_var.set(True)
            return
        self._scan_mode_reset()

    def _scan_mode_reset(self) -> None:
        """Switch off, forget the prepared accounts and repaint the catalog."""

        had = bool(self.scan_prepared) or self._scan_mode_on()
        self.scan_prepared.clear()
        self._scan_mode_batch_ids.clear()
        self.scan_mode_var.set(False)
        self._scan_mode_update_label()
        if had:
            self._refresh_catalog()

    # ------------------------------------------------------------ catalog clicks
    def _scan_mode_capture(self, event: tk.Event | None = None) -> None:
        """After a click / key in the catalog: the selected accounts join the prepared ones.

        Ctrl+click on a prepared account that ends up unselected removes it again.
        """

        if not self._scan_mode_on():
            return
        selected = self._selected_catalog_usernames()
        removed = False
        clicked = self._scan_mode_clicked_username(event)
        if clicked and event is not None and event.state & 0x0004 and clicked in self.scan_prepared:
            if clicked.casefold() not in {s.casefold() for s in selected}:
                removed = self.scan_prepared.discard(clicked)
        added = self.scan_prepared.add_many(selected)
        if not added and not removed:
            return
        self._scan_mode_update_label()
        if removed:
            self._refresh_catalog()
        else:
            self._scan_mode_paint()

    def _scan_mode_menu_add(self) -> None:
        """Catalog menu «Añadir al scan»: the selected accounts join the prepared ones (feat-gui-55)."""

        if not self._scan_mode_on():
            self._set_status(t("scan_mode.menu_off"))
            return
        if self.scan_prepared.add_many(self._selected_catalog_usernames()):
            self._scan_mode_update_label()
            self._scan_mode_paint()

    def _scan_mode_menu_remove(self) -> None:
        """Catalog menu «Quitar del scan»: the selected accounts leave the prepared ones (feat-gui-55)."""

        if not self._scan_mode_on():
            self._set_status(t("scan_mode.menu_off"))
            return
        removed = sum(1 for name in self._selected_catalog_usernames() if self.scan_prepared.discard(name))
        if removed:
            self._scan_mode_update_label()
            self._refresh_catalog()

    def _scan_mode_clicked_username(self, event: tk.Event | None) -> str:
        if event is None or not hasattr(event, "y"):
            return ""
        try:
            if getattr(self, "catalog_view_mode", "list") == "tree":
                row = self.catalog_tree.identify_row(event.y)
                return row[5:] if row.startswith("user:") else ""
            index = self.catalog_list.nearest(event.y)
            return str(self.catalog_list.get(index)) if index >= 0 else ""
        except tk.TclError:
            return ""

    def _scan_mode_paint(self) -> None:
        """Colour the prepared accounts without rebuilding the catalog."""

        keys = self.scan_prepared.keys
        try:
            for index in range(self.catalog_list.size()):
                if str(self.catalog_list.get(index)).casefold() in keys:
                    self.catalog_list.itemconfig(index, background=SCAN_PREPARED_COLOR)
            tree = self.catalog_tree
            tree.tag_configure("scan_prepared", background=SCAN_PREPARED_COLOR)
            for iid in self._scan_mode_tree_account_iids(keys):
                tree.item(iid, tags=("scan_prepared",))
        except tk.TclError:
            pass

    def _scan_mode_tree_account_iids(self, keys: set[str]) -> list[str]:
        found: list[str] = []
        stack = list(self.catalog_tree.get_children(""))
        while stack:
            iid = stack.pop()
            if str(iid).startswith("user:"):
                if str(iid)[5:].casefold() in keys:
                    found.append(str(iid))
            else:
                stack.extend(self.catalog_tree.get_children(iid))
        return found

    # ------------------------------------------------------------ automatic switch-off
    def _scan_mode_register_batch(self, batch_id: int) -> None:
        """A batch was created from a scan window: scan mode ends when it finishes running."""

        if self._scan_mode_on() and self.scan_prepared:
            self._scan_mode_batch_ids.add(int(batch_id))

    def _scan_mode_on_batch_loaded(self, batch_id: int) -> None:
        """Loading a batch ends scan mode, except the one created by the prepared scan."""

        if not self._scan_mode_on() or int(batch_id) in self._scan_mode_batch_ids:
            return
        count = len(self.scan_prepared)
        if count:
            messagebox.showinfo(
                t("label.scan_mode"), t("scan_mode.batch_loaded", count=count), parent=self.root
            )
        self._scan_mode_reset()

    def _scan_mode_on_run_finished(self, batch_id: int, *, completed: bool) -> None:
        """The batch created by the prepared scan finished running: scan mode ends."""

        if completed and int(batch_id) in self._scan_mode_batch_ids:
            self._scan_mode_reset()
            self._write_console(t("scan_mode.run_done") + "\n")
