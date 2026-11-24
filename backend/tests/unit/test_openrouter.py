from unittest.mock import Mock

import groq
import httpx
from google.genai.errors import ServerError

from app.llm.router import OPENROUTER_MODEL, Router
from app.schemas.agents import Extraction


def test_openrouter_uses_free_model_only_after_gemini_failure(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setenv("GEMINI_MODEL", "test")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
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
    assert openrouter.call_count == 1
