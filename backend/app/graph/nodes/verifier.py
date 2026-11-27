import logging

from app.schemas.agents import Verdict


def verify(generate, claim, research, feedback=""):
    if not research.evidence:
        return Verdict(verdict="unverified", confidence=0, reasoning="No evidence found.", sources=[])
    payload = {"claim": claim, **research.model_dump(mode="json")}
    if feedback:
        payload["review_feedback"] = feedback
    verdict = generate("verifier", "Assess the exact claim using only the supplied evidence. "
                       "Use verified when the evidence supports it and false when reliable evidence "
                       "establishes an incompatible fact about the same subject and context. "
                       "Sources can establish the correct sport, role, date or place without quoting "
                       "the mistaken version. For example, a reliable record of where an event took "
                       "place can refute a claim that it took place elsewhere. When a claim misidentifies "
                       "a well-documented public role, use the subject's career record and, when "
                       "available, the record for the claimed role together. If they identify the "
                       "subject's actual role and a different holder for the claimed role in the same "
                       "context, use false. A missing mention or an unrelated fact is insufficient. "
                       "For a specific job opening, check the employer, title, location and requisition ID "
                       "when present. A repost or an old listing does not establish that a current opening "
                       "exists. Use unverified if an official listing or other independent evidence of the "
                       "specific opening is missing. "
                       "Use unverified for genuinely inconclusive evidence. Cite the supplied URLs "
                       "whose excerpts establish your conclusion.",
                       payload, Verdict)
    sources = {item.url: item for item in research.evidence}
    grounded = [sources[s.url].model_dump(include={"title", "url"}) for s in verdict.sources if s.url in sources]
    data = verdict.model_dump()
    data["sources"] = grounded
    logging.getLogger(__name__).info("verifier_input=%d cited=%d grounded=%d", len(research.evidence),
                                     len(verdict.sources), len(grounded))
    if len(grounded) != len(verdict.sources) or not grounded:
        data.update(verdict="unverified", confidence=0.0, reasoning="Insufficient cited evidence.")
    return Verdict.model_validate(data)
