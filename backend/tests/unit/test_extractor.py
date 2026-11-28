from unittest.mock import Mock

from app.graph.nodes.extractor import extract
from app.schemas.agents import MAX_CLAIMS, Extraction


def test_short_commentary_cannot_schedule_ten_checks():
    post = ("A founder questioned how people judge long hours. She said pressure at established firms can "
            "build a career, while people call the same expectations at startups toxic. She argued that "
            "startups also offer ownership, career growth, access to decisions, and possible equity gains.")
    candidates = [f"Candidate claim {index}." for index in range(10)]
    generate = Mock(return_value=Extraction(claims=candidates))

    assert extract(generate, post).claims == candidates[:3]
    assert "at most 3" in generate.call_args.args[1]


def test_short_post_retains_three_independent_facts_and_drops_duplicates():
    facts = ["Earth has one moon.", "Mars has two moons.", "Venus has no moons."]
    generate = Mock(return_value=Extraction(claims=[facts[0], "  EARTH has one moon! ", " ", *facts[1:]]))

    assert extract(generate, " ".join(facts)).claims == facts


def test_long_post_can_use_the_existing_full_claim_limit():
    claims = [f"Distinct fact {index}." for index in range(MAX_CLAIMS)]
    generate = Mock(return_value=Extraction(claims=claims))

    assert extract(generate, "word " * (50 * MAX_CLAIMS)).claims == claims
