"""Owner id rules: an Instagram owner id is digits only (0-9). It ends up in every renamed file name."""

from __future__ import annotations

import re

_OWNER_ID_RE = re.compile(r"[0-9]+")

OWNER_ID_RULE = "El Owner Id debe ser numerico: solo digitos de 0 a 9, sin espacios, letras ni simbolos."


def is_valid_owner_id(value: str | None) -> bool:
    """True for a non-empty string made only of ASCII digits (already stripped by the caller)."""

    return bool(value) and _OWNER_ID_RE.fullmatch(value) is not None


def owner_id_problem(value: str | None, *, required: bool = True) -> str | None:
    """Human message when *value* is not a valid owner id, else ``None``. Empty is a problem only if *required*."""

    text = (value or "").strip()
    if not text:
        return "El Owner Id esta vacio" if required else None
    if not is_valid_owner_id(text):
        shown = text if len(text) <= 40 else text[:37] + "..."
        return f"El Owner Id '{shown}' no es valido. {OWNER_ID_RULE}"
    return None
