"""Open the media viewer (its own process) from the GUI (feat-gui-70; on a folder, feat-gui-74)."""

from __future__ import annotations

from pathlib import Path
from tkinter import messagebox

from ig_orchestrator.gui.batches.resume import resolve_account_download_folder
from ig_orchestrator.gui.i18n import current_language, t
from ig_orchestrator.library.fsops import FsOperationService, FsOpsError
from ig_orchestrator.media_viewer import launch as viewer_launch

_CHECK_MS = 2500


class MediaViewerMixin:
    _media_viewer_process = None

    def _open_media_viewer(self, open_folder: Path | None = None) -> None:
        """Start the viewer on ``open_folder``; if it is already open, take it there."""

        data_folder = self.settings.sqlite_gui_db_path.resolve().parent
        requests = data_folder / "media_viewer_open.txt"
        process = self._media_viewer_process
        if process is not None and process.poll() is None:
            try:
                viewer_launch.request_folder(requests, open_folder)
            except OSError as exc:
                messagebox.showerror(t("error"), str(exc), parent=self.root)
            return
        missing = viewer_launch.missing_dependencies()
        if missing:
            messagebox.showwarning(
                t("viewer.title"),
                t("viewer.launch.missing", modules=", ".join(missing),
                  command=viewer_launch.INSTALL_HINT),
                parent=self.root,
            )
            return
        folder = self.settings.telegram_desktop_download_folder
        if not folder.is_dir():
            messagebox.showwarning(
                t("viewer.title"), t("viewer.missing_folder", path=folder), parent=self.root
            )
            return
        log_file = data_folder / "media_viewer.log"
        try:
            requests.unlink(missing_ok=True)  # left by a viewer that is gone
            self._media_viewer_process = viewer_launch.launch(
                folder, data_folder / "media_viewer_ui.ini", current_language(), log_file,
                self.settings.sqlite_gui_db_path.resolve(), open_folder, requests,
            )
        except OSError as exc:
            messagebox.showerror(t("error"), str(exc), parent=self.root)
            return
        self.root.after(_CHECK_MS, self._check_media_viewer, self._media_viewer_process, log_file)

    def _check_media_viewer(self, process, log_file, starting: bool = True) -> None:
        """A viewer that dies on start would otherwise fail without a word; when it closes, what
        was discarded in it goes to the other instances (feat-uc4-11)."""

        code = process.poll()
        if code is None:
            self.root.after(_CHECK_MS, self._check_media_viewer, process, log_file, False)
            return
        if starting and code != 0:
            messagebox.showerror(
                t("error"), t("viewer.launch.failed", log=log_file), parent=self.root
            )
            return
        getattr(self, "_auto_discards", lambda: None)()

    # -- on a folder ---------------------------------------------------------
    def _viewer_tell(self, message: str) -> None:
        messagebox.showinfo(t("viewer.title"), message, parent=self.root)

    def _view_downloads_of(self, username: str, account_id: int | None = None) -> None:
        folder = resolve_account_download_folder(
            self.connection, account_id=account_id, username=username,
            working_folder_setting=self.settings.working_folder,
        )
        root = self.settings.telegram_desktop_download_folder
        if folder is None:
            folder = root / username
        if not folder.is_dir():
            self._viewer_tell(t("viewer.open.no_downloads", username=username))
        elif not folder.is_relative_to(root):  # the viewer only knows that folder and the library
            self._viewer_tell(t("viewer.open.outside", path=folder))
        else:
            self._open_media_viewer(folder)

    def _view_library_folder(self, rel_path: str) -> None:
        try:
            folder = Path(FsOperationService(self.connection).abs(rel_path))
        except FsOpsError as exc:
            self._viewer_tell(str(exc))
            return
        if folder.is_dir():
            self._open_media_viewer(folder)
        else:
            self._viewer_tell(t("viewer.open.not_there", path=folder))

    def _view_library_of(self, username: str) -> None:
        row = self.connection.execute(
            "SELECT rel_path FROM catalog_accounts WHERE username = ? COLLATE NOCASE", (username,)
        ).fetchone()
        if not row or not row[0]:
            self._viewer_tell(t("viewer.open.no_library", username=username))
            return
        self._view_library_folder(str(row[0]))

    # catalog: the first of the selected accounts or folders
    def _viewer_catalog_library(self) -> None:
        for username in self._selected_catalog_usernames()[:1]:
            self._view_library_of(username)

    def _viewer_catalog_downloads(self) -> None:
        for username in self._selected_catalog_usernames()[:1]:
            self._view_downloads_of(username)

    def _viewer_catalog_folder(self) -> None:
        for folder_id in self._selected_catalog_folder_ids()[:1]:
            try:
                rel_path = FsOperationService(self.connection).folder(folder_id).rel_path
            except FsOpsError as exc:
                self._viewer_tell(str(exc))
                return
            self._view_library_folder(rel_path)

    # accounts of the batch
    def _viewer_batch_account(self):
        index = self.selected_index
        if index is None or not 0 <= index < len(self.accounts):
            self._viewer_tell(t("viewer.open.no_account"))
            return None
        return self.accounts[index]

    def _viewer_batch_downloads(self) -> None:
        if account := self._viewer_batch_account():
            runtime = self.runtime_progress.get(account.username.casefold())
            self._view_downloads_of(account.username, runtime.account_id if runtime else None)

    def _viewer_batch_library(self) -> None:
        if account := self._viewer_batch_account():
            self._view_library_of(account.username)
