"""Any OpenAI-shaped chat API: llama.cpp, LM Studio, Ollama, vLLM, OpenAI.

Uses only the Python standard library, so the project installs with no
required dependencies. If the `openai` package happens to be present it is
NOT needed - this keeps the footprint small on a care machine.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Sequence

from .base import BrainError, Message


class OpenAICompatBrain:
    def __init__(self, cfg):
        self.cfg = cfg
        self.name = f"{cfg.provider}:{cfg.model}"

    # ------------------------------------------------------------------ helpers
    def _post(self, path: str, payload: dict, timeout: float | None = None) -> dict:
        url = self.cfg.base_url.rstrip("/") + path
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.cfg.api_key:
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.cfg.timeout_s) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:300]
            raise BrainError(f"{exc.code} from {url}: {body}") from exc
        except Exception as exc:  # noqa: BLE001
            raise BrainError(f"could not reach {url}: {exc}") from exc

    # --------------------------------------------------------------------- api
    def healthy(self) -> bool:
        try:
            url = self.cfg.base_url.rstrip("/") + "/models"
            headers = {}
            if self.cfg.api_key:
                headers["Authorization"] = f"Bearer {self.cfg.api_key}"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status == 200
        except Exception:  # noqa: BLE001
            return False

    def reply(self, system: str, messages: Sequence[Message]) -> str:
        payload = {
            "model": self.cfg.model,
            "temperature": self.cfg.temperature,
            "max_tokens": self.cfg.max_tokens,
            "messages": ([{"role": "system", "content": system}] +
                         [{"role": m.role, "content": m.content} for m in messages]),
        }
        data = self._post("/chat/completions", payload)
        try:
            return (data["choices"][0]["message"]["content"] or "").strip()
        except (KeyError, IndexError, TypeError) as exc:
            raise BrainError(f"unexpected reply shape: {str(data)[:200]}") from exc
