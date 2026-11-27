import json
import re
from contextlib import nullcontext
from html.parser import HTMLParser
from urllib.parse import urlsplit

import requests


LINKEDIN_HOSTS = {"linkedin.com", "www.linkedin.com"}
MAX_POST_RESPONSE_BYTES = 2 * 1024 * 1024
LINKEDIN_POST_PATH = re.compile(
    r"/(?:posts/[\w%-]+[_-](?:activity|share|ugcPost)-[0-9]{1,25}(?:-[\w%-]+)?"
    r"|feed/update/urn:li:(?:activity|share|ugcPost):[0-9]{1,25})/?",
    re.ASCII,
)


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


def parse_https_link(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port is not None:
        raise ValueError("Use an HTTPS link to a public LinkedIn or X post.")
    return parsed


def expand_linkedin_short_link(path, slot):
    if not re.fullmatch(r"/(?:p/)?[A-Za-z0-9_-]{1,64}/?", path):
        raise ValueError("Use a LinkedIn short link that points directly to a post.")
    with slot(), requests.get(f"https://lnkd.in{path}", timeout=(4, 8),
                              allow_redirects=False, stream=True) as response:
        target = response.headers.get("Location")
        if not response.is_redirect or not target:
            raise LookupError
    parsed = parse_https_link(target)
    if parsed.hostname not in LINKEDIN_HOSTS or not LINKEDIN_POST_PATH.fullmatch(parsed.path):
        raise ValueError("This LinkedIn short link doesn’t point directly to a public LinkedIn post.")
    return parsed


def read_post_response(url, slot, *, params=None):
    with slot(), requests.get(url, params=params, timeout=(4, 8), allow_redirects=False, stream=True) as response:
        if response.status_code != 200:
            raise LookupError
        body = bytearray()
        for chunk in response.iter_content(chunk_size=65536):
            if len(body) + len(chunk) > MAX_POST_RESPONSE_BYTES:
                raise LookupError
            body.extend(chunk)
        return body


def resolve_post(url, *, slot=nullcontext):
    parsed = parse_https_link(url)
    if parsed.hostname == "lnkd.in":
        parsed = expand_linkedin_short_link(parsed.path, slot)
    host = parsed.hostname
    embed = EmbedText()
    if host in {"x.com", "www.x.com", "twitter.com", "www.twitter.com"}:
        match = re.fullmatch(r"/([A-Za-z0-9_]+)/status/([0-9]{1,25})/?", parsed.path)
        if not match:
            raise ValueError("Use a direct link to an X post.")
        canonical = f"https://x.com/{match[1]}/status/{match[2]}"
        body = read_post_response(
            "https://publish.x.com/oembed", slot,
            params={"url": canonical, "omit_script": "true", "hide_thread": "true"},
        )
        try:
            markup = json.loads(body).get("html")
        except (ValueError, AttributeError):
            raise LookupError from None
        if not isinstance(markup, str):
            raise LookupError
        embed.feed(markup)
        text = "".join(embed.parts).strip()
        source = "twitter"
    elif host in LINKEDIN_HOSTS:
        if not LINKEDIN_POST_PATH.fullmatch(parsed.path):
            raise ValueError("Use a direct link to a LinkedIn post.")
        canonical = f"https://www.linkedin.com{parsed.path}"
        embed.feed(read_post_response(canonical, slot).decode("utf-8", errors="replace"))
        text = re.sub(r"\s*\|\s*[\d,]+\s+comments? on LinkedIn\s*$", "", embed.description).strip()
        if text.casefold().startswith(("sign in", "join linkedin", "view ")):
            raise LookupError
        source = "linkedin"
    else:
        raise ValueError("Use a public LinkedIn or X post link.")
    if not text or text.endswith(("…", "...")) or len(text) > 12000:
        raise LookupError
    return {"text": text, "source": source, "url": canonical}
