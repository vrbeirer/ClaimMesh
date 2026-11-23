from unittest.mock import Mock

import groq
import httpx
import pytest

from app.llm.router import Router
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
