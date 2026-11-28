from unittest.mock import Mock

import pytest
import requests

from app.graph.nodes.research import SearchPlan, research
from app.schemas.agents import Evidence, Research
from app.search.tavily_client import Tavily


ITEM = Evidence(title="Reference", url="https://example.org/reference", snippet="A short excerpt.")
SCOPE = "account:test"


@pytest.mark.parametrize("hit", [False, True])
def test_tavily_secondary_checks_cache_before_search(hit):
    cache, tavily, fallback = Mock(), Mock(), Mock(return_value=[])
    cache.lookup.return_value = ("tavily", Research(evidence=[ITEM])) if hit else None
    tavily.search.return_value = [ITEM]
    tavily.admit_evidence.return_value = [ITEM]
    result = research(Mock(return_value=SearchPlan(query="question")), cache, tavily, fallback,
                      "question", 0, "", [], SCOPE, "question")
    assert result.evidence == [ITEM]
    cache.lookup.assert_called_once_with(SCOPE, "question")
    assert tavily.search.call_count == int(not hit)
    tavily.admit_evidence.assert_called_once_with([ITEM], "question", 0, "cache" if hit else "search")
    fallback.assert_called_once_with("question", "question")


def test_warm_cache_precedes_query_generation():
    cache, tavily, generate = Mock(), Mock(), Mock()
    cache.lookup.return_value = ("duckduckgo", Research(evidence=[ITEM]))
    assert research(generate, cache, tavily, Mock(), "claim", 0, "", [], SCOPE, "claim").evidence == [ITEM]
    generate.assert_not_called()
    tavily.search.assert_not_called()


def test_feedback_can_reuse_existing_sources():
    cache, tavily, fallback = Mock(), Mock(), Mock()
    plan = SearchPlan(query="claim", reuse_existing=True)
    assert not research(Mock(return_value=plan), cache, tavily, fallback, "claim", 1,
                        "Reconsider the cited source", [ITEM], SCOPE, "claim").evidence
    tavily.search.assert_not_called()
    fallback.assert_not_called()


def test_trims_old_cached_result_before_spending(tmp_path, monkeypatch):
    # A byte-based test encoder keeps this regression independent of tokenizer downloads.
    encoder = Mock()
    encoder.encode_ordinary.side_effect = str.encode
    monkeypatch.setattr("app.search.tavily_client.tiktoken.get_encoding", lambda _: encoder)
    client = Tavily(tmp_path / "budget", "unused", lifetime_tokens=140)
    text = "Unrelated material. " * 30 + "Tokyo hosted the games in Japan."
    row = ITEM.model_copy(update={"snippet": text})
    selected = client.admit_evidence([row], "Japan hosted the games")
    assert [s.snippet for s in selected] == ["Tokyo hosted the games in Japan."]
    assert not client.admit_evidence([row], "Japan hosted the games")


def test_ddgs_success_skips_tavily_even_with_legacy_cache():
    cache, tavily = Mock(), Mock()
    cache.lookup.return_value = ("tavily", Research(evidence=[ITEM]))
    result = research(Mock(return_value=SearchPlan(query="query")), cache, tavily,
                      Mock(return_value=[ITEM]), "claim", 0, "", [], SCOPE, "claim query")
    assert result.evidence == [ITEM]
    tavily.search.assert_not_called()
    tavily.admit_evidence.assert_not_called()
    cache.save.assert_called_once_with(SCOPE, "claim", result, "ddgs")


def test_no_evidence_when_secondary_times_out():
    cache, tavily = Mock(), Mock()
    cache.lookup.return_value = None
    tavily.search.side_effect = requests.Timeout()
    result = research(Mock(return_value=SearchPlan(query="query")), cache, tavily,
                      Mock(return_value=[]), "claim", 1, "find more evidence", [], SCOPE, "claim query")
    assert result.evidence == []
    cache.save.assert_not_called()


def test_first_search_uses_original_words_even_when_planner_adds_search_terms():
    cache, tavily, fallback = Mock(), Mock(), Mock(return_value=[ITEM])
    cache.lookup.return_value = None
    result = research(Mock(return_value=SearchPlan(query="NASA venus second planet solar system")),
                      cache, tavily, fallback, "Venus is the second planet from the Sun.", 0, "", [],
                      SCOPE, "Venus is the second planet from the Sun.")
    assert result.evidence == [ITEM]
    fallback.assert_called_once_with("Venus second planet", "Venus is the second planet from the Sun")
    tavily.search.assert_not_called()


def test_instructor_response_metadata_does_not_discard_valid_search_plan():
    cache, tavily, fallback = Mock(), Mock(), Mock(return_value=[ITEM])
    cache.lookup.return_value = None
    plan = SearchPlan(query="Venus second planet")
    object.__setattr__(plan, "_raw_response", object())
    result = research(Mock(return_value=plan), cache, tavily, fallback, "Venus is the second planet.",
                      0, "", [], SCOPE, "Venus is the second planet.")
    assert result.evidence == [ITEM]
    fallback.assert_called_once_with("Venus second planet", "Venus is the second planet")


def test_caps_survive_reopening(tmp_path):
    path = tmp_path / "usage.sqlite3"
    first = Tavily(path, "test", lifetime_tokens=9000)
    assert first.spend("2026-11", 1, 1)
    assert first.spend("tokens", 9000, 9000)
    second = Tavily(path, "test", lifetime_tokens=9000)
    assert not second.spend("2026-11", 1, 1)
    assert not second.spend("tokens", 1, 9000)
    assert second.search("no request should be sent") == []
