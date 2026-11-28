import logging
import re

import requests
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.schemas.agents import Research


class SearchPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, revalidate_instances="always")

    reuse_existing: bool = False
    query: str = Field(min_length=1, max_length=400)


def submitted_query(text, submitted_words):
    # Use the submission's spelling and casing. Search operators and arbitrary URLs
    # cannot be assembled by passing model-controlled punctuation through to search.
    words = []
    size = 0
    for term in re.findall(r"[^\W_]+", text):
        word = submitted_words.get(term.casefold())
        if word is None:
            continue
        if size + len(word) > 400:
            break
        words.append(word)
        size += len(word) + 1
    return " ".join(words)


def research(generate, cache, tavily, ddgs_search, claim, retry, feedback, previous, scope, post):
    logger = logging.getLogger(__name__)
    submitted_words = {word.casefold(): word for word in re.findall(r"[^\W_]+", post)}
    alternate = submitted_query(claim, submitted_words) if not retry else ""
    lookup = claim
    cached = None
    if not retry:
        cached = cache.lookup(scope, claim)
    if cached is None or cached[0] not in {"ddgs", "duckduckgo"}:
        plan = generate("research", "Form a neutral search query for authoritative records about the "
                        "named subject and the specific fact in dispute. Seek records that can either "
                        "confirm the claim or establish the actual value if it is wrong. For a disputed "
                        "team role, prefer an official career history for the named person on the "
                        "first search. Include their full name when it is unambiguous. Leave out a "
                        "possibly mistaken sport or team when it would hide records of their career. "
                        "For a specific job opening, use the employer, exact job title or requisition ID, "
                        "and location to find its official careers listing. "
                        "On retry, set reuse_existing only if the existing sources resolve the feedback. "
                        "Otherwise seek the missing evidence, using a different angle. Use only words "
                        "and numbers from the submitted text. Omit URLs and search operators.",
                        {"claim": claim, "feedback": feedback, "attempt": retry,
                         "existing": [item.model_dump(mode="json") for item in previous]}, SearchPlan)
        try:
            # Instructor attaches the provider envelope to its validated model.
            # Revalidate only its declared fields, and still reject extras on raw input.
            fields = plan.model_dump() if isinstance(plan, SearchPlan) else plan
            plan = SearchPlan.model_validate(fields)
        except ValidationError:
            logger.info("tool=public_search authorization=denied approval=not_applicable outcome=invalid_arguments")
            return Research(evidence=[])
        if retry and previous and plan.reuse_existing:
            logger.info("retry=%d reused_sources=%d", retry, len(previous))
            return Research(evidence=[])
        if not re.fullmatch(r"[\w '’\".,?!()\-–]+", plan.query):
            logger.info("tool=public_search authorization=denied approval=not_applicable outcome=query_outside_submission")
            return Research(evidence=[])
        query = submitted_query(plan.query, submitted_words) or alternate
        if not query:
            logger.info("tool=public_search authorization=denied approval=not_applicable outcome=query_outside_submission")
            return Research(evidence=[])
        if retry:
            lookup = f"{claim}\n{query}"
            cached = cache.lookup(scope, lookup, exact=True)
    logger.info("retry=%d cache=%s cached_sources=%d", retry,
                "hit" if cached else "miss", len(cached[1].evidence) if cached else 0)
    known = {(item.url, item.snippet) for item in previous}
    if cached and cached[0] in {"ddgs", "duckduckgo"}:
        return Research(evidence=[item for item in cached[1].evidence if (item.url, item.snippet) not in known])

    logger.info("tool=ddgs authorization=allowed approval=not_applicable outcome=started")
    items = [item for item in ddgs_search(query, alternate or None) if (item.url, item.snippet) not in known]
    logger.info("tool=ddgs outcome=%s", "evidence" if items else "no_evidence")
    if items:
        result = Research(evidence=items)
        cache.save(scope, lookup, result, "ddgs")
        logger.info("research_provider=ddgs new_sources=%d", len(items))
        return result

    if cached and cached[0] == "tavily":
        items = tavily.admit_evidence(
            [item for item in cached[1].evidence if (item.url, item.snippet) not in known], claim, retry, "cache")
    if not items:
        try:
            logger.info("tool=tavily authorization=allowed approval=not_applicable outcome=started")
            rows = [item for item in tavily.search(query) if (item.url, item.snippet) not in known]
        except (requests.RequestException, ValueError, KeyError):
            logger.warning("tool=tavily outcome=unavailable")
            rows = []
        items = tavily.admit_evidence(rows, claim, retry, "search") if rows else []
        if items:
            cache.save(scope, lookup, Research(evidence=items), "tavily")
    logger.info("research_provider=tavily new_sources=%d", len(items))
    return Research(evidence=items)
