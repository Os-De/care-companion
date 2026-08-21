import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from carecompanion.config import Settings  # noqa: E402
from carecompanion.storage import Store  # noqa: E402


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "test.db")
    yield s
    s.close()


@pytest.fixture
def settings(tmp_path):
    s = Settings()
    s.care.person_name = "Mary"
    s.care.caregiver_name = "Sarah"
    s.care.quiet_hours = "21:00-07:00"
    s.data_dir = tmp_path
    return s


class FailingBrain:
    """A brain that is always down - proves the companion keeps working."""
    name = "failing"

    def healthy(self):
        return False

    def reply(self, system, messages):
        from carecompanion.brains.base import BrainError
        raise BrainError("no server")


class ScriptedBrain:
    """Returns whatever we tell it to, and records what it was asked."""
    name = "scripted"

    def __init__(self, answer="I am here with you."):
        self.answer = answer
        self.seen_system = ""
        self.seen_messages = []

    def healthy(self):
        return True

    def reply(self, system, messages):
        self.seen_system = system
        self.seen_messages = list(messages)
        return self.answer


@pytest.fixture
def failing_brain():
    return FailingBrain()


@pytest.fixture
def scripted_brain():
    return ScriptedBrain()
