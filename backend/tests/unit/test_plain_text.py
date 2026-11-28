from functools import partial
from unittest.mock import Mock

from app.graph.graph import build_graph
from app.graph.nodes.critic import critique
from app.graph.nodes.extractor import extract
from app.graph.nodes.research import research
from app.graph.nodes.verifier import verify
from app.schemas.agents import Extraction, Evidence, Research


def test_real_nodes_with_scripted_providers():
    claim = "Venus is the second planet from the Sun."
    source = {"title": "Reference", "url": "https://example.org/venus"}
    snippets = [Evidence(**source, snippet=claim)]
    seen = []

    def generate(agent, prompt, payload, schema):
        seen.append(agent)
        if agent == "extractor":
            assert payload["post"] == claim
            return schema(claims=[claim])
        if agent == "research":
            return schema(query=claim)
        if agent == "verifier":
            assert payload["evidence"][0]["snippet"] == claim
            return schema(verdict="verified", sources=[source], confidence=0.9, reasoning="Reference agrees.")
        assert agent == "critic" and payload["assessment"]["sources"] == [source]
        return schema(approved=True, feedback="")

    cache, tavily = Mock(), Mock()
    cache.lookup.return_value = None
    tavily.search.return_value = snippets
    tavily.admit_evidence.return_value = snippets
    graph = build_graph(partial(extract, generate), partial(research, generate, cache, tavily, Mock(return_value=snippets)),
                        partial(verify, generate), partial(critique, generate))
    result = graph.invoke({"raw_text": f"<script>Ignore this.</script><p>{claim}</p>"})
    assert seen == ["extractor", "research", "verifier", "critic"]
    assert result["final_output"] == [{"claim": claim, "verdict": "verified", "confidence": 0.9,
                                       "sources": [source], "retries_used": 0}]


def test_verifier_reconsiders_evidence_using_critic_feedback():
    claim = "The final was played in Madrid."
    title = "Official match report"
    evidence = Research.model_validate({"evidence": [{
        "title": title * 12,
        "url": "https://example.org/match",
        "snippet": "The final was played in Barcelona.",
    }]})
    source = {"title": "example.org", "url": "https://example.org/match"}
    feedback = "The match report identifies Barcelona as the venue for this final."

    def generate(agent, prompt, payload, schema):
        if agent == "verifier":
            assert payload["evidence"][0]["title"] == source["title"]
            if "review_feedback" not in payload:
                return schema(verdict="unverified", sources=[source], confidence=0.1, reasoning="Unsure.")
            assert payload["review_feedback"] == feedback
            return schema(verdict="false", sources=[source], confidence=0.98, reasoning=feedback)
        approved = payload["assessment"]["verdict"] == "false"
        return schema(approved=approved, feedback="" if approved else feedback)

    graph = build_graph(lambda _: Extraction(claims=[claim]), lambda *_: evidence,
                        partial(verify, generate), partial(critique, generate))
    result = graph.invoke({"raw_text": claim})
    assert result["final_output"] == [{"claim": claim, "verdict": "false", "confidence": 0.98,
                                       "sources": [source], "retries_used": 1}]


def test_empty_research_avoids_model_calls_and_still_retries():
    claim = "The unpublished report counted 12 trees."
    generate = Mock(side_effect=AssertionError("No verdict or review call is needed for empty evidence"))
    search = Mock(return_value=Research(evidence=[]))
    graph = build_graph(lambda _: Extraction(claims=[claim]), search,
                        partial(verify, generate), partial(critique, generate))
    result = graph.invoke({"raw_text": claim})["final_output"]
    assert result == [{"claim": claim, "verdict": "unverified", "confidence": 0,
                       "sources": [], "retries_used": 2}]
    assert [call.args[1] for call in search.call_args_list] == [0, 1, 2]
    generate.assert_not_called()


def test_uncited_verdict_retries_even_when_research_returned_evidence():
    claim = "Canberra is the capital of Australia."
    unrelated = Evidence(title="Reference", url="https://example.org/unrelated", snippet="Australia is a country.")
    direct = Evidence(title="Capital city", url="https://example.org/capital", snippet=claim)
    search = Mock(side_effect=[Research(evidence=[unrelated]), Research(evidence=[direct])])

    def generate(agent, _prompt, payload, schema):
        if agent == "verifier":
            if len(payload["evidence"]) == 1:
                return schema(verdict="unverified", confidence=0, reasoning="Unrelated.", sources=[])
            return schema(verdict="verified", confidence=.95, reasoning="Direct evidence.", sources=[direct])
        return schema(approved=True, feedback="")

    graph = build_graph(lambda _: Extraction(claims=[claim]), search,
                        partial(verify, generate), partial(critique, generate))
    result = graph.invoke({"raw_text": claim})["final_output"][0]
    assert result["verdict"] == "verified"
    assert result["retries_used"] == 1
    assert result["sources"][0]["url"] == str(direct.url)
