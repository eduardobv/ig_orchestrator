"""Viewer texts, read from the GUI locale files without importing the Tk app."""

from __future__ import annotations

import json
from pathlib import Path

LOCALES_DIR = Path(__file__).resolve().parents[1] / "gui" / "shared" / "locales"

_catalog: dict[str, str] = {}


def load(language: str = "es") -> None:
    path = LOCALES_DIR / f"{language.strip().lower()}.json"
    if not path.is_file():
        path = LOCALES_DIR / "es.json"
    _catalog.clear()
    _catalog.update(json.loads(path.read_text(encoding="utf-8")))


def t(key: str, **values: object) -> str:
    if not _catalog:
        load()
    template = _catalog.get(key, key)
    return template.format(**values) if values else template
