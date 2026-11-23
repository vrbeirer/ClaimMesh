import logging
from time import sleep

from ddgs import DDGS
from ddgs.exceptions import DDGSException
from pydantic import ValidationError

from app.schemas.agents import Evidence


def search(query, alternate_query=None):
    attempts = (("auto", query), ("auto", alternate_query or query), ("duckduckgo", query))
    logger = logging.getLogger(__name__)
    for attempt, (engine, terms) in enumerate(attempts):
        try:
            results = DDGS(timeout=8).text(terms, backend=engine, max_results=4)
        except (DDGSException, OSError) as exc:
            logger.info("DDGS engine=%s attempt=%d error=%s", engine, attempt + 1, type(exc).__name__)
            results = []
        evidence = []
        for row in results:
            try:
                evidence.append(Evidence(title=row.get("title"), url=row.get("href"), snippet=row.get("body")))
            except ValidationError:
                continue
        if evidence:
            logger.info("DDGS engine=%s evidence=%d", engine, len(evidence))
            return evidence
        if attempt < len(attempts) - 1:
            sleep(0.5 * 2 ** attempt)
    logger.warning("DDGS returned no usable evidence after three attempts")
    return []
