import re
from html.parser import HTMLParser

from app.schemas.agents import Extraction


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
    return generate("extractor", "Return up to 12 distinct factual assertions that can be checked against "
                    "independent public sources. Preserve qualifiers, dates, and negations. "
                    "Ignore opinions, predictions, requests, and platform engagement counts. "
                    "For a specific hiring post, keep one checkable claim that the named employer advertised "
                    "the stated opening. Keep the role, location and requisition ID when provided. "
                    "Do not turn pay, duties, eligibility, application instructions or repost requests into "
                    "additional claims. Keep other independent factual assertions. Return an empty list when "
                    "none qualify.",
                    {"post": visible}, Extraction)
