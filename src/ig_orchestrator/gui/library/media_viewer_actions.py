"""Open the media viewer (its own process) from the GUI (feat-gui-70)."""

from __future__ import annotations

from tkinter import messagebox

from ig_orchestrator.gui.i18n import current_language, t
from ig_orchestrator.media_viewer import launch as viewer_launch

_CHECK_MS = 2500


class MediaViewerMixin:
    _media_viewer_process = None

    def _open_media_viewer(self) -> None:
        process = self._media_viewer_process
        if process is not None and process.poll() is None:
            messagebox.showinfo(t("viewer.title"), t("viewer.launch.running"), parent=self.root)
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
        data_folder = self.settings.sqlite_gui_db_path.resolve().parent
        log_file = data_folder / "media_viewer.log"
        try:
            self._media_viewer_process = viewer_launch.launch(
                folder, data_folder / "media_viewer_ui.ini", current_language(), log_file,
                self.settings.sqlite_gui_db_path.resolve(),
            )
        except OSError as exc:
            messagebox.showerror(t("error"), str(exc), parent=self.root)
            return
        self.root.after(_CHECK_MS, self._check_media_viewer, self._media_viewer_process, log_file)

    def _check_media_viewer(self, process, log_file) -> None:
        """A viewer that dies on start would otherwise fail without a word."""

        if process.poll() not in (None, 0):
            messagebox.showerror(
                t("error"), t("viewer.launch.failed", log=log_file), parent=self.root
            )
