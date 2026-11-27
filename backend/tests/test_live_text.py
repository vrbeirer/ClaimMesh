"""Run from backend with python -m pytest tests/test_live_text.py --live."""

import json

import pytest
from deepeval import assert_test
from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase


class VerdictAccuracy(BaseMetric):
    threshold = 1.0
    async_mode = False

    @property
    def __name__(self):
        return "Verdict accuracy"

    def measure(self, test_case, *args, **kwargs):
        expected = json.loads(test_case.expected_output)
        actual = json.loads(test_case.actual_output)
        verdicts = [claim["verdict"] for claim in actual]
        correct = not actual if expected is None else bool(actual) and all(
            verdict == expected for verdict in verdicts
        )
        self.reason = f"Expected {expected or 'no claims'}; received {verdicts}."
        self.score = float(correct)
        self.success = self.is_successful()
        return self.score

    async def a_measure(self, test_case, *args, **kwargs):
        return self.measure(test_case, *args, **kwargs)


def score_verdict(post, expected, claims):
    case = LLMTestCase(input=post, expected_output=json.dumps(expected),
                       actual_output=json.dumps(claims))
    assert_test(case, [VerdictAccuracy()], run_async=False)


@pytest.mark.parametrize(("expected", "actual", "passes"), [
    ("verified", ["verified"], True),
    ("verified", ["verified", "unverified"], False),
    ("false", [], False),
    (None, [], True),
    (None, ["unverified"], False),
])
def test_deepeval_scoring(expected, actual, passes):
    claims = [{"verdict": verdict} for verdict in actual]
    if passes:
        score_verdict("Synthetic test input", expected, claims)
    else:
        with pytest.raises(AssertionError, match="Verdict accuracy"):
            score_verdict("Synthetic test input", expected, claims)


@pytest.fixture(scope="module")
def pipeline(request):
    if not request.config.getoption("--live"):
        pytest.skip("Live provider calls require --live")
    from app.pipeline import create_pipeline
    return create_pipeline()


@pytest.mark.parametrize(("post", "expected"), [
    ("Venus is the second planet from the Sun.", "verified"),
    ("The Moon is larger than Earth.", "false"),
    ("dhoni was indian basketball captain", "false"),
    ("Japan hosted the 1964 Summer Olympics.", "verified"),
    ("The Pacific Ocean is smaller than the Mediterranean Sea.", "false"),
    ("The first crewed Moon landing occurred in 1969.", "verified"),
    ("Canberra is the capital of Australia.", "verified"),
    ("Carbon dioxide contains three carbon atoms per molecule.", "false"),
    ("An unpublished survey in my apartment yesterday found exactly 37 teaspoons.", "unverified"),
    ("My sealed envelope currently contains exactly 17 green dots.", "unverified"),
    ("I like quiet mornings more than busy evenings.", None),
])
def test_live_plain_text(pipeline, post, expected):
    claims = pipeline.invoke({"raw_text": post})["final_output"]
    score_verdict(post, expected, claims)
    assert all(0 <= claim["retries_used"] <= 2 for claim in claims)
    if expected != "unverified":
        assert all(claim["sources"] for claim in claims)
