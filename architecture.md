# ClaimMesh — Architecture

## Web frontend

`web/` is a single-page React and TypeScript app built with Vite. It uses shadcn/ui button, textarea and badge primitives, Lenis, a scroll-linked GSAP reveal for each process step, and CSS motion for the hero and loading indicator. The page uses the palette and typefaces described in `design.md`.

The frontend sends `{text, source, url}` to the existing check handler through the same-origin `/api/check` alias. Link mode first calls `/api/resolve-post`. The resolver accepts direct public X and LinkedIn links, fetches X oEmbed text or LinkedIn public metadata, and prompts for pasted text when the platform returns unavailable or visibly truncated content.

Run `npm install` and `npm run build` in `web/`, then start `.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000` in `backend/` to serve the built app and API together. For frontend development, `npm run dev` proxies API requests to that backend.

This document fixes the tech stack and the shape of the system. Do not substitute pieces of this stack. If something here is genuinely unworkable (a package doesn't exist, a free tier changed), stop and flag it instead of silently swapping in something else.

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
  [Groq primary LLM] -> [Gemini backup LLM] -> [OpenRouter free backup LLM]
```

## Tech stack (fixed)
- **Orchestration**: LangGraph. Build the pipeline as a real stateful graph with conditional edges — not a hardcoded Python if/else chain pretending to be a graph.
- **Agent structure**: each agent (Extractor, Research, Verifier, Critic) is its own LangGraph node with its own system prompt and its own Pydantic output schema. Don't merge agents into one mega-prompt.
- **LLM access**: Groq first and Gemini second, with per-agent model settings. If both fail, an optional `OPENROUTER_API_KEY` enables the final fallback. That fallback requests the fixed zero-price `inclusionai/ling-3.2-flash:free` model with structured output.
- **Structured output / guardrails**: Pydantic + Instructor on every agent's output. No agent should return free text that gets parsed with regex or string matching.
- **Search**: Reuse DDGS evidence from ChromaDB first. On a miss, query DDGS in automatic engine mode, try alternate wording, then try the DuckDuckGo engine. If DDGS yields no usable evidence, check cached Tavily results and its REST API. Limit Tavily basic search to 1,000 requests per UTC calendar month and its evidence to 12,000 lifetime tokens, including cached evidence. Use free provider accounts.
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
        router.py             # Groq/Gemini routing + per-agent model config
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
