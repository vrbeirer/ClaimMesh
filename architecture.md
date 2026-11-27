# ClaimMesh — Architecture

## Web frontend

`web/` is a single-page React and TypeScript app built with Vite. It uses shadcn/ui button, textarea and badge primitives, Lenis, a scroll-linked GSAP reveal for each process step, and CSS motion for the hero and loading indicator. The page uses the palette and typefaces described in `design.md`.

The frontend sends `{text, source, url}` to the existing check handler through the same-origin `/api/check` alias. Link mode first calls `/api/resolve-post`. The resolver accepts direct public X and LinkedIn links, including LinkedIn short links that redirect directly to a validated public LinkedIn post. It fetches X oEmbed text or LinkedIn public metadata and prompts for pasted text when the platform returns unavailable or visibly truncated content.

Run `npm install` and `npm run build` in `web/`, then start `.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000` in `backend/` to serve the built app and API together. For frontend development, `npm run dev` proxies API requests to that backend.

This document fixes the tech stack and the shape of the system. Do not substitute pieces of this stack. If something here is genuinely unworkable (a package doesn't exist, a free tier changed), stop and flag it instead of silently swapping in something else.

## Chrome extension

Load `extension/` unpacked in Chrome and run the local backend on `127.0.0.1:8000`. The content script finds rendered posts on supported LinkedIn and X/Twitter pages. It asks the reader to expand collapsed posts and offers **Check with ClaimMesh** for expanded text. A click sends one request per tab. The content script checks the current route and cancels an in-flight check when its post or route changes. The worker validates extension identity and the trusted top-frame origin when the port opens. It sends the request without credentials to the fixed loopback `/check` endpoint. Set `EXTENSION_ORIGIN=chrome-extension://<extension-id>` if configuring the backend CORS origin.

The toolbar popup also accepts pasted text. Both extension surfaces open a Chrome runtime port for each check and send periodic messages while it runs. When the port closes, the worker aborts its fetch. Both surfaces use `POST /check?stream=true` through the worker. The backend sends response headers and leading JSON whitespace immediately, then sends the verdict when the pipeline completes. This avoids Chrome's service worker response-header deadline. Streamed pipeline failures return an `error` field. The ordinary web/API request keeps its existing response and HTTP error behavior.

Interactive checks have an 85-second backend deadline. If the deadline or a provider failure interrupts a multi-claim check, both clients show any completed verdicts and a `notice` with the number of claims checked. Provider cooldowns let the router skip endpoints that recently failed or rate-limited the app. The Critic still has a two-retry cap per claim.

Requests share an in-flight check when their cleaned post text matches. Permalinks, whitespace and standalone hashtag footers do not affect the match. The process keeps finished results for five minutes in a bounded cache. When a deadline or provider failure interrupts a check, another request for the same text resumes from the saved claim list and completed verdicts.

## High-level diagram
```
[Chrome Extension]
  content script (scrapes post text, injects badge)
        |
  service worker (handles fetch to backend, MV3 has no persistent bg page)
        |
        v
[FastAPI backend] ---- deployed on Render or Railway (free tier)
        |
        v
[LangGraph pipeline]
  Extractor -> Research -> Verifier -> Critic -> (loop or done)
        |              |
        |              v
        |        [ChromaDB cache] --miss--> [ddgs] --no evidence--> [Tavily cache or REST API]
        v
  [Groq] -> [Gemini] -> [OpenRouter] -> [NVIDIA Build]
```

## Tech stack (fixed)
- **Orchestration**: LangGraph. Build the pipeline as a real stateful graph with conditional edges — not a hardcoded Python if/else chain pretending to be a graph.
- **Agent structure**: each agent (Extractor, Research, Verifier, Critic) is its own LangGraph node with its own system prompt and its own Pydantic output schema. Don't merge agents into one mega-prompt.
- **LLM access**: Groq first and Gemini second, with per-agent model settings. OpenRouter and NVIDIA Build are optional third and fourth providers. Each provider has a model setting in `.env`. OpenRouter only accepts identifiers ending in `:free` or the `openrouter/free` alias. NVIDIA defaults to the free Build endpoint for Nemotron 3.5 Bolt E4B.
- **Structured output / guardrails**: Pydantic + Instructor on every agent's output. No agent should return free text that gets parsed with regex or string matching.
- **Search**: Reuse DDGS evidence from ChromaDB first. On a miss, try DDGS in automatic engine mode with a four-second engine timeout. On the initial pass, use the original claim as a backup query if it differs from the planned query. Critic retries use the newly planned terms. If DDGS yields no usable evidence, check cached Tavily results and its REST API. Limit Tavily basic search to 1,000 requests per UTC calendar month and its evidence to 12,000 lifetime tokens, including cached evidence. Use free provider accounts.
- **Backend**: Python, FastAPI. One service exposing an endpoint that accepts post text/URL and returns the pipeline's verdict as JSON.
- **Hosting**: Render free tier, with Railway free tier as the documented fallback if Render doesn't work out. Note free-tier cold starts/sleep in the README so it's not a surprise.
- **Extension**: Chrome Manifest V3. Content script + service worker split (content scripts can't always make the cross-origin backend call directly — route it through the service worker).
- **Eval**: DeepEval, testing (a) verdict accuracy against a labeled claim set and (b) loop termination correctness (the Critic→Research loop must never exceed 2 retries).

## Repo layout (propose this, adjust if there's a good reason)
```
claimmesh/
  backend/
    app/
      main.py                # FastAPI app entrypoint
      graph/
        state.py             # shared LangGraph state object
        nodes/
          extractor.py
          research.py
          verifier.py
          critic.py
        graph.py             # LangGraph graph definition + conditional edges
      schemas/                # Pydantic models per agent
      llm/
        router.py             # provider fallback order and model config
      search/
        tavily_client.py
        cache.py              # ChromaDB wrapper
        fallback.py            # DDGS primary search adapter
      config.py                # env var loading, model defaults, token budgets
    tests/
      eval/                   # DeepEval test suite
      unit/
    requirements.txt
    .env.example
    Dockerfile                # Build the backend with backend/ as the context
  extension/
    manifest.json
    content_script.js
    platforms.js             # platform post selectors and URL validation
    service_worker.js
    badge/                    # badge UI component(s)
    icons/
  docs/                        # this file and its siblings get copied here
  README.md
```

## Data flow contract (keep this stable so UI and backend don't drift)
Request to backend:
```json
{ "text": "raw post text", "source": "linkedin" | "twitter", "url": "optional post URL" }
```
Response from backend:
```json
{
  "claims": [
    {
      "claim": "string",
      "verdict": "verified" | "false" | "unverified",
      "confidence": 0.0,
      "sources": [{ "title": "string", "url": "string" }],
      "retries_used": 0
    }
  ]
}
```
If no checkable claims are found, return `"claims": []` and the extension shows no badge.

## State object passed through the LangGraph (minimum fields)
- `raw_text`
- `claims` (populated by Extractor)
- `current_claim`
- `research_results`
- `verdict`
- `confidence`
- `retry_count` (increment on every Critic rejection; hard stop at 2)
- `final_output`

## Non-negotiable correctness rule
The Critic → Research loop must be bounded. `retry_count` starts at 0, increments on each rejection, and the conditional edge must force a terminal `unverified` verdict once `retry_count >= 2`, regardless of what the Critic says. Write a test specifically for this (see `tasks.md`).

## Skills for this build
See `SKILLS.md` for which agent skills to install and how to verify they're actually usable before relying on them.
