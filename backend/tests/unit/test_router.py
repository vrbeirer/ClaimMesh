from unittest.mock import Mock

import groq
import httpx
import pytest

from app.llm.router import GEMINI_MODEL, Router
from app.llm.primary import GROQ_MODEL, GroqCoolingDown, Primary
from app.schemas.agents import Extraction


@pytest.mark.parametrize("status", [429, 500])
def test_provider_failure_uses_configured_backup(monkeypatch, status):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setenv("GEMINI_MODEL", "default")
    monkeypatch.setenv("GEMINI_MODEL_EXTRACTOR", "agent-specific")
    router = Router()
    response = httpx.Response(status, request=httpx.Request("POST", "https://example.org"))
    router.primary = Mock()
    router.primary.generate.side_effect = groq.APIStatusError("failure", response=response, body=None)
    router.backup = Mock()
    expected = Extraction(claims=[])
    router.backup.chat.completions.create.return_value = expected
    assert router.generate("extractor", "Extract", {"text": "opinion"}, Extraction) == expected
    assert router.backup.chat.completions.create.call_args.kwargs["model"] == "agent-specific"


def test_primary_success_skips_backup(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    router = Router()
    router.primary = Mock()
    router.primary.generate.return_value = Extraction(claims=[])
    assert router.generate("extractor", "Extract", {}, Extraction).claims == []
    assert router.backup is None


def test_provider_keys_are_enough_to_use_default_models(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    for name in ("GROQ_MODEL", "GROQ_MODEL_EXTRACTOR", "GEMINI_MODEL", "GEMINI_MODEL_EXTRACTOR"):
        monkeypatch.delenv(name, raising=False)
    router = Router()
    router.primary.client = Mock()
    router.backup = Mock()
    expected = Extraction(claims=[])
    complete = router.primary.client.chat.completions.create
    complete.side_effect = groq.APIConnectionError(request=httpx.Request("POST", "https://example.org"))
    backup_complete = router.backup.chat.completions.create
    backup_complete.return_value = expected

    assert router.generate("extractor", "Extract", {}, Extraction) == expected
    assert complete.call_args.kwargs["model"] == GROQ_MODEL
    assert backup_complete.call_args.kwargs["model"] == GEMINI_MODEL


@pytest.mark.parametrize("body", [{"code": "tool_use_failed"}, {"error": {"code": "tool_use_failed"}}])
def test_primary_retries_groq_tool_rejection(monkeypatch, body):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GROQ_MODEL", "test")
    primary = Primary()
    primary.client = Mock()
    response = httpx.Response(400, request=httpx.Request("POST", "https://example.org"))
    rejection = groq.BadRequestError("Tool call validation failed", response=response, body=body)
    complete = primary.client.chat.completions.create
    complete.side_effect = [rejection, Extraction(claims=[])]

    assert primary.generate("extractor", "Extract", {}, Extraction).claims == []
    assert complete.call_count == 2


def test_groq_rate_limit_uses_cooldown_without_retrying(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GROQ_MODEL", "test")
    primary = Primary()
    primary.client = Mock()
    response = httpx.Response(429, headers={"Retry-After": "20"},
                              request=httpx.Request("POST", "https://example.org"))
    complete = primary.client.chat.completions.create
    complete.side_effect = groq.RateLimitError("Rate limit", response=response, body=None)

    with pytest.raises(groq.RateLimitError):
        primary.generate("extractor", "Extract", {}, Extraction)
    with pytest.raises(GroqCoolingDown):
        primary.generate("verifier", "Verify", {}, Extraction)
    assert complete.call_count == 1
