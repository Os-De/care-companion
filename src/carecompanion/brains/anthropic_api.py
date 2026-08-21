"""The Anthropic Messages API, over the standard library only."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Sequence

from .base import BrainError, Message

API_VERSION = "2023-06-01"


class AnthropicBrain:
    def __init__(self, cfg):
        self.cfg = cfg
        self.name = f"anthropic:{cfg.model}"

    def healthy(self) -> bool:
        return bool(self.cfg.api_key)

    def reply(self, system: str, messages: Sequence[Message]) -> str:
        if not self.cfg.api_key:
            raise BrainError("ANTHROPIC_API_KEY is not set")
        # Anthropic takes the system prompt separately and only user/assistant turns
        turns = [{"role": ("assistant" if m.role == "assistant" else "user"),
                  "content": m.content} for m in messages if m.role != "system"]
        if not turns:
            turns = [{"role": "user", "content": "Hello"}]
        payload = {
            "model": self.cfg.model,
            "max_tokens": self.cfg.max_tokens,
            "temperature": self.cfg.temperature,
            "system": system,
            "messages": turns,
        }
        url = self.cfg.base_url.rstrip("/") + "/messages"
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json",
                     "x-api-key": self.cfg.api_key,
                     "anthropic-version": API_VERSION})
        try:
            with urllib.request.urlopen(req, timeout=self.cfg.timeout_s) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:300]
            raise BrainError(f"{exc.code} from Anthropic: {body}") from exc
        except Exception as exc:  # noqa: BLE001
            raise BrainError(f"could not reach Anthropic: {exc}") from exc
        try:
            parts = data.get("content") or []
            return "".join(p.get("text", "") for p in parts).strip()
        except Exception as exc:  # noqa: BLE001
            raise BrainError(f"unexpected reply shape: {str(data)[:200]}") from exc
