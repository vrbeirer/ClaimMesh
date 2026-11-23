from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


MAX_CLAIMS = 12


class Extraction(BaseModel):
    claims: list[str] = Field(max_length=MAX_CLAIMS)


class Source(BaseModel):
    title: str
    url: HttpUrl


class Evidence(Source):
    snippet: str


class Research(BaseModel):
    evidence: list[Evidence]


class Verdict(BaseModel):
    verdict: Literal["verified", "false", "unverified"]
    confidence: float = Field(ge=0, le=1)
    reasoning: str
    sources: list[Source]


class Critique(BaseModel):
    approved: bool
    feedback: str
