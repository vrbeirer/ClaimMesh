import asyncio
import hashlib
import json
import logging
import os
import re
from collections import OrderedDict
from contextlib import asynccontextmanager, closing
from pathlib import Path
from threading import Event
from time import monotonic
from typing import Literal
from urllib.parse import urlsplit

import groq
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from google.genai.errors import APIError as GeminiAPIError
from instructor.v2.core.errors import InstructorRetryException
from openai import APIError as OpenAIAPIError
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator
from starlette.concurrency import run_in_threadpool

from app.admin import configure_admin
from app.beta_access import BetaAccess
from app.graph.nodes.extractor import clean_post_text
from app.llm.primary import GroqCoolingDown
from app.pipeline import create_pipeline
from app.post_links import resolve_post
from app.schemas.agents import Source
from app.work_budget import WorkBudget

CHECK_TIMEOUT = 85
RESULT_TTL = 300
MAX_CACHED_RESULTS = 128
MAX_REQUEST_BYTES = 192 * 1024
PRODUCTION_RENDER_HOST = "claimmesh-backend-rumu.onrender.com"


class CheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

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
    notice: str | None = None


class PostLink(BaseModel):
    url: HttpUrl


class BetaEmail(BaseModel):
    email: str = Field(min_length=3, max_length=254)


def create_app(pipeline_factory=create_pipeline):
    root = Path(__file__).resolve().parents[1]
    pull_request = os.getenv("IS_PULL_REQUEST")
    render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME")
    hosted = os.getenv("RENDER") is not None or render_host is not None
    if pull_request not in (None, "false") or (hosted and (pull_request != "false" or render_host != PRODUCTION_RENDER_HOST)):
        raise RuntimeError("Hosted preview API startup is disabled pending isolated test resources.")
    if not hosted:
        load_dotenv(root / ".env")
    beta = BetaAccess(root / os.getenv("CHROMA_PATH", ".chroma") / "beta-usage.sqlite3",
                      os.getenv("CLAIMMESH_SUPABASE_URL", ""), os.getenv("CLAIMMESH_SUPABASE_PUBLISHABLE_KEY", ""),
                      int(os.getenv("CLAIMMESH_BETA_CHECKS_PER_HOUR", "3")))
    activity_tasks = set()

    @asynccontextmanager
    async def lifespan(app):
        beta.initialize()
        app.state.pipeline = pipeline_factory()
        yield
        if activity_tasks:
            await asyncio.gather(*activity_tasks, return_exceptions=True)

    app = FastAPI(lifespan=lifespan, max_body_size=MAX_REQUEST_BYTES,
                  docs_url=None, redoc_url=None, openapi_url=None)
    dashboard_data = configure_admin(app, f"https://{PRODUCTION_RENDER_HOST}" if hosted else None)
    recent = OrderedDict()
    in_flight = {}
    check_budget = WorkBudget(concurrent=3, per_minute=12)
    link_budget = WorkBudget(concurrent=4, per_minute=30)
    origins = []
    extension_origin = os.getenv("EXTENSION_ORIGIN", "")
    web_origins = os.getenv("WEB_ORIGIN", "").split(",")
    configured_origins = [(extension_origin, "chrome-extension"), *((origin, "https") for origin in web_origins)]
    for value, scheme in configured_origins:
        origin = value.strip().rstrip("/")
        parsed = urlsplit(origin)
        if parsed.scheme == scheme and parsed.hostname and origin == f"{scheme}://{parsed.netloc}" and "*" not in origin:
            origins.append(origin)
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins,
                           allow_methods=["POST"], allow_headers=["Content-Type", "Authorization"])

    @app.get("/health", include_in_schema=False)
    async def health():
        return {"status": "ok"}

    def partial_result(snapshot, message, status_code):
        extracted, claims = snapshot
        if claims:
            return CheckResponse(claims=claims, notice=f"Checked {len(claims)} of {len(extracted)} claims. {message}")
        raise HTTPException(status_code=status_code, detail=message) from None

    def run_check(body: CheckRequest, stop, progress, account):
        # A cancelled HTTP request can leave a blocking provider call in progress.
        with check_budget.slot():
            return run_pipeline(body, stop, progress, account)

    def run_pipeline(body: CheckRequest, stop, progress, account):
        try:
            initial = {"raw_text": body.text}
            if account is not None:
                initial["account"] = account
            extracted, claims = progress[0]
            if extracted:
                initial.update(claims=extracted, final_output=claims)
            with closing(app.state.pipeline.stream(initial, stream_mode="values")) as states:
                for state in states:
                    if stop.is_set():
                        return None
                    progress[0] = (state.get("claims", []), state.get("final_output", []))
            return CheckResponse(claims=progress[0][1])
        except (groq.APIError, GroqCoolingDown, GeminiAPIError, OpenAIAPIError, InstructorRetryException):
            if stop.is_set():
                return None
            logging.getLogger(__name__).warning("Claim check could not get a valid response from the AI providers")
            return partial_result(progress[0], "The AI providers are temporarily unavailable. Check again to continue.", 503)
        except Exception as exc:
            logging.getLogger(__name__).error("Claim check failed error_type=%s", type(exc).__name__)
            if stop.is_set():
                return None
            return partial_result(progress[0], "The check could not finish. Check again to continue.", 503)

    async def bounded_check(body, progress, account):
        stop = Event()
        try:
            return await asyncio.wait_for(run_in_threadpool(run_check, body, stop, progress, account), CHECK_TIMEOUT)
        except TimeoutError:
            message = "The deadline was reached. Check this post again to continue."
            return partial_result(progress[0], message, 504)
        finally:
            stop.set()

    def remember(key, snapshot, result):
        recent[key] = (monotonic() + RESULT_TTL, snapshot, result)
        recent.move_to_end(key)
        if len(recent) > MAX_CACHED_RESULTS:
            recent.popitem(last=False)

    async def check_once(body, key, snapshot, account):
        progress = [snapshot]
        try:
            result = await bounded_check(body, progress, account)
        except HTTPException:
            if progress[0][0]:
                remember(key, progress[0], None)
            raise
        remember(key, progress[0], None if result.notice else result)
        return result

    async def shared_check(body, account):
        # The graph analyzes the cleaned text. Platform and permalink are presentation metadata.
        key = (account, hashlib.sha256(clean_post_text(body.text).encode()).digest())
        snapshot = ([], [])
        cached = recent.get(key)
        if cached:
            expires, saved, result = cached
            if monotonic() < expires:
                recent.move_to_end(key)
                if result is not None:
                    return result
                snapshot = saved
            else:
                del recent[key]

        task, waiters = in_flight.get(key, (None, 0))
        if task is None:
            task = asyncio.create_task(check_once(body, key, snapshot, account))
        in_flight[key] = (task, waiters + 1)
        try:
            return await asyncio.shield(task)
        finally:
            _, waiters = in_flight[key]
            if waiters == 1:
                del in_flight[key]
                if not task.done():
                    task.cancel()
            else:
                in_flight[key] = (task, waiters - 1)

    async def recorded_check(body, account):
        outcome = "failed"
        try:
            result = await shared_check(body, account)
            outcome = "partial" if result.notice else "completed"
            return result
        except HTTPException as exc:
            outcome = "timeout" if exc.status_code == 504 else "failed"
            raise
        except asyncio.CancelledError:
            outcome = "canceled"
            raise
        finally:
            if dashboard_data is not None and len(activity_tasks) < 32:
                task = asyncio.create_task(run_in_threadpool(
                    dashboard_data.record_check, account, "extension" if account else "web",
                    body.source if body.url else "paste", outcome,
                ))
                activity_tasks.add(task)
                task.add_done_callback(activity_tasks.discard)

    async def stream_check(body: CheckRequest, account):
        task = asyncio.create_task(recorded_check(body, account))
        try:
            # JSON permits leading whitespace. Send it immediately so Chrome receives
            # response headers while the pipeline is still running.
            yield " "
            while not task.done():
                done, _ = await asyncio.wait({task}, timeout=10)
                if not done:
                    yield " "
            try:
                yield task.result().model_dump_json(exclude_none=True)
            except HTTPException as exc:
                yield json.dumps({"error": exc.detail})
        finally:
            if not task.done():
                task.cancel()

    async def check_post(body: CheckRequest, stream: bool, account: str | None):
        if re.fullmatch(r"https?://\S+", body.text.strip(), flags=re.IGNORECASE):
            raise HTTPException(status_code=422, detail="Paste the text of the post, or use a direct public post link in the web checker.")
        if stream:
            return StreamingResponse(stream_check(body, account), media_type="application/json",
                                     headers={"Cache-Control": "no-store"})
        return await recorded_check(body, account)

    @app.post("/api/check", response_model=CheckResponse, response_model_exclude_none=True, include_in_schema=False)
    @app.post("/check", response_model=CheckResponse, response_model_exclude_none=True)
    async def check(body: CheckRequest, stream: bool = False):
        return await check_post(body, stream, None)

    @app.post("/beta/check", response_model=CheckResponse, response_model_exclude_none=True)
    async def beta_check(body: CheckRequest, authorization: str | None = Header(default=None)):
        account = await run_in_threadpool(beta.consume, authorization)
        return await check_post(body, True, account)

    @app.post("/beta/email-eligibility", status_code=204)
    async def beta_email_eligibility(body: BetaEmail):
        beta.require_permanent_email(body.email)

    @app.post("/api/resolve-post", response_model=CheckRequest, include_in_schema=False)
    @app.post("/resolve-post", response_model=CheckRequest)
    def read_post(body: PostLink):
        try:
            return CheckRequest.model_validate(resolve_post(str(body.url), slot=link_budget.slot))
        except (requests.RequestException, LookupError):
            raise HTTPException(422, "This post’s text isn’t available from the link. Paste the post text instead.") from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    dist = Path(__file__).resolve().parents[2] / "web" / "dist"
    if (dist / "index.html").is_file():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")

    return app


app = create_app()
