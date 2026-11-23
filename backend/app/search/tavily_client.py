import logging
import hashlib
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

import requests
import tiktoken
from pydantic import ValidationError

from app.schemas.agents import Evidence


log = logging.getLogger(__name__)


def excerpt_terms(text):
    words = set(re.findall(r"\w{3,}", text.casefold())) - {"the", "and", "was", "are", "for", "with"}
    return {word.removesuffix("ed") if len(word) > 5 else word for word in words}


class Tavily:
    def __init__(self, path, key, monthly_credits=1000, lifetime_tokens=12000):
        self.path = path
        self.key = key
        self.monthly_credits = max(0, min(1000, monthly_credits))
        self.lifetime_tokens = max(0, min(12000, lifetime_tokens))
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS usage (name TEXT PRIMARY KEY, used INTEGER NOT NULL)")

    def spend(self, name, amount, limit):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO usage VALUES (?, 0)", (name,))
            changed = db.execute("UPDATE usage SET used = used + ? WHERE name = ? AND used + ? <= ?",
                                 (amount, name, amount, limit))
            return changed.rowcount == 1

    def search(self, query):
        # Leave a small margin when there's too little room for a sourced excerpt.
        if not self.key or not self.spend("tokens", 0, self.lifetime_tokens - 128):
            log.info("Tavily request skipped: missing key or insufficient evidence allowance")
            return []
        month = datetime.now(timezone.utc).strftime("%Y-%m")
        if not self.spend(month, 1, self.monthly_credits):
            log.info("Tavily request skipped: monthly credit cap")
            return []
        # Reserve before sending. A timeout can still consume a provider credit.
        log.info("Tavily basic search reserved one credit month=%s reservations=%d",
                 month, self.used(month))
        response = requests.post("https://api.tavily.com/search",
                                 headers={"Authorization": f"Bearer {self.key}"},
                                 json={"query": query, "search_depth": "basic", "max_results": 4,
                                       "include_raw_content": False},
                                 timeout=(5, 15))
        response.raise_for_status()
        evidence = []
        for row in response.json()["results"]:
            try:
                item = Evidence(title=row.get("title"), url=row.get("url"), snippet=row.get("content"))
            except ValidationError:
                continue
            evidence.append(item)
        return evidence

    def used(self, name):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT used FROM usage WHERE name=?", (name,)).fetchone()
        return row[0] if row else 0

    def admit_evidence(self, items, claim, retry=0, origin="search"):
        encoding = tiktoken.get_encoding("cl100k_base")
        accepted = []
        raw_tokens = admitted_tokens = 0
        terms = excerpt_terms(claim)
        for item in items:
            raw_tokens += len(encoding.encode_ordinary(item.model_dump_json()))
            with closing(sqlite3.connect(self.path)) as db:
                used = db.execute("SELECT used FROM usage WHERE name='tokens'").fetchone()
            limit = min(160, self.lifetime_tokens - (used[0] if used else 0))
            size = len(encoding.encode_ordinary(item.model_dump_json()))
            if size > limit:
                # Prefer an intact sentence with matching entities, dates and context.
                sentences = re.split(r"(?<=[.!?])\s+|\n+", item.snippet.strip())
                ranked = sorted(sentences, key=lambda s: len(terms & excerpt_terms(s)), reverse=True)
                for sentence in ranked:
                    if not terms.intersection(excerpt_terms(sentence)):
                        continue
                    shorter = item.model_copy(update={"snippet": sentence})
                    size = len(encoding.encode_ordinary(shorter.model_dump_json()))
                    if size <= limit:
                        item = shorter
                        break
                else:
                    continue
            if self.spend("tokens", size, self.lifetime_tokens):
                accepted.append(item)
                admitted_tokens += size
        log.info("claim_id=%s retry=%d tavily_origin=%s input_tokens=%d admitted_tokens=%d "
                 "input_sources=%d admitted_sources=%d", hashlib.sha256(claim.encode()).hexdigest()[:12],
                 retry, origin, raw_tokens, admitted_tokens, len(items), len(accepted))
        return accepted
