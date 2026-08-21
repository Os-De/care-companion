"""The brain that always works.

No model, no network, no GPU. It cannot chat, but it can do the things that
must never fail: say the day and time, give a reminder kindly, answer a
frightened question with reassurance, and keep the person company with simple
warmth. Used automatically whenever the real brain is unreachable.
"""
from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import datetime

from ..persona import detect_intent, needs_orientation, orientation_line
from .base import Message

# Every comfort line says two things: you are safe, and you are not alone.
# Those are the two facts a frightened person needs, so no variation omits one.
COMFORT = [
    "You are safe. I am right here with you.",
    "It's all right. I am here, and you are safe.",
    "You are safe, and I am here with you. Take your time.",
]
WARM = [
    "I'm glad you're here.",
    "It's nice to talk with you.",
    "I like sitting with you.",
]
UNSURE = [
    "I'm not sure about that one. Shall we ask {caregiver} later?",
    "I don't know that. We could ask {caregiver} when they come.",
]
LISTENING = [
    "Tell me more about that.",
    "That sounds lovely. What else do you remember?",
    "I would like to hear about it.",
]


class OfflineBrain:
    name = "offline"

    def __init__(self, person_name: str = "", caregiver_name: str = "", place: str = ""):
        self.person_name = person_name
        self.caregiver_name = caregiver_name or "your family"
        self.place = place

    def healthy(self) -> bool:
        return True

    def reply(self, system: str, messages: Sequence[Message]) -> str:
        last = ""
        for m in reversed(list(messages)):
            if m.role == "user":
                last = m.content
                break
        intent = detect_intent(last)
        if intent == "orientation":
            return orientation_line(datetime.now(), self.place)
        if intent == "distress":
            comfort = random.choice(COMFORT)
            # "Where am I?" is frightened AND a real question. Comfort first,
            # then answer it - being told only "you are safe" while still not
            # knowing where you are is its own small torment.
            if needs_orientation(last):
                return f"{comfort} {orientation_line(datetime.now(), self.place)}"
            return f"{comfort} Would you like to sit down for a moment?"
        if intent == "reminiscence":
            return random.choice(LISTENING)
        if not last.strip():
            return random.choice(WARM)
        if last.strip().endswith("?"):
            return random.choice(UNSURE).format(caregiver=self.caregiver_name)
        return random.choice(WARM) + " " + random.choice(LISTENING)
