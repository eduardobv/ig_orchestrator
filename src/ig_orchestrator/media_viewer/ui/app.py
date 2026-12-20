from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from ig_orchestrator.media_viewer import texts
from ig_orchestrator.media_viewer.ui.window import ViewerWindow


def run(folder: Path, state_file: Path, language: str, database: Path | None = None,
        library: Path | None = None, open_folder: Path | None = None,
        requests: Path | None = None) -> int:
    texts.load(language)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    first_time = not state_file.exists()
    window = ViewerWindow(folder, state_file, database, library)
    if first_time:
        window.showMaximized()
    else:
        window.show()
    if open_folder:
        window.show_folder(open_folder)
    if requests:
        window.listen(requests)
    return app.exec()
