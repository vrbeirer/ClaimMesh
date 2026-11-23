import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

import requests


class EmbedText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paragraph = False
        self.parts = []
        self.description = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "p":
            self.paragraph = True
        if tag == "br" and self.paragraph:
            self.parts.append("\n")
        if tag == "meta" and attrs.get("property") == "og:description":
            self.description = attrs.get("content") or ""

    def handle_endtag(self, tag):
        if tag == "p":
            self.paragraph = False
            self.parts.append("\n")

    def handle_data(self, data):
        if self.paragraph:
            self.parts.append(data)


def resolve_post(url):
    parsed = urlsplit(url)
    host = parsed.hostname
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port is not None:
        raise ValueError("Use an HTTPS link to a public LinkedIn or X post.")
    embed = EmbedText()
    if host in {"x.com", "www.x.com", "twitter.com", "www.twitter.com"}:
        match = re.fullmatch(r"/([A-Za-z0-9_]+)/status/([0-9]{1,25})/?", parsed.path)
        if not match:
            raise ValueError("Use a direct link to an X post.")
        canonical = f"https://x.com/{match[1]}/status/{match[2]}"
        response = requests.get("https://publish.x.com/oembed",
                                params={"url": canonical, "omit_script": "true", "hide_thread": "true"},
                                timeout=(4, 8), allow_redirects=False)
        if response.status_code != 200:
            raise LookupError
        try:
            markup = response.json().get("html")
        except (ValueError, AttributeError):
            raise LookupError from None
        if not isinstance(markup, str):
            raise LookupError
        embed.feed(markup)
        text = "".join(embed.parts).strip()
        source = "twitter"
    elif host in {"linkedin.com", "www.linkedin.com"}:
        match = re.fullmatch(r"/(?:posts/[\w%-]+_activity-([0-9]{1,25})(?:-[\w%-]+)?|feed/update/urn:li:(?:activity|share|ugcPost):([0-9]{1,25}))/?",
                             parsed.path, re.ASCII)
        if not match:
            raise ValueError("Use a direct link to a LinkedIn post.")
        canonical = f"https://www.linkedin.com{parsed.path}"
        response = requests.get(canonical, timeout=(4, 8), allow_redirects=False)
        if response.status_code != 200:
            raise LookupError
        embed.feed(response.text)
        text = embed.description.strip()
        if text.casefold().startswith(("sign in", "join linkedin", "view ")):
            raise LookupError
        source = "linkedin"
    else:
        raise ValueError("Use a public LinkedIn or X post link.")
    if not text or text.endswith(("…", "...")) or len(text) > 12000:
        raise LookupError
    return {"text": text, "source": source, "url": canonical}
