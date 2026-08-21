"""Settings for Care Companion.

Everything is configurable from one place: a .env file, environment
variables, or config/settings.toml. Nothing here needs to be edited to get
started - the defaults run fully offline on one machine.
"""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from pathlib import Path


def _default_root() -> Path:
    """Where .env and the data folder live.

    Running from a source checkout (a git clone or an unzipped folder), they
    sit beside the code - the natural place for the family setting this up.
    But when the package was installed into site-packages ("pip install
    care-companion" rather than "-e ."), files must NOT land inside Python's
    own folders - they go to a care-companion folder in the home directory.
    """
    here = Path(__file__).resolve()
    for up in list(here.parents)[:3]:
        if (up / "pyproject.toml").exists():
            return up
    if (Path.cwd() / ".env").exists():      # run from a folder already set up
        return Path.cwd()
    return Path.home() / ".care-companion"


PROJECT_ROOT = _default_root()
DATA_DIR = Path(os.environ.get("CARE_DATA_DIR", PROJECT_ROOT / "data"))


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_bool(name: str, default: bool = False) -> bool:
    raw = _env(name)
    if not raw:
        return default
    return raw.lower() in ("1", "true", "yes", "on")


def _env_float(name: str, default: float) -> float:
    try:
        return float(_env(name) or default)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(float(_env(name) or default))
    except ValueError:
        return default


def load_dotenv(path: Path | None = None) -> None:
    """Read a .env file into the environment (no dependency needed)."""
    path = path or (PROJECT_ROOT / ".env")
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


@dataclass
class BrainSettings:
    """Which language model answers, and where it runs."""

    provider: str = "local"          # local | openai | anthropic | echo
    base_url: str = "http://127.0.0.1:8080/v1"   # local OpenAI-compatible server
    model: str = "local-model"
    api_key: str = ""
    temperature: float = 0.6
    max_tokens: int = 220            # short answers on purpose
    timeout_s: float = 60.0


@dataclass
class VoiceSettings:
    """The speech server (speech-to-speech realtime, OpenAI-compatible)."""

    enabled: bool = True
    host: str = "127.0.0.1"
    port: int = 8765
    # A calm, natural, standard voice. NO voice cloning, no character.
    speaker: str = "Aiden"
    speech_rate: float = 0.9         # a little slower than normal, for clarity
    input_device: str | None = None
    output_device: str | None = None


@dataclass
class CareSettings:
    """Who is being cared for, and how the companion behaves."""

    person_name: str = "friend"
    caregiver_name: str = ""
    caregiver_email: str = ""
    place: str = "home"              # said aloud: "You are at home."
    timezone: str = "local"
    # Gentle repetition: how long before the same reminder is offered again
    reminder_repeat_minutes: int = 10
    reminder_max_repeats: int = 3
    # Silence before the companion checks in warmly
    check_in_after_minutes: int = 45
    # Gentle memory refreshing: at most one remembered detail is offered back
    # per this many minutes ("a few times a day"). 0 turns it off.
    memory_lane_minutes: int = 180
    # Never mention that a question was already asked
    tolerate_repetition: bool = True
    quiet_hours: str = "21:00-07:00"


@dataclass
class VisionSettings:
    enabled: bool = False            # off by default: privacy first
    camera_index: int = 0
    recognise_faces: bool = True
    save_photos: bool = True


@dataclass
class Settings:
    brain: BrainSettings = field(default_factory=BrainSettings)
    voice: VoiceSettings = field(default_factory=VoiceSettings)
    care: CareSettings = field(default_factory=CareSettings)
    vision: VisionSettings = field(default_factory=VisionSettings)
    data_dir: Path = field(default_factory=lambda: DATA_DIR)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "care.db"

    @classmethod
    def load(cls) -> Settings:
        load_dotenv()
        s = cls()
        s.brain.provider = _env("CARE_BRAIN", s.brain.provider).lower()
        s.brain.base_url = _env("CARE_BRAIN_URL", s.brain.base_url)
        s.brain.model = _env("CARE_BRAIN_MODEL", s.brain.model)
        s.brain.temperature = _env_float("CARE_BRAIN_TEMPERATURE", s.brain.temperature)
        s.brain.max_tokens = _env_int("CARE_BRAIN_MAX_TOKENS", s.brain.max_tokens)
        if s.brain.provider == "openai":
            s.brain.api_key = _env("OPENAI_API_KEY")
            s.brain.base_url = _env("CARE_BRAIN_URL", "https://api.openai.com/v1")
            s.brain.model = _env("CARE_BRAIN_MODEL", "gpt-4o-mini")
        elif s.brain.provider == "anthropic":
            s.brain.api_key = _env("ANTHROPIC_API_KEY")
            s.brain.base_url = _env("CARE_BRAIN_URL", "https://api.anthropic.com/v1")
            s.brain.model = _env("CARE_BRAIN_MODEL", "claude-sonnet-4-5")

        s.voice.enabled = _env_bool("CARE_VOICE", s.voice.enabled)
        s.voice.host = _env("CARE_VOICE_HOST", s.voice.host)
        s.voice.port = _env_int("CARE_VOICE_PORT", s.voice.port)
        s.voice.speaker = _env("CARE_VOICE_SPEAKER", s.voice.speaker)
        s.voice.speech_rate = _env_float("CARE_SPEECH_RATE", s.voice.speech_rate)
        s.voice.input_device = _env("CARE_INPUT_DEVICE") or None
        s.voice.output_device = _env("CARE_OUTPUT_DEVICE") or None

        s.care.person_name = _env("CARE_PERSON_NAME", s.care.person_name)
        s.care.caregiver_name = _env("CARE_CAREGIVER_NAME", s.care.caregiver_name)
        s.care.place = _env("CARE_PLACE", s.care.place)
        s.care.caregiver_email = _env("CARE_CAREGIVER_EMAIL", s.care.caregiver_email)
        s.care.reminder_repeat_minutes = _env_int(
            "CARE_REMINDER_REPEAT_MINUTES", s.care.reminder_repeat_minutes)
        s.care.reminder_max_repeats = _env_int(
            "CARE_REMINDER_MAX_REPEATS", s.care.reminder_max_repeats)
        s.care.check_in_after_minutes = _env_int(
            "CARE_CHECK_IN_MINUTES", s.care.check_in_after_minutes)
        s.care.memory_lane_minutes = _env_int(
            "CARE_MEMORY_MINUTES", s.care.memory_lane_minutes)
        s.care.quiet_hours = _env("CARE_QUIET_HOURS", s.care.quiet_hours)

        s.vision.enabled = _env_bool("CARE_VISION", s.vision.enabled)
        s.vision.camera_index = _env_int("CARE_CAMERA_INDEX", s.vision.camera_index)
        s.vision.recognise_faces = _env_bool("CARE_RECOGNISE_FACES",
                                             s.vision.recognise_faces)

        s.data_dir = Path(_env("CARE_DATA_DIR", str(s.data_dir)))
        s.data_dir.mkdir(parents=True, exist_ok=True)
        return s

    def summary(self) -> str:
        brain = f"{self.brain.provider} ({self.brain.model})"
        voice = (f"{self.voice.host}:{self.voice.port} speaker={self.voice.speaker}"
                 if self.voice.enabled else "off (text only)")
        return (f"person: {self.care.person_name} (at {self.care.place})\n"
                f"brain : {brain}\nvoice : {voice}\ndata  : {self.data_dir}")

    def to_dict(self) -> dict:
        d = asdict(self)
        d["data_dir"] = str(self.data_dir)
        d["brain"]["api_key"] = "***" if self.brain.api_key else ""
        return d
