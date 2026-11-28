from typing import TypedDict

from app.schemas.agents import Critique, Research, Verdict


class GraphState(TypedDict, total=False):
    raw_text: str
    account: str
    claims: list[str]
    current_claim: str
    research_results: Research
    verdict: Verdict
    critique: Critique
    retry_count: int
    feedback: str
    final_output: list[dict]
