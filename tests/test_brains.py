"""Brains: the API adapters, and the one that always works."""
import pytest

from carecompanion.brains import AnthropicBrain, OfflineBrain, OpenAICompatBrain, make_brain
from carecompanion.brains.base import BrainError, Message
from carecompanion.config import Settings


def test_factory_picks_the_right_brain():
    s = Settings()
    s.brain.provider = "offline"
    assert isinstance(make_brain(s), OfflineBrain)
    s.brain.provider = "anthropic"
    assert isinstance(make_brain(s), AnthropicBrain)
    s.brain.provider = "local"
    assert isinstance(make_brain(s), OpenAICompatBrain)
    s.brain.provider = "openai"
    assert isinstance(make_brain(s), OpenAICompatBrain)


def test_offline_brain_answers_orientation_and_distress():
    b = OfflineBrain("Mary", "Sarah", "home")
    assert b.healthy()
    assert "home" in b.reply("", [Message("user", "where am I?")])
    assert "safe" in b.reply("", [Message("user", "I am scared")]).lower()


def test_offline_brain_points_unknowns_at_the_carer():
    b = OfflineBrain("Mary", "Sarah", "home")
    out = b.reply("", [Message("user", "what is the capital of Peru?")])
    assert "Sarah" in out


def test_unreachable_local_server_raises_brain_error_not_a_crash():
    s = Settings()
    s.brain.provider = "local"
    s.brain.base_url = "http://127.0.0.1:9/v1"     # nothing listens on port 9
    brain = make_brain(s)
    assert brain.healthy() is False
    with pytest.raises(BrainError):
        brain.reply("system", [Message("user", "hello")])


def test_anthropic_without_a_key_is_unhealthy_and_refuses_clearly():
    s = Settings()
    s.brain.provider = "anthropic"
    s.brain.api_key = ""
    brain = make_brain(s)
    assert brain.healthy() is False
    with pytest.raises(BrainError, match="ANTHROPIC_API_KEY"):
        brain.reply("system", [Message("user", "hello")])


def test_openai_compat_builds_the_expected_payload(monkeypatch):
    s = Settings()
    s.brain.provider = "local"
    brain = make_brain(s)
    captured = {}

    def fake_post(path, payload, timeout=None):
        captured["path"] = path
        captured["payload"] = payload
        return {"choices": [{"message": {"content": "  Hello Mary.  "}}]}

    monkeypatch.setattr(brain, "_post", fake_post)
    out = brain.reply("be kind", [Message("user", "hi")])
    assert out == "Hello Mary."
    assert captured["path"] == "/chat/completions"
    assert captured["payload"]["messages"][0] == {"role": "system", "content": "be kind"}
    assert captured["payload"]["max_tokens"] == s.brain.max_tokens


def test_openai_compat_rejects_a_strange_reply(monkeypatch):
    s = Settings()
    brain = make_brain(s)
    monkeypatch.setattr(brain, "_post", lambda *a, **k: {"unexpected": True})
    with pytest.raises(BrainError):
        brain.reply("x", [Message("user", "hi")])


def test_anthropic_payload_shape(monkeypatch):
    import carecompanion.brains.anthropic_api as mod

    s = Settings()
    s.brain.provider = "anthropic"
    s.brain.api_key = "test-key"
    brain = make_brain(s)
    seen = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            import json
            return json.dumps({"content": [{"text": "Hello."}]}).encode()

    def fake_urlopen(req, timeout=None):
        import json
        seen["headers"] = dict(req.headers)
        seen["body"] = json.loads(req.data.decode())
        return FakeResponse()

    monkeypatch.setattr(mod.urllib.request, "urlopen", fake_urlopen)
    out = brain.reply("be kind", [Message("user", "hi")])
    assert out == "Hello."
    assert seen["body"]["system"] == "be kind"          # system sent separately
    assert seen["body"]["messages"] == [{"role": "user", "content": "hi"}]
    assert seen["headers"]["X-api-key"] == "test-key"


def test_every_comfort_line_says_safe_and_not_alone():
    """A frightened person needs both facts, every time - never one or other."""
    from carecompanion.brains.offline import COMFORT
    for line in COMFORT:
        low = line.lower()
        assert "safe" in low, line
        assert "i am here" in low or "i'm here" in low or "right here" in low, line


def test_where_am_i_gets_comfort_and_the_answer():
    b = OfflineBrain("Mary", "Sarah", "home")
    for _ in range(12):        # the wording varies; the content must not
        out = b.reply("", [Message("user", "where am I? I'm frightened")])
        assert "safe" in out.lower() and "home" in out
