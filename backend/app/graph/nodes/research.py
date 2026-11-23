import hashlib
import logging

import requests
from pydantic import BaseModel, Field

from app.schemas.agents import Research


class SearchPlan(BaseModel):
    reuse_existing: bool = False
    query: str = Field(min_length=1, max_length=400)


def research(generate, cache, tavily, ddgs_search, claim, retry, feedback, previous=()):
    claim_id = hashlib.sha256(claim.encode()).hexdigest()[:12]
    logger = logging.getLogger(__name__)
    lookup = claim
    cached = None
    if not retry:
        cached = cache.lookup(claim)
    if cached is None or cached[0] not in {"ddgs", "duckduckgo"}:
        plan = generate("research", "Form a neutral search query. Review existing evidence on retry. "
                        "Set reuse_existing if the feedback can be resolved with those sources. "
                        "Otherwise target only the missing evidence.",
                        {"claim": claim, "feedback": feedback, "attempt": retry,
                         "existing": [item.model_dump(mode="json") for item in previous]}, SearchPlan)
        if retry and previous and plan.reuse_existing:
            logger.info("claim_id=%s retry=%d reused_sources=%d", claim_id, retry, len(previous))
            return Research(evidence=[])
        if retry:
            lookup = f"{claim}\n{plan.query}"
            cached = cache.lookup(lookup, exact=True)
    logger.info("claim_id=%s retry=%d cache=%s cached_sources=%d", claim_id, retry,
                "hit" if cached else "miss", len(cached[1].evidence) if cached else 0)
    known = {(item.url, item.snippet) for item in previous}
    if cached and cached[0] in {"ddgs", "duckduckgo"}:
        return Research(evidence=[item for item in cached[1].evidence if (item.url, item.snippet) not in known])

    items = [item for item in ddgs_search(plan.query, claim) if (item.url, item.snippet) not in known]
    if items:
        result = Research(evidence=items)
        cache.save(lookup, result, "ddgs")
        logger.info("research_provider=ddgs new_sources=%d", len(items))
        return result

    if cached and cached[0] == "tavily":
        items = tavily.admit_evidence(
            [item for item in cached[1].evidence if (item.url, item.snippet) not in known], claim, retry, "cache")
    if not items:
        try:
            rows = [item for item in tavily.search(plan.query) if (item.url, item.snippet) not in known]
        except (requests.RequestException, ValueError, KeyError):
            logger.warning("Tavily unavailable")
            rows = []
        items = tavily.admit_evidence(rows, claim, retry, "search") if rows else []
        if items:
            cache.save(lookup, Research(evidence=items), "tavily")
    logger.info("research_provider=tavily new_sources=%d", len(items))
    return Research(evidence=items)
