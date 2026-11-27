# ClaimMesh — Tasks

Build in this order. Don't jump ahead to the extension before the backend pipeline is proven to work in isolation — debugging a multi-agent loop through a live browser extension is slow and painful.

## Phase 0 — Setup
- [x] Set up repo structure per `architecture.md`.
- [x] Verify skills per `SKILLS.md`; note which were usable.
- [x] Set up `.env.example` with placeholders for: `GROQ_API_KEY`, `GEMINI_API_KEY`, `TAVILY_API_KEY`, ChromaDB path/config.
- [x] `requirements.txt`: fastapi, uvicorn, langgraph, pydantic, instructor, groq, google-genai, chromadb, ddgs, deepeval, pytest.

## Phase 1 — Backend pipeline (complete)
- [x] Define the shared LangGraph state object (`state.py`).
- [x] Build Extractor node + Pydantic schema. Test with a few hardcoded post texts (mix of claim-bearing and opinion-only).
- [x] Build Research node with ChromaDB and DDGS as primary search, then cached Tavily evidence or Tavily REST as secondary. Preserve evidence from earlier passes if search is exhausted.
- [x] Build Verifier node + Pydantic schema (verdict, confidence, reasoning, sources).
- [x] Build Critic node + conditional edge logic (approve/reject, retry_count tracking, hard stop at 2).
- [x] Wire the full LangGraph graph together.
- [x] **Write the loop-termination test first, before anything else is "done."** Feed an adversarial claim designed to keep failing verification. Confirm: exactly 2 retries happen, then it force-terminates at `unverified`. This is the single most important test in the project.
- [x] Pass the ten plain-text cases end to end. The DDGS-primary live rerun passed 10/10 with zero new Tavily requests.

## Phase 2 — LLM routing
- [x] Build `llm/router.py`: per-agent model selection (env-configurable), Groq primary / Gemini fallback on error or rate limit.
- [x] Confirm fallback actually triggers (simulate a Groq failure/rate-limit and verify Gemini picks up).

## Phase 3 — FastAPI backend
- [x] Single POST endpoint accepting `{text, source, url}`, returning the JSON shape defined in `architecture.md`.
- [x] Basic request validation (reject empty text, cap max text length sensibly).
- [x] Local run and manual HTTP test with a synthetic post.
- [x] Add basic logging for Tavily call counts (budget visibility — see `rules.md` #3).

## Phase 4 — DeepEval suite
- [x] Build a small labeled test set: true claims, false claims, genuinely unverifiable claims, opinion-only text (should produce zero claims).
- [x] DeepEval tests for verdict accuracy against this set. All ten live cases and five scoring checks passed.
- [x] Reuse the Phase 1 pytest tests for loop termination.

## Phase 5 — Extension shell
- [x] `manifest.json` (MV3), with content scripts scoped to LinkedIn and X/Twitter and backend access scoped to loopback.
- [x] Content script: detect posts in feed, extract visible text, send to service worker. Verified against both feed fixtures in Chrome.
- [x] Service worker: fetch call to the backend (localhost during dev), return result to content script. Verified against the live local API from both feed fixtures.
- [x] Badge component: inject near post, color-coded, loading state, click-to-expand panel. Verified loading, verdict, sources, empty results and errors in Chrome.
- [ ] Manual test: load unpacked in Chrome, verify badges appear on real LinkedIn and Twitter/X posts against the locally running backend.

## Phase 6 — Deploy
- [ ] Deploy backend to Render free tier (Railway as documented fallback).
- [ ] Update extension's service worker to point at the deployed URL.
- [ ] Re-test end-to-end against the deployed backend, not localhost.
- [ ] Document cold-start behavior (free tier sleeps) in the README so it's not mistaken for a bug.

## Phase 7 — Wrap-up
- [ ] README: what it is, architecture diagram, how to run locally, how to load the extension unpacked, known limitations (free-tier token budget, platforms supported, etc.).
- [ ] Note any skills that were dropped and why (per `SKILLS.md`).
- [ ] Note anything cut or deferred, and why.
- [ ] Confirm `memory.md` has been kept up to date throughout (see that file).
