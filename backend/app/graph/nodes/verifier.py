import logging

from app.schemas.agents import Verdict


def verify(generate, claim, research):
    verdict = generate("verifier", "Assess only the supplied evidence. Cite only supplied sources. "
                       "Return unverified for missing, ambiguous or inconclusive evidence.",
                       {"claim": claim, **research.model_dump(mode="json")}, Verdict)
    sources = {item.url: item for item in research.evidence}
    grounded = [sources[s.url].model_dump(include={"title", "url"}) for s in verdict.sources if s.url in sources]
    data = verdict.model_dump()
    data["sources"] = grounded
    logging.getLogger(__name__).info("verifier_input=%d cited=%d grounded=%d", len(research.evidence),
                                     len(verdict.sources), len(grounded))
    if len(grounded) != len(verdict.sources) or not grounded:
        data.update(verdict="unverified", confidence=0.0, reasoning="Insufficient cited evidence.")
    return Verdict.model_validate(data)
