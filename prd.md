# ClaimMesh — Product Requirements Document

## What this is
ClaimMesh is a Chrome extension (Manifest V3) that checks factual claims inside LinkedIn and Twitter/X posts before a user reshares them. It shows an inline badge (Verified / False / Unverified) with a confidence score and sources, so the user can make an informed call instead of blindly resharing something false.

## Who this is for
- Primary: the builder's own portfolio project, meant to demonstrate a real multi-agent AI system (not a toy demo).
- Secondary: anyone who wants a quick sanity check on a viral claim before resharing it.

## Problem
Viral claims on LinkedIn/Twitter spread faster than they can be verified. People reshare first and find out later. There's no inline, low-friction way to get a confidence-scored verdict on a claim without leaving the page.

## Core user flow
1. User browses LinkedIn or Twitter/X normally.
2. The extension's content script detects posts in the feed and extracts visible text.
3. Text is sent to the backend, which runs it through a 4-agent pipeline.
4. A badge appears inline next to the post: green (Verified), red (False), gray (Unverified), with a small confidence indicator.
5. Clicking the badge expands a small panel showing: the claim(s) found, the verdict, confidence score, and the sources used.
6. User decides whether to reshare, informed by the badge.

## Agent pipeline (do not change this flow)
```
Extractor → [for each claim] → Research → Verifier → Critic →
  (approve → done) or (reject → back to Research, max 2 retries) → Output badge
```
- **Extractor**: pulls factual, checkable claims out of post text. Ignores opinions, hot takes, vague statements. Output: list of claim strings only.
- **Research**: checks ChromaDB for DDGS evidence first and uses an LLM to form concise search terms. It searches DDGS on a cache miss and tries cached Tavily evidence or the Tavily REST API when DDGS yields no usable results. It returns evidence snippets and source URLs.
- **Verifier**: given the claim + research results, produces a verdict (`verified` / `false` / `unverified`), a confidence score (0–1), reasoning, and the sources used.
- **Critic**: reviews the Verifier's output for soundness. If confidence is low or reasoning is weak, routes back to Research (max 2 retries total). After 2 failed retries, force the verdict to `unverified` and stop — never loop forever.
- **Output**: final verdict object is sent back to the extension and rendered as a badge.

## In scope (v1)
- Chrome extension, Manifest V3, content script + service worker.
- FastAPI backend implementing the full LangGraph pipeline above.
- Support for LinkedIn and Twitter/X feed posts (DOM scraping for post text).
- Inline badge + expandable panel UI.
- ChromaDB semantic cache to reduce repeat Tavily calls.
- Deployment to Render or Railway free tier.
- Basic DeepEval test suite covering verdict accuracy and loop termination.

## Out of scope (v1) — do not build these unless explicitly asked later
- Any platform other than LinkedIn and Twitter/X.
- User accounts, login, or any personal data storage.
- Payment/subscription anything.
- Mobile app.
- Browser extensions for Firefox/Safari/Edge (Chrome only for now).
- Local LLM hosting (no Ollama, no self-hosted models — cloud API only).
- Image/video claim verification — text claims only.

## Constraints (hard, non-negotiable)
- **Budget**: this is a zero-to-near-zero-cost project. Free tiers only:
  - Groq free tier (primary LLM), Gemini free tier (backup LLM)
  - Tavily: 12,000-token lifetime evidence budget — must be protected by caching + fallback
  - Render or Railway free tier for hosting
  - No paid API keys, no paid infra, no Ollama/local model hosting
- **Stack is fixed** — see `architecture.md`. Do not substitute orchestration frameworks, vector DBs, or search providers without explicit approval.
- **Loop termination is mandatory** — the Critic→Research loop must hard-stop at 2 retries. This is a correctness requirement, not a nice-to-have.
- **No skill in the project that isn't actually available/installable.** If a referenced skill can't be installed or verified in this environment, skip it and say so — do not leave broken references or partial skill folders in the repo.

## Success criteria for v1
- Extension loads unpacked in Chrome, badges appear on real LinkedIn/Twitter posts within a few seconds of page load.
- Pipeline correctly terminates (never infinite-loops) on at least a dozen adversarial test claims.
- Backend runs locally and deployed on Render/Railway free tier without errors.
- DeepEval suite passes on a baseline set of claims (mix of true, false, unverifiable).
- Total spend: $0 during build. (The only unavoidable future cost is the $5 one-time Chrome Web Store fee, and only if/when it's actually published — not required for v1.)

## Open questions Codex should flag back to the user, not silently decide
- Exact UI placement/styling of the badge (hand this to the frontend/design skill chosen in `design.md`).
- Whether Research needs its own lightweight LLM call to form search queries, or can pass the claim text directly to Tavily/duckduckgo.
- Which specific Groq/Gemini model IDs to default to (pick reasonable free-tier defaults, but confirm before locking in).
