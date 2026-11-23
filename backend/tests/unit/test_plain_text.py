from functools import partial
from unittest.mock import Mock

from app.graph.graph import build_graph
from app.graph.nodes.critic import critique
from app.graph.nodes.extractor import extract
from app.graph.nodes.research import research
from app.graph.nodes.verifier import verify
from app.schemas.agents import Evidence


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
