"""The AI connection, with Ollama's web requests faked."""

import pytest
import requests

from jobhunt import brain as brain_module
from jobhunt.brain import Brain, estimate_cost
from jobhunt.config import FatalError, Settings


class FakeResponse:
    status_code = 200

    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data

    def raise_for_status(self):
        pass


def test_claude_without_a_key_explains_what_to_do():
    with pytest.raises(FatalError, match="No Claude API key"):
        Brain(Settings(ai_provider="claude", anthropic_api_key="paste-your-claude-key-here"))


def test_ollama_request_asks_for_json(monkeypatch):
    sent = {}

    def fake_post(url, json=None, timeout=None):
        sent["url"], sent["body"] = url, json
        return FakeResponse({"message": {"content": '{"score": 70}'}})

    monkeypatch.setattr(brain_module.requests, "post", fake_post)
    brain = Brain(Settings(ai_provider="ollama"))
    assert brain.ask("hello", want_json=True) == '{"score": 70}'
    assert sent["url"] == "http://localhost:11434/api/chat"
    assert sent["body"]["format"] == "json"
    assert sent["body"]["messages"][1] == {"role": "user", "content": "hello"}


def test_ollama_not_running_is_explained(monkeypatch):
    def refused(*a, **k):
        raise requests.ConnectionError("refused")

    monkeypatch.setattr(brain_module.requests, "post", refused)
    with pytest.raises(FatalError, match="Open the Ollama app"):
        Brain(Settings(ai_provider="ollama")).ask("hello")


def test_cost_estimate():
    # 1 million input + 1 million output tokens on Haiku = $0.10 + $0.50
    assert estimate_cost("claude-haiku-5-5", 1_000_000, 1_000_000) == pytest.approx(0.60)
    assert estimate_cost("some-unknown-model", 10, 10) is None
