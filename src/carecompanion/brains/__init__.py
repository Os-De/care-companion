"""Where the words come from.

Four interchangeable brains, chosen with one setting:
  local      any OpenAI-compatible server (llama.cpp, LM Studio, Ollama, vLLM)
  openai     the OpenAI API
  anthropic  the Anthropic API
  offline    no model at all - still gives reminders, orientation and comfort

The offline brain matters: if the network drops or a model fails to load, the
companion must not go silent on someone who depends on it. Reminders and
"what day is it" keep working, always.
"""
from __future__ import annotations

from .anthropic_api import AnthropicBrain
from .base import Brain, BrainError, Message
from .offline import OfflineBrain
from .openai_compat import OpenAICompatBrain


def make_brain(settings) -> Brain:
    """Build the brain named in settings, with a safe fallback."""
    provider = (settings.brain.provider or "local").lower()
    if provider in ("offline", "echo", "none"):
        # The offline brain should still know who it is talking to and where.
        care = getattr(settings, "care", None)
        return OfflineBrain(getattr(care, "person_name", ""),
                            getattr(care, "caregiver_name", ""),
                            getattr(care, "place", ""))
    if provider == "anthropic":
        return AnthropicBrain(settings.brain)
    # local, openai and anything else OpenAI-shaped share one client
    return OpenAICompatBrain(settings.brain)


__all__ = ["Brain", "BrainError", "Message", "OfflineBrain",
           "OpenAICompatBrain", "AnthropicBrain", "make_brain"]
