"""``python -m ig_orchestrator.media_viewer --folder <carpeta>``."""

from __future__ import annotations

import argparse
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ig_orchestrator.media_viewer")
    parser.add_argument("--folder", type=Path, required=True, help="Download folder to browse.")
    parser.add_argument("--state", type=Path, default=Path("data/media_viewer_ui.ini"))
    parser.add_argument("--language", default="es")
    parser.add_argument("--database", type=Path, default=None, help="GUI database, to remember discards.")
    parser.add_argument("--library", type=Path, default=None,
                        help="Library folder instead of the configured one (to try on a copy).")
    parser.add_argument("--open", type=Path, default=None, help="Folder to start on.")
    parser.add_argument("--requests", type=Path, default=None,
                        help="File where the GUI asks an open viewer to show a folder.")
    args = parser.parse_args(argv)

    from ig_orchestrator.media_viewer.ui.app import run

    return run(args.folder, args.state, args.language, args.database, args.library,
               args.open, args.requests)


if __name__ == "__main__":
    raise SystemExit(main())
