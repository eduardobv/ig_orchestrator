"""Mixin: catalog actions that change the library on disk (move / rename / new folder)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog

from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.library.folder_picker import pick_folder
from ig_orchestrator.gui.library.fsops_history_dialog import open_history
from ig_orchestrator.gui.library.plan_dialog import confirm_plan
from ig_orchestrator.library.account_lifecycle import AccountLifecycleService
from ig_orchestrator.library.trash import TrashService
from ig_orchestrator.library.compat_lite import lite_path_from_settings, mirror_to_lite
from ig_orchestrator.library.fsops import FsOperationService, FsOpsError
from ig_orchestrator.library.fsops_plan import Plan


STATUS_TEXT = {"DELETE": "plan.status_deleted", "INACTIVATE": "plan.status_inactive", "ACTIVATE": "plan.status_active"}


class FsOpsActionsMixin:
    """Catalog folder/account actions backed by ``FsOperationService``."""

    # ----------------------------------------------------------- helpers
    def _fsops_service(self) -> FsOperationService:
        return FsOperationService(self.connection)

    def _fsops_online(self) -> bool:
        try:
            return self._fsops_service().is_online()
        except FsOpsError:
            return False

    def _selected_catalog_folder_id(self) -> int | None:
        tree = getattr(self, "catalog_tree", None)
        if tree is None or getattr(self, "catalog_view_mode", "list") != "tree":
            return None
        selection = tree.selection()
        if not selection or not str(selection[0]).startswith("folder:"):
            return None
        path = str(selection[0])[len("folder:"):]
        row = self.connection.execute(
            "SELECT id FROM catalog_folders WHERE lower(full_path) = lower(?)", (path,)
        ).fetchone()
        return int(row[0]) if row is not None else None

    def _selected_catalog_account_id(self) -> int | None:
        username = self._selected_catalog_username()
        if not username:
            return None
        row = self.connection.execute(
            "SELECT id FROM catalog_accounts WHERE username = ? COLLATE NOCASE", (username,)
        ).fetchone()
        return int(row[0]) if row is not None else None

    def _fsops_guard(self) -> bool:
        """True when disk actions can run; otherwise explains why."""

        if self.process_runner.is_running():
            messagebox.showinfo(t("plan.title"), t("fsops.busy_process"), parent=self.root)
            return False
        if not self._fsops_online():
            messagebox.showinfo(t("plan.title"), t("fsops.offline"), parent=self.root)
            return False
        return True

    def _run_plan(self, plan: Plan) -> None:
        lifecycle = AccountLifecycleService(self.connection)
        extra = [
            (t("plan.status_change"), "@" + name, t(STATUS_TEXT[kind]))
            for _id, name, kind in lifecycle.preview_status_changes(plan)
        ]
        if not confirm_plan(self.root, plan, extra_rows=extra or None):
            return
        try:
            group = self._fsops_service().execute(plan)
        except FsOpsError as exc:
            messagebox.showerror(t("plan.title"), str(exc), parent=self.root)
            return
        for message in lifecycle.sync_with_location(lifecycle.affected_accounts(group), group):
            self._write_console(message + "\n")
        self._write_console(f"{plan.title}: OK\n")
        self._set_status(plan.title)
        self._after_fsops_change()

    def _after_fsops_change(self) -> None:
        """Refresh the legacy lite mirror and the catalog after any disk operation."""

        self._mirror_lite_quietly()
        self.destination_paths = self.catalog_service.list_destination_paths()
        self._reload_catalog()
        self._refresh_editor_catalog_fields()

    def _refresh_editor_catalog_fields(self) -> None:
        """Re-read owner id / destination path of the editor account from the catalog.

        A disk operation may have changed its folder; without this the editor keeps the old path.
        """

        username = self.username_var.get().strip()
        if not username or self.new_account_var.get():
            return
        entry = self.catalog_service.find_entry(username)
        if entry is None:
            return
        if entry.owner_id:
            self.owner_id_var.set(entry.owner_id)
        self.destination_path_var.set(entry.destination_path or "")

    def _mirror_lite_quietly(self) -> None:
        try:
            lite = lite_path_from_settings(self.connection)
            if lite is not None:
                service = self._fsops_service()
                changed = mirror_to_lite(self.connection, lite, service.root)
                if changed:
                    self._write_console(f"accounts_lite actualizada ({changed} filas).\n")
        except Exception as exc:  # noqa: BLE001 - lite offline must not fail the operation
            self._write_console(f"accounts_lite pendiente de actualizar ({exc}).\n")

    # ----------------------------------------------------------- actions
    def _catalog_copy_folder_path(self) -> None:
        """Copy the full disk path of the selected catalog folder to the clipboard."""

        tree = getattr(self, "catalog_tree", None)
        selection = tree.selection() if tree is not None else ()
        if not selection or not str(selection[0]).startswith("folder:"):
            return
        row = self.connection.execute(
            "SELECT full_path FROM catalog_folders WHERE lower(full_path) = lower(?)",
            (str(selection[0])[len("folder:"):],),
        ).fetchone()
        path = str(row[0]) if row is not None else str(selection[0])[len("folder:"):]
        self.root.clipboard_clear()
        self.root.clipboard_append(path)
        self._set_status(t("fsops.path_copied", path=path))

    def _catalog_new_folder(self) -> None:
        folder_id = self._selected_catalog_folder_id()
        if folder_id is None or not self._fsops_guard():
            return
        name = simpledialog.askstring(t("fsops.new_folder"), t("fsops.new_folder_name"), parent=self.root)
        if not name:
            return
        name = name.strip()
        service = self._fsops_service()
        existing = service.existing_unregistered_folder(folder_id, name)
        if existing is not None:  # on disk but not in the catalog (e.g. an empty 01.ACTIVE)
            if messagebox.askyesno(
                t("fsops.new_folder"), t("fsops.folder_exists", path=existing), parent=self.root
            ):
                try:
                    service.adopt_folder(existing)
                except FsOpsError as exc:
                    messagebox.showerror(t("plan.title"), str(exc), parent=self.root)
                    return
                self._write_console(f"{t('fsops.folder_added', path=existing)}\n")
                self._set_status(t("fsops.folder_added", path=existing))
                self._after_fsops_change()
            return
        self._plan_and_run(lambda s: s.plan_mkdir(folder_id, name))

    def _catalog_rename_folder(self) -> None:
        folder_id = self._selected_catalog_folder_id()
        if folder_id is None or not self._fsops_guard():
            return
        current = self._fsops_service().folder(folder_id).name
        name = simpledialog.askstring(
            t("fsops.rename_folder"), t("fsops.rename_folder_name"), initialvalue=current, parent=self.root
        )
        if not name:
            return
        self._plan_and_run(lambda s: s.plan_rename_folder(folder_id, name.strip()))

    def _catalog_delete_empty_folder(self) -> None:
        folder_id = self._selected_catalog_folder_id()
        if folder_id is None or not self._fsops_guard():
            return
        self._plan_and_run(lambda s: s.plan_delete_empty_folder(folder_id))

    def _selected_catalog_folder_ids(self) -> list[int]:
        """Ids of every folder selected in the catalog tree (several with Ctrl/Shift)."""

        tree = getattr(self, "catalog_tree", None)
        if tree is None or getattr(self, "catalog_view_mode", "list") != "tree":
            return []
        ids: list[int] = []
        for iid in tree.selection():
            if not str(iid).startswith("folder:"):
                continue
            row = self.connection.execute(
                "SELECT id FROM catalog_folders WHERE lower(full_path) = lower(?)", (str(iid)[len("folder:"):],)
            ).fetchone()
            if row is not None:
                ids.append(int(row[0]))
        return ids

    def _catalog_move_folder(self) -> None:
        folder_ids = self._selected_catalog_folder_ids()
        if not folder_ids or not self._fsops_guard():
            return
        dest = pick_folder(self.root, self.connection, t("fsops.move_to"))
        if dest is None:
            return
        if len(folder_ids) == 1:
            self._plan_and_run(lambda s: s.plan_move_folder(folder_ids[0], dest))
        else:
            self._plan_and_run(lambda s: s.plan_move_folders(folder_ids, dest))

    def _catalog_move_account(self) -> None:
        account_id = self._selected_catalog_account_id()
        if account_id is None or not self._fsops_guard():
            return
        dest = pick_folder(self.root, self.connection, t("fsops.move_to"))
        if dest is None:
            return
        self._plan_and_run(lambda s: s.plan_move_account(account_id, dest))

    def _plan_and_run(self, make_plan) -> None:
        try:
            plan = make_plan(self._fsops_service())
        except FsOpsError as exc:
            messagebox.showerror(t("plan.title"), str(exc), parent=self.root)
            return
        self._run_plan(plan)

    def _open_fsops_history(self) -> None:
        open_history(self)

    # ------------------------------------------------------------ startup
    def _fsops_startup(self) -> None:
        """Complete/revert interrupted operations and re-sync the lite mirror."""

        try:
            service = self._fsops_service()
            if not service.is_online():
                return
            messages = service.recover()
            if messages:
                self._write_console("Operaciones de disco recuperadas:\n" + "\n".join(messages) + "\n")
                messagebox.showinfo(t("plan.title"), "\n".join(messages), parent=self.root)
                self._reload_catalog()
            self._mirror_lite_quietly()
            late = TrashService(self.connection).expired()
            if late:
                self._write_console(t("trash.expired_hint", count=len(late)) + "\n")
            self._refresh_staging_hint()
        except Exception as exc:  # noqa: BLE001 - never block start-up
            self._write_console(f"Recuperacion de operaciones de disco: {exc}\n")

    # -------------------------------------------------------------- menus
    def _popup_folder_menu(self, event: tk.Event, row: str) -> None:
        if row not in self.catalog_tree.selection():
            self.catalog_tree.selection_set(row)  # keep a multi-selection when right-clicking inside it
        menu = getattr(self, "catalog_folder_menu", None)
        if menu is None:
            menu = tk.Menu(self.root, tearoff=False)
            menu.add_command(label=t("fsops.new_folder"), command=self._catalog_new_folder)
            menu.add_command(label=t("fsops.rename_folder"), command=self._catalog_rename_folder)
            menu.add_command(label=t("fsops.move_to"), command=self._catalog_move_folder)
            menu.add_command(label=t("fsops.delete_empty"), command=self._catalog_delete_empty_folder)
            open_menu = tk.Menu(menu, tearoff=False)
            open_menu.add_command(label=t("viewer.menu_library"), command=self._viewer_catalog_folder)
            open_menu.add_command(label=t("fsops.copy_path"), command=self._catalog_copy_folder_path)
            menu.add_cascade(label=t("viewer.menu_open"), menu=open_menu)
            menu.add_separator()
            menu.add_command(label=t("scan.category"), command=self._sync_category)
            menu.add_command(label=t("chrome.menu"), command=self._chrome_scan_prepare)
            menu.add_command(label=t("acs.menu"), command=self._catalog_check_accounts)
            menu.add_separator()
            suffix_menu = tk.Menu(menu, tearoff=False)
            self._fill_catalog_suffix_menu(suffix_menu)
            menu.add_cascade(label=t("catalog.suffix_button"), menu=suffix_menu)
            self.catalog_folder_menu = menu
        state = "normal" if self._fsops_online() else "disabled"
        for index in range(4):
            menu.entryconfigure(index, state=state)
        count = len(self._selected_catalog_folder_ids())
        if count > 1:  # only "move" works on several folders at once
            for index in (0, 1, 3):
                menu.entryconfigure(index, state="disabled")
        menu.entryconfigure(2, label=t("fsops.move_folders", count=count) if count > 1 else t("fsops.move_to"))
        menu.tk_popup(event.x_root, event.y_root)
