"""The tone. These tests are about dignity, not code."""
from datetime import datetime

from carecompanion.persona import (
    build_system_prompt,
    detect_intent,
    orientation_line,
    part_of_day,
    style_for,
)


def test_prompt_forbids_punishing_repetition():
    """The single most important rule in the whole project."""
    prompt = build_system_prompt("Mary").lower()
    for phrase in ("you already asked", "i just told you", "remember?", "as i said"):
        assert phrase in prompt, f"the prompt must explicitly forbid: {phrase}"
    assert "every asking is the first asking" in prompt


def test_prompt_forbids_quizzing_and_correcting():
    prompt = build_system_prompt("Mary").lower()
    assert "never quiz" in prompt
    assert "do not argue or correct" in prompt


def test_prompt_refuses_medical_advice():
    prompt = build_system_prompt("Mary", "Sarah").lower()
    assert "no medical advice" in prompt
    assert "sarah" in prompt          # points at the real carer instead


def test_prompt_handles_asking_for_someone_who_died():
    prompt = build_system_prompt("Mary").lower()
    assert "do not announce the death" in prompt


def test_prompt_includes_orientation_people_and_memories():
    prompt = build_system_prompt("Mary", "Sarah", "home",
                                 datetime(2026, 8, 12, 9, 0),
                                 memory="grew roses", people="Sarah (daughter)")
    assert "Wednesday" in prompt and "home" in prompt
    assert "grew roses" in prompt and "Sarah (daughter)" in prompt


def test_orientation_never_asks_a_question():
    line = orientation_line(datetime(2026, 8, 12, 15, 4), "home")
    assert "?" not in line
    assert "Wednesday" in line and "afternoon" in line and "home" in line


def test_orientation_at_night_reads_naturally():
    line = orientation_line(datetime(2026, 8, 21, 2, 53), "home")
    assert line.startswith("It is the middle of the night")
    assert "2:53" in line


def test_part_of_day():
    assert part_of_day(datetime(2026, 1, 1, 3)) == "the middle of the night"
    assert part_of_day(datetime(2026, 1, 1, 9)) == "morning"
    assert part_of_day(datetime(2026, 1, 1, 14)) == "afternoon"
    assert part_of_day(datetime(2026, 1, 1, 19)) == "evening"
    assert part_of_day(datetime(2026, 1, 1, 22)) == "night"


def test_intents():
    assert detect_intent("I'm frightened and lost") == "distress"
    assert detect_intent("where am I?") == "distress"      # also a distress cue
    assert detect_intent("what day is it") == "orientation"
    assert detect_intent("when I was a girl we had a farm") == "reminiscence"
    assert detect_intent("the tea is nice") == "conversation"


def test_distress_style_says_safe_first():
    assert "safe" in style_for("distress").lower()
    assert "do not explain" in style_for("distress").lower()


def test_reminder_style_never_nags():
    text = style_for("reminder", "Mary").lower()
    assert "never nag" in text and "no pressure" in text
