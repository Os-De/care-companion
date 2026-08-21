"""Voice availability (must degrade, never crash) and settings loading."""
import builtins

from carecompanion.config import Settings
from carecompanion.voice import client as voice_client


def test_missing_package_is_reported_kindly(monkeypatch):
    real = builtins.__import__

    def fake(name, *a, **k):
        if name == "openai":
            raise ImportError("no openai")
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake)
    ok, why = voice_client.voice_available()
    assert ok is False
    assert "openai" in why and "pip install" in why


def test_missing_sound_card_degrades_instead_of_crashing(monkeypatch):
    """sounddevice raises OSError (not ImportError) with no PortAudio.

    A care machine without a sound card must fall back to text, not die.
    """
    real = builtins.__import__

    def fake(name, *a, **k):
        if name == "sounddevice":
            raise OSError("PortAudio library not found")
        if name in ("numpy", "openai"):
            return real("json")        # stand in for a package that imports fine
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake)
    ok, why = voice_client.voice_available()
    assert ok is False
    assert "audio not usable" in why and "portaudio" in why.lower()


def test_speak_exactly_wraps_the_line():
    out = voice_client._speak_exactly("It is Wednesday.")
    assert "It is Wednesday." in out
    assert "slowly" in out


def test_settings_defaults_are_local_and_private():
    s = Settings()
    assert s.brain.provider == "local"
    assert "127.0.0.1" in s.brain.base_url
    assert s.vision.enabled is False          # camera off unless asked for
    assert s.brain.max_tokens <= 300          # short answers on purpose


def test_settings_read_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("CARE_PERSON_NAME", "Mary")
    monkeypatch.setenv("CARE_BRAIN", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret-key")
    monkeypatch.setenv("CARE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CARE_QUIET_HOURS", "22:00-06:30")
    s = Settings.load()
    assert s.care.person_name == "Mary"
    assert s.brain.provider == "anthropic"
    assert s.brain.api_key == "secret-key"
    assert s.care.quiet_hours == "22:00-06:30"


def test_api_key_is_never_printed(monkeypatch, tmp_path):
    monkeypatch.setenv("CARE_BRAIN", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-do-not-leak")
    monkeypatch.setenv("CARE_DATA_DIR", str(tmp_path))
    s = Settings.load()
    assert "sk-do-not-leak" not in str(s.to_dict())
    assert "sk-do-not-leak" not in s.summary()


def test_bad_numbers_in_the_environment_fall_back(monkeypatch, tmp_path):
    monkeypatch.setenv("CARE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CARE_REMINDER_REPEAT_MINUTES", "not-a-number")
    s = Settings.load()
    assert s.care.reminder_repeat_minutes == 10
