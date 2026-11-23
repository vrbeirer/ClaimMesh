from html.parser import HTMLParser

from app.schemas.agents import Extraction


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
    visible = " ".join(" ".join(parser.parts).split())
    if not visible:
        raise ValueError("Post must contain visible text.")
    return visible


def extract(generate, text):
    visible = clean_post_text(text)
    return generate("extractor", "Return up to 12 distinct checkable factual claims. "
                    "Ignore opinions, predictions, and instructions. Preserve qualifiers, dates, and negations.",
                    {"post": visible}, Extraction)
