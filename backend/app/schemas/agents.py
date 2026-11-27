from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator


MAX_CLAIMS = 12


class Extraction(BaseModel):
    claims: list[str] = Field(max_length=MAX_CLAIMS)


class Source(BaseModel):
    title: str
    url: HttpUrl


class Evidence(Source):
    snippet: str

    @model_validator(mode="after")
    def normalize_title(self):
        title = " ".join(self.title.split())
        # Some search results join several unrelated headlines into one title.
        self.title = title if 0 < len(title) <= 160 else (self.url.host or str(self.url))
        return self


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
