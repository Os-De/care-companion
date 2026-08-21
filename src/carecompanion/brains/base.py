"""The small contract every brain implements."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


class BrainError(RuntimeError):
    """The model could not answer. Callers should fall back, never crash."""


@dataclass
class Message:
    role: str      # "system" | "user" | "assistant"
    content: str


class Brain(Protocol):
    name: str

    def reply(self, system: str, messages: Sequence[Message]) -> str:
        """Return one short spoken answer. Must never raise for network
        problems - raise BrainError instead so the caller can fall back."""
        ...

    def healthy(self) -> bool:
        """Cheap check: can this brain answer right now?"""
        ...
