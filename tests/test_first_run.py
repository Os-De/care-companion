"""Guards born from real first runs - on Windows, and on Ubuntu under WSL.

The very first `care talk` on Windows crashed with ValueError("Invalid
format string"), because %-d is a Linux-only strftime code. These tests make
sure no platform-dependent format code ever comes back, and that the rough
edges the first real setup transcript exposed stay smooth.
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from carecompanion import cli
from carecompanion.companion import _spoken_time
from carecompanion.config import Settings
from carecompanion.persona import friendly_clock, orientation_line
from carecompanion.storage import Store, normalise_kind, normalise_time

SRC = Path(__file__).resolve().parent.parent / "src"


# ------------------------------------------------------- platform-safe dates
def test_no_platform_strftime_codes_anywhere():
    """%-d / %-I are Linux-only; %#d / %#I are Windows-only. Neither may
    appear in a strftime call, ever again."""
    bad = re.compile(r"strftime\([^)]*%[-#]")
    for path in SRC.rglob("*.py"):
        assert not bad.search(path.read_text(encoding="utf-8")), path


def test_orientation_line_runs_for_every_hour_of_the_day():
    for hour in range(24):
        line = orientation_line(datetime(2026, 8, 21, hour, 7), "home")
        assert "Friday" in line and "21st of August" in line and "You are at home." in line


def test_dates_have_no_leading_zero():
    line = orientation_line(datetime(2026, 8, 3, 15, 0))
    assert "3rd of August" in line and "03" not in line


def test_friendly_clock_edges():
    assert friendly_clock(datetime(2026, 1, 1, 0, 5)) == "12:05"    # midnight
    assert friendly_clock(datetime(2026, 1, 1, 12, 30)) == "12:30"  # noon
    assert friendly_clock(datetime(2026, 1, 1, 8, 5)) == "8:05"
    assert friendly_clock(datetime(2026, 1, 1, 23, 59)) == "11:59"


def test_spoken_time_matches_friendly_clock():
    for hour, minute in ((0, 0), (9, 5), (12, 0), (19, 30)):
        when = datetime(2026, 1, 1, hour, minute)
        assert _spoken_time(when) == friendly_clock(when)


# ------------------------------------------------------------ forgiving kinds
def test_kinds_understand_everyday_words():
    assert normalise_kind("meal and rest") == "meal"       # the real transcript
    assert normalise_kind("pill") == "medication"
    assert normalise_kind("morning tablet") == "medication"
    assert normalise_kind("lunch") == "meal"
    assert normalise_kind("cup of tea") == "drink"
    assert normalise_kind("doctor") == "appointment"
    assert normalise_kind("a walk") == "activity"
    assert normalise_kind("nap") == "rest"
    assert normalise_kind("MEDICATION") == "medication"


def test_kinds_do_not_match_inside_other_words():
    # "theatre" contains the letters e-a-t; it must not become a meal.
    assert normalise_kind("theatre trip") == "other"
    assert normalise_kind("") == "other"
    assert normalise_kind("something unusual") == "other"


def test_store_normalises_kind_on_add(tmp_path):
    store = Store(tmp_path / "care.db")
    rid = store.add_reminder("lunch", "12:30", "meal and rest", "daily", "")
    rem = [r for r in store.list_reminders() if r.id == rid][0]
    assert rem.kind == "meal"
    store.close()


# ----------------------------------------------------------------- CARE_PLACE
def test_place_is_loaded_from_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("CARE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CARE_PLACE", "12 Example Street")
    settings = Settings.load()
    assert settings.care.place == "12 Example Street"


def test_companion_says_the_saved_place(tmp_path, monkeypatch):
    from carecompanion.companion import Companion

    monkeypatch.setenv("CARE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CARE_PLACE", "12 Example Street")
    monkeypatch.setenv("CARE_BRAIN", "offline")
    settings = Settings.load()
    comp = Companion(settings, Store(tmp_path / "care.db"))
    reply = comp.hear("where am i", now=datetime(2026, 8, 21, 15, 0))
    assert "12 Example Street" in reply
    comp.store.close()


# ------------------------------------------------- the real setup, replayed
def test_setup_replays_the_first_real_transcript(tmp_path, monkeypatch):
    """Exactly what the first real user typed - including the answers that
    used to be mishandled ("meal and rest" -> other, note "no" stored)."""
    answers = iter([
        "Oscar",                # who is it for
        "Mona",                 # carer
        "12 example street",     # place
        "4",                    # brain: offline (nothing else on this machine)
        "lunch",                # first reminder
        "12:30",
        "meal and rest",        # the kind that used to vanish into "other"
        "no",                   # the note that used to be stored as "no"
        "",                     # empty line ends the loop
    ])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    monkeypatch.setattr(cli, "PROJECT_ROOT", tmp_path)
    monkeypatch.setenv("CARE_DATA_DIR", str(tmp_path))
    settings = Settings.load()

    assert cli.cmd_setup(None, settings) == 0

    env_text = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "CARE_PERSON_NAME=Oscar" in env_text
    assert "CARE_PLACE=12 example street" in env_text
    assert "CARE_BRAIN=offline" in env_text
    assert "CARE_BRAIN_URL" not in env_text      # only written for local

    store = Store(settings.db_path)
    rems = store.list_reminders()
    assert len(rems) == 1
    assert rems[0].kind == "meal"
    assert rems[0].at_time == "12:30"
    assert rems[0].note == ""                    # "no" means no note
    store.close()


def test_setup_keeps_hand_added_env_lines(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("CARE_QUIET_HOURS=20:00-08:00\n",
                                   encoding="utf-8")
    answers = iter(["May", "Sam", "home", "1", ""])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    monkeypatch.setattr(cli, "PROJECT_ROOT", tmp_path)
    monkeypatch.setenv("CARE_DATA_DIR", str(tmp_path))
    assert cli.cmd_setup(None, Settings.load()) == 0
    env_text = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "CARE_QUIET_HOURS=20:00-08:00" in env_text     # survived
    assert "CARE_BRAIN=local" in env_text
    assert "CARE_BRAIN_URL=http://127.0.0.1:8080/v1" in env_text


def test_normalise_time_still_answers_kindly():
    assert normalise_time("8") == "08:00"
    assert normalise_time("7pm") == "19:00"
    assert normalise_time("") == "09:00"


# ------------------------------------------------- the no-install launcher
def test_care_py_runs_with_no_install_at_all(tmp_path):
    """python care.py must work from a bare copy of the folder - the path for
    a family with no pip, no PATH and no patience for either."""
    import subprocess
    import sys

    root = Path(__file__).resolve().parent.parent
    out = subprocess.run(
        [sys.executable, str(root / "care.py"), "--version"],
        capture_output=True, text=True, timeout=60,
        cwd=tmp_path,       # from anywhere, not just the project folder
        env={"CARE_DATA_DIR": str(tmp_path), "PATH": "", "SYSTEMROOT": ""},
    )
    assert out.returncode == 0, out.stderr
    assert "care" in out.stdout
