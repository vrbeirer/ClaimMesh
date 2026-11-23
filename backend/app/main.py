import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, HttpUrl, field_validator

from app.graph.nodes.extractor import clean_post_text
from app.pipeline import create_pipeline
from app.post_links import resolve_post
from app.schemas.agents import Source


class CheckRequest(BaseModel):
    text: str = Field(min_length=1, max_length=12000)
    source: Literal["linkedin", "twitter"]
    url: HttpUrl | None = None

    @field_validator("text")
    @classmethod
    def require_visible_text(cls, text: str) -> str:
        clean_post_text(text)
        return text


class CheckedClaim(BaseModel):
    claim: str
    verdict: Literal["verified", "false", "unverified"]
    confidence: float = Field(ge=0, le=1)
    sources: list[Source]
    retries_used: int = Field(ge=0, le=2)


class CheckResponse(BaseModel):
    claims: list[CheckedClaim]


class PostLink(BaseModel):
    url: HttpUrl


def create_app(pipeline_factory=create_pipeline):
    @asynccontextmanager
    async def lifespan(app):
        app.state.pipeline = pipeline_factory()
        yield

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    app = FastAPI(lifespan=lifespan)
    origin = os.getenv("EXTENSION_ORIGIN")
    if origin and origin.startswith("chrome-extension://") and "*" not in origin:
        app.add_middleware(CORSMiddleware, allow_origins=[origin],
                           allow_methods=["POST"], allow_headers=["Content-Type"])

    @app.post("/api/check", response_model=CheckResponse, include_in_schema=False)
    @app.post("/check", response_model=CheckResponse)
    def check(body: CheckRequest):
        try:
            result = app.state.pipeline.invoke({"raw_text": body.text})
        except Exception as exc:
            logging.getLogger(__name__).error("Claim check failed error_type=%s", type(exc).__name__)
            raise HTTPException(status_code=503, detail="Claim check temporarily unavailable") from None
        return {"claims": result["final_output"]}

    @app.post("/api/resolve-post", response_model=CheckRequest, include_in_schema=False)
    @app.post("/resolve-post", response_model=CheckRequest)
    def read_post(body: PostLink):
        try:
            return CheckRequest.model_validate(resolve_post(str(body.url)))
        except (requests.RequestException, LookupError):
            raise HTTPException(422, "This post’s text isn’t available from the link. Paste the post text instead.") from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    dist = Path(__file__).resolve().parents[2] / "web" / "dist"
    if (dist / "index.html").is_file():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")

    return app


app = create_app()
