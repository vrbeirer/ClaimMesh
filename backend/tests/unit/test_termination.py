from collections import Counter

import pytest

from app.graph.graph import build_graph
from app.schemas.agents import Critique, Evidence, Extraction, Research, Verdict


@pytest.mark.parametrize("approve_at_cap", [False, True])
def test_graph_forces_unverified_after_exactly_two_retries(approve_at_cap):
    visits = Counter()
    attempts = []
    claims = [
        "A hidden moon is made of glass.", "An invisible ocean orbits Mars.",
        "My sealed box holds seven keys.", "An unseen comet crossed my window.",
        "An unpublished census counted six dragons.", "My missing log recorded ten bells.",
        "The secret map contains nine islands.", "An erased ledger lists 19 ships.",
        "An unobserved coin landed on its edge.", "A private notebook contains four stars.",
        "The locked jar contains eighty grains.", "The invisible bridge is exactly ten metres long.",
    ]

    def extract(text):
        assert text == " ".join(claims)
        return Extraction(claims=claims)

    def research(claim, retry, feedback, previous, scope, post):
        attempts.append((claim, retry, feedback))
        visits[claim] += 1
        assert visits[claim] <= 3
        return Research(evidence=[])

    def verify(claim, research, feedback):
        return Verdict(verdict="verified", confidence=0.99, reasoning="Unsupported.", sources=[])

    def critique(claim, evidence, verdict):
        return Critique(approved=approve_at_cap and visits[claim] == 3, feedback="Missing evidence")

    state = build_graph(extract, research, verify, critique).invoke({"raw_text": " ".join(claims)})
    assert attempts == [(claim, retry, "" if retry == 0 else "Missing evidence")
                        for claim in claims for retry in range(3)]
    assert [(entry["claim"], entry["verdict"], entry["retries_used"])
            for entry in state["final_output"]] == [(claim, "unverified", 2) for claim in claims]


def test_no_claims_skips_downstream_nodes():
    def unexpected(*args):
        pytest.fail("Opinion-only post reached a downstream node")
    graph = build_graph(lambda text: Extraction(claims=[]), unexpected, unexpected, unexpected)
    assert graph.invoke({"raw_text": "I like Tuesdays."})["final_output"] == []


def test_approved_verdict_with_evidence_on_last_attempt_is_retained():
    claim = "Venus orbits the Sun."
    evidence = Evidence(title="Reference", url="https://example.org/venus", snippet=claim)
    attempts = []

    def search(_claim, retry, _feedback, _previous, _scope, _post):
        attempts.append(retry)
        return Research(evidence=[evidence] if retry == 2 else [])

    def verify(_claim, found, _feedback):
        return Verdict(verdict="verified" if found.evidence else "unverified", confidence=.9,
                       reasoning="Evidence resolves the claim.", sources=found.evidence)

    graph = build_graph(lambda _: Extraction(claims=[claim]), search, verify,
                        lambda _claim, found, _verdict: Critique(approved=bool(found.evidence), feedback=""))
    result = graph.invoke({"raw_text": claim})["final_output"]
    assert attempts == [0, 1, 2]
    assert result[0]["verdict"] == "verified"
    assert result[0]["retries_used"] == 2


def test_retry_keeps_prior_evidence_only_for_current_claim():
    evidence = Evidence(title="Reference", url="https://example.org", snippet="An observation")
    seen = []

    def research(claim, retry, feedback, previous, scope, post):
        return Research(evidence=[evidence] if claim == "First" and retry == 0 else [])

    def verify(claim, result, feedback):
        seen.append((claim, result.evidence))
        return Verdict(verdict="unverified", confidence=0, reasoning="Insufficient evidence", sources=[])

    graph = build_graph(lambda text: Extraction(claims=["First", "Second"]), research, verify,
                        lambda *args: Critique(approved=False, feedback="Find corroboration"))
    graph.invoke({"raw_text": "Two claims"})
    assert seen == [("First", [evidence])] * 3 + [("Second", [])] * 3
