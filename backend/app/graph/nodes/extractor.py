import re
from html.parser import HTMLParser

from app.schemas.agents import MAX_CLAIMS, Extraction


HASHTAG_LINE = re.compile(r"(?:#\w+\s*)+")


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden = True

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def clean_post_text(text):
    if not isinstance(text, str) or len(text) > 12000:
        raise ValueError("Post must contain at most 12,000 characters.")
    parser = VisibleText()
    parser.feed(text)
    parser.close()
    lines = " ".join(parser.parts).rstrip().splitlines()
    while lines and (not lines[-1].strip() or HASHTAG_LINE.fullmatch(lines[-1].strip())):
        lines.pop()
    visible = " ".join(" ".join(lines).split())
    if not visible:
        raise ValueError("Post must contain visible text.")
    return visible


def extract(generate, text):
    visible = clean_post_text(text)
    # Leave room for several independent facts while bounding research for short posts.
    limit = min(MAX_CLAIMS, max(3, (len(visible.split()) + 49) // 50))
    extraction = generate("extractor", f"Return at most {limit} distinct, central factual assertions that "
                    "can be checked against independent public sources. Rank the most important and "
                    "checkable claims first. Preserve qualifiers, dates, and negations. "
                    "Ignore opinions, rhetorical questions, predictions, requests, and platform engagement counts. "
                    "Skip vague comparisons and generalizations with no defined scope or measurable facts. "
                    "Treat examples or a list of related benefits supporting the same point as one idea. "
                    "Include that idea only if it makes a concrete factual assertion. Keep independently "
                    "checkable facts separate even when the post is short. When a post mainly reports one "
                    "person's opinions, keep at most one checkable attribution if publicly traceable. "
                    "Do not turn the person's opinions into standalone facts. "
                    "For a specific hiring post, keep one checkable claim that the named employer advertised "
                    "the stated opening. Keep the role, location and requisition ID when provided. "
                    "Do not turn pay, duties, eligibility, application instructions or repost requests into "
                    "additional claims. Keep other independent factual assertions. Return an empty list when "
                    "none qualify.",
                    {"post": visible}, Extraction)
    claims = []
    seen = set()
    for candidate in extraction.claims:
        claim = " ".join(candidate.split())
        key = claim.rstrip(".!?").casefold()
        if key and key not in seen:
            seen.add(key)
            claims.append(claim)
            if len(claims) == limit:
                break
    return Extraction(claims=claims)
