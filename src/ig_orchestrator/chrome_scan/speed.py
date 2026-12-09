"""Speed modes of a Chrome scan job (feat-gui-47; no Tk, no network).

A mode is a pair of ranges the script draws random waits from: between accounts (seconds) and between
steps — page loads, scrolls, likes — (milliseconds). The three modes and the default one are editable in
*Configuración > Chrome* and stored in ``app_settings``; the chosen mode travels inside the job, so
Chrome configures nothing. The script keeps its own safety floors (10 s between accounts, 1 s between steps).
"""

from __future__ import annotations

from dataclasses import dataclass
from sqlite3 import Connection

MODES = ("intense", "medium", "moderate")
DEFAULT_MODE = "medium"
DEFAULT_MODE_KEY = "chrome.speed.default"

ACCOUNTS_FLOOR_S = 10  # same floors as the userscript (JOB_CUENTA_MIN_S / JOB_PASO_MIN_MS)
ACCOUNTS_CEIL_S = 3600
STEPS_FLOOR_MS = 1000
STEPS_CEIL_MS = 600000


@dataclass(frozen=True, slots=True)
class SpeedProfile:
    mode: str
    accounts_s: tuple[int, int]
    steps_ms: tuple[int, int]

    def summary(self) -> str:
        return (
            f"{self.accounts_s[0]}–{self.accounts_s[1]} s entre cuentas · "
            f"{self.steps_ms[0] / 1000:g}–{self.steps_ms[1] / 1000:g} s entre pasos y likes"
        )


# Intense = the lowest waits we propose; medium = the original defaults; moderate = slower than medium.
DEFAULT_PROFILES: dict[str, SpeedProfile] = {
    "intense": SpeedProfile("intense", (10, 25), (1500, 3500)),
    "medium": SpeedProfile("medium", (20, 60), (2500, 6000)),
    "moderate": SpeedProfile("moderate", (45, 120), (5000, 12000)),
}


class SpeedSettingsError(ValueError):
    """A range is not a valid pair of integers within the safety limits."""


def _key(mode: str, field: str) -> str:
    return f"chrome.speed.{mode}.{field}"


def validate_profile(profile: SpeedProfile) -> None:
    low, high = profile.accounts_s
    if not ACCOUNTS_FLOOR_S <= low <= high <= ACCOUNTS_CEIL_S:
        raise SpeedSettingsError(
            f"{profile.mode}: entre cuentas debe cumplir {ACCOUNTS_FLOOR_S} ≤ mín ≤ máx ≤ {ACCOUNTS_CEIL_S} s"
        )
    low, high = profile.steps_ms
    if not STEPS_FLOOR_MS <= low <= high <= STEPS_CEIL_MS:
        raise SpeedSettingsError(
            f"{profile.mode}: entre pasos debe cumplir {STEPS_FLOOR_MS} ≤ mín ≤ máx ≤ {STEPS_CEIL_MS} ms"
        )


def _read(connection: Connection, key: str) -> str | None:
    try:
        row = connection.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    except Exception:  # v1 database or no table: defaults
        return None
    return None if row is None or not str(row[0]).strip() else str(row[0]).strip()


def _write(connection: Connection, key: str, value: str) -> None:
    connection.execute(
        "INSERT INTO app_settings (key, value, value_type, updated_at) VALUES (?, ?, 'TEXT', datetime('now'))"
        " ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (key, value),
    )


def load_profiles(connection: Connection) -> dict[str, SpeedProfile]:
    """The three profiles; a missing or invalid stored value falls back to that mode's default."""

    profiles: dict[str, SpeedProfile] = {}
    for mode in MODES:
        base = DEFAULT_PROFILES[mode]
        try:
            stored = SpeedProfile(
                mode,
                (
                    int(_read(connection, _key(mode, "accounts_min_s")) or base.accounts_s[0]),
                    int(_read(connection, _key(mode, "accounts_max_s")) or base.accounts_s[1]),
                ),
                (
                    int(_read(connection, _key(mode, "steps_min_ms")) or base.steps_ms[0]),
                    int(_read(connection, _key(mode, "steps_max_ms")) or base.steps_ms[1]),
                ),
            )
            validate_profile(stored)
        except (ValueError, SpeedSettingsError):
            stored = base
        profiles[mode] = stored
    return profiles


def load_default_mode(connection: Connection) -> str:
    value = _read(connection, DEFAULT_MODE_KEY)
    return value if value in MODES else DEFAULT_MODE


def save_profiles(connection: Connection, profiles: dict[str, SpeedProfile], default_mode: str) -> None:
    """Validate everything first, then store (nothing is written when any range is invalid)."""

    if default_mode not in MODES:
        raise SpeedSettingsError(f"Modo por defecto desconocido: {default_mode}")
    for mode in MODES:
        validate_profile(profiles[mode])
    for mode in MODES:
        profile = profiles[mode]
        _write(connection, _key(mode, "accounts_min_s"), str(profile.accounts_s[0]))
        _write(connection, _key(mode, "accounts_max_s"), str(profile.accounts_s[1]))
        _write(connection, _key(mode, "steps_min_ms"), str(profile.steps_ms[0]))
        _write(connection, _key(mode, "steps_max_ms"), str(profile.steps_ms[1]))
    _write(connection, DEFAULT_MODE_KEY, default_mode)
    connection.commit()
