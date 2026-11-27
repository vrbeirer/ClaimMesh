from unittest.mock import Mock

import groq
import httpx
from google.genai.errors import ServerError
from openai import APIConnectionError as OpenAIConnectionError

from app.llm.router import OPENROUTER_MODEL, Router
from app.schemas.agents import Extraction


def test_openrouter_uses_free_model_only_after_gemini_failure(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setenv("GEMINI_MODEL", "test")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setenv("OPENROUTER_MODEL", OPENROUTER_MODEL)
    router = Router()
    router.primary = Mock()
    router.primary.generate.side_effect = groq.APIConnectionError(
        request=httpx.Request("POST", "https://example.org")
    )
    router.backup = Mock()
    gemini = router.backup.chat.completions.create
    gemini.side_effect = ServerError(503, {"error": {"message": "Unavailable"}})
    router.last_resort = Mock()
    openrouter = router.last_resort.chat.completions.create
    openrouter.return_value = Extraction(claims=[])

    assert router.generate("extractor", "Extract", {}, Extraction).claims == []
    assert gemini.call_count == 1
    assert openrouter.call_count == 1
    assert openrouter.call_args.kwargs["model"] == OPENROUTER_MODEL
    assert OPENROUTER_MODEL.endswith(":free")
    assert openrouter.call_args.kwargs["response_model"] is Extraction

    gemini.side_effect = None
    gemini.return_value = Extraction(claims=[])
    router.generate("extractor", "Extract", {}, Extraction)
    assert gemini.call_count == 1
    assert openrouter.call_count == 2

    monkeypatch.setattr("app.llm.router.monotonic", lambda: router.gemini_cooldowns["test"] + 1)
    router.generate("extractor", "Extract", {}, Extraction)
    assert gemini.call_count == 2
    assert openrouter.call_count == 2


def test_nvidia_runs_after_openrouter_failure(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setenv("GEMINI_MODEL", "test")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setenv("OPENROUTER_MODEL", "test/model:free")
    monkeypatch.setenv("NVIDIA_API_KEY", "test")
    monkeypatch.setenv("NVIDIA_MODEL", "nvidia/test-model")
    router = Router()
    request = httpx.Request("POST", "https://example.org")
    router.primary.generate = Mock(side_effect=groq.APIConnectionError(request=request))
    router.generate_with_gemini = Mock(side_effect=ServerError(503, {"error": {"message": "Unavailable"}}))
    router.generate_with_openrouter = Mock(side_effect=OpenAIConnectionError(request=request))
    router.generate_with_nvidia = Mock(return_value=Extraction(claims=[]))

    assert router.generate("extractor", "Extract", {}, Extraction).claims == []
    assert router.generate_with_openrouter.call_args.args[-1] == "test/model:free"
    assert router.generate_with_nvidia.call_args.args[-1] == "nvidia/test-model"

    assert router.generate("extractor", "Extract", {}, Extraction).claims == []
    assert router.generate_with_gemini.call_count == 1
    assert router.generate_with_openrouter.call_count == 1
    assert router.generate_with_nvidia.call_count == 2
