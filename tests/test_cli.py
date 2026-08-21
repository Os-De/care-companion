"""The command line, exercised the way a caregiver would use it."""
import pytest

from carecompanion.cli import main


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("CARE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CARE_BRAIN", "offline")
    monkeypatch.setenv("CARE_PERSON_NAME", "Mary")
    monkeypatch.setenv("CARE_CAREGIVER_NAME", "Sarah")


def test_help_without_arguments(capsys):
    assert main([]) == 0
    assert "care" in capsys.readouterr().out


def test_add_and_list_reminders(capsys):
    assert main(["remind", "add", "morning tablet", "08:00",
                 "--kind", "medication", "--note", "blue box"]) == 0
    assert main(["remind", "list"]) == 0
    out = capsys.readouterr().out
    assert "morning tablet" in out and "blue box" in out


def test_turning_a_reminder_off_and_on(capsys):
    main(["remind", "add", "walk", "15:00"])
    main(["remind", "off", "1"])
    main(["remind", "list"])
    assert "(off)" in capsys.readouterr().out
    main(["remind", "on", "1"])
    main(["remind", "list"])
    assert "(off)" not in capsys.readouterr().out


def test_people(capsys):
    main(["people", "add", "Sarah", "--relationship", "daughter"])
    main(["people", "list"])
    assert "daughter" in capsys.readouterr().out


def test_today_report(capsys):
    main(["remind", "add", "lunch", "12:30", "--kind", "meal"])
    assert main(["today"]) == 0
    out = capsys.readouterr().out
    assert "Mary's day" in out


def test_doctor_reports_every_part(capsys):
    assert main(["doctor"]) == 0
    out = capsys.readouterr().out
    for part in ("data folder", "database", "brain", "voice"):
        assert part in out


def test_hardware_plan(capsys):
    assert main(["hardware", "--gpus", "12", "6"]) == 0
    out = capsys.readouterr().out
    assert "SUGGESTED LAYOUT" in out and "microphone" in out


def test_dashboard_refuses_to_expose_private_data(capsys):
    """Binding beyond this machine needs a deliberate flag."""
    assert main(["dashboard", "--host", "0.0.0.0"]) == 2
    assert "Refusing" in capsys.readouterr().out


def test_runnable_as_a_module(capsys):
    """`python -m carecompanion` must work when `care.exe` is not on PATH.

    On Windows pip routinely installs the script somewhere that is not on the
    user's PATH; a family member should not have to edit environment
    variables to give someone their reminders.
    """
    import runpy
    import sys

    argv = sys.argv[:]
    sys.argv = ["carecompanion", "--version"]
    try:
        with pytest.raises(SystemExit) as exc:
            runpy.run_module("carecompanion", run_name="__main__")
        assert exc.value.code == 0
    finally:
        sys.argv = argv
    assert "care" in capsys.readouterr().out
