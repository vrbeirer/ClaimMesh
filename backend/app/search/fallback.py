import logging
from ddgs import DDGS
from ddgs.exceptions import DDGSException
from pydantic import ValidationError

from app.schemas.agents import Evidence


def search(query, alternate_query=None):
    attempts = [query]
    if alternate_query and alternate_query.casefold().strip(" .?!") != query.casefold().strip(" .?!"):
        attempts.append(alternate_query)
    client = DDGS(timeout=4)
    logger = logging.getLogger(__name__)
    for attempt, terms in enumerate(attempts, start=1):
        try:
            results = client.text(terms, backend="auto", max_results=4)
        except (DDGSException, OSError) as exc:
            logger.info("DDGS attempt=%d error=%s", attempt, type(exc).__name__)
            results = []
        evidence = []
        for row in results:
            try:
                evidence.append(Evidence(title=row.get("title"), url=row.get("href"), snippet=row.get("body")))
            except ValidationError:
                continue
        if evidence:
            logger.info("DDGS evidence=%d", len(evidence))
            return evidence
    logger.info("DDGS returned no usable evidence after %d attempts", len(attempts))
    return []
