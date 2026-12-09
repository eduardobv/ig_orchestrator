from __future__ import annotations

import pytest

from ig_orchestrator.chrome_scan.job import JobOptions, JobPlan
from ig_orchestrator.chrome_scan.speed import (
    DEFAULT_PROFILES,
    MODES,
    SpeedProfile,
    SpeedSettingsError,
    load_default_mode,
    load_profiles,
    save_profiles,
    validate_profile,
)
from ig_orchestrator.db import connect, init_gui_database


@pytest.fixture()
def conn(tmp_path):
    path = tmp_path / "orchestrator_gui.sqlite"
    init_gui_database(path)
    connection = connect(path)
    yield connection
    connection.close()


def test_defaults_are_the_agreed_table(conn):
    profiles = load_profiles(conn)
    assert profiles["intense"].accounts_s == (10, 25) and profiles["intense"].steps_ms == (1500, 3500)
    assert profiles["medium"].accounts_s == (20, 60) and profiles["medium"].steps_ms == (2500, 6000)
    assert profiles["moderate"].accounts_s == (45, 120) and profiles["moderate"].steps_ms == (5000, 12000)
    assert load_default_mode(conn) == "medium"
    assert all(validate_profile(p) is None for p in DEFAULT_PROFILES.values())


def test_roundtrip_and_default_mode(conn):
    profiles = load_profiles(conn)
    profiles["intense"] = SpeedProfile("intense", (12, 30), (2000, 4000))
    save_profiles(conn, profiles, "moderate")
    again = load_profiles(conn)
    assert again["intense"].accounts_s == (12, 30) and again["intense"].steps_ms == (2000, 4000)
    assert again["medium"] == DEFAULT_PROFILES["medium"]
    assert load_default_mode(conn) == "moderate"


@pytest.mark.parametrize(
    "accounts,steps",
    [((9, 20), (1500, 3000)), ((30, 20), (1500, 3000)), ((10, 20), (999, 3000)), ((10, 20), (3000, 2000)),
     ((10, 4000), (1500, 3000)), ((10, 20), (1500, 700000))],
)
def test_invalid_ranges_are_rejected_and_nothing_is_written(conn, accounts, steps):
    profiles = load_profiles(conn)
    profiles["intense"] = SpeedProfile("intense", accounts, steps)
    with pytest.raises(SpeedSettingsError):
        save_profiles(conn, profiles, "medium")
    assert load_profiles(conn)["intense"] == DEFAULT_PROFILES["intense"]
    assert conn.execute("SELECT COUNT(*) FROM app_settings WHERE key LIKE 'chrome.speed.%'").fetchone()[0] == 0


def test_unknown_default_mode_is_rejected(conn):
    with pytest.raises(SpeedSettingsError):
        save_profiles(conn, load_profiles(conn), "turbo")


def test_corrupted_stored_value_falls_back_to_default(conn):
    conn.execute(
        "INSERT INTO app_settings (key, value, value_type, updated_at)"
        " VALUES ('chrome.speed.medium.accounts_min_s', 'abc', 'TEXT', 'x')"
    )
    conn.execute(
        "INSERT INTO app_settings (key, value, value_type, updated_at)"
        " VALUES ('chrome.speed.default', 'turbo', 'TEXT', 'x')"
    )
    assert load_profiles(conn)["medium"] == DEFAULT_PROFILES["medium"]
    assert load_default_mode(conn) == "medium"


def test_job_carries_the_mode_and_its_delays():
    profile = DEFAULT_PROFILES["moderate"]
    options = JobOptions(
        delay_between_accounts_s=profile.accounts_s,
        delay_between_steps_ms=profile.steps_ms,
        speed_mode="moderate",
    ).clamped()
    data = JobPlan("folder", "x", options=options, job_id="j", created_at="c").to_dict()
    assert data["options"]["speed_mode"] == "moderate"
    assert data["options"]["delay_between_accounts_s"] == [45, 120]
    assert data["options"]["delay_between_steps_ms"] == [5000, 12000]
    assert set(MODES) == set(DEFAULT_PROFILES)
