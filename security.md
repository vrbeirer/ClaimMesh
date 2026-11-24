# ClaimMesh — Security

Scaled to what this project actually is (a portfolio-grade multi-agent Chrome extension, not a bank), but still worth getting right.

## Secrets
- `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `TAVILY_API_KEY` live only in `.env`, which is gitignored. `.env.example` has placeholder values, never real ones.
- Never log API keys, even at debug level.
- When deploying to Render/Railway, set these as platform environment variables, not baked into the Docker image or committed anywhere.

## Extension permissions
- `manifest.json` permissions should be scoped to exactly what's needed: `linkedin.com`, `x.com`/`twitter.com` host permissions, and whatever's needed to talk to the backend. Don't request `<all_urls>` or broad host permissions "just in case."
- No unnecessary permissions (no `tabs`, `history`, `bookmarks`, etc. unless something in the build genuinely needs them).

## Backend
- CORS: once the extension has a stable ID, scope `Access-Control-Allow-Origin` to that extension's origin specifically, not `*`. During early local dev, `*` is fine temporarily, but this needs tightening before anything is called "done."
- Validate input on the POST endpoint: reject empty/missing text, cap max text length (prevents someone from sending a massive payload and burning LLM tokens on garbage).
- Don't trust DOM-scraped text blindly before it goes into a prompt — basic sanitization (strip script-like content, cap length) before it's used in any LLM call. This is a Chrome extension pulling arbitrary user-generated content off the internet; treat it as untrusted input.
- Rate-limit the backend endpoint if easy to add (even a simple in-memory per-IP limiter) — this protects the Tavily token budget from accidental abuse (e.g. a bug that causes the content script to spam requests).

## Data handling
- No user accounts, no login, no personal data storage. This project doesn't need a database of users — keep it that way per `prd.md`'s scope.
- ChromaDB cache stores claim text + search results, not any personally identifying information about the user browsing. Don't accidentally log or cache the user's own identity, browsing history, or session info.
- If logging is added for debugging, make sure it's not logging full post content persistently in a way that could leak someone else's LinkedIn/Twitter post content long-term. Short-lived debug logs during development are fine; don't ship persistent full-content logging to production.

## Dependency hygiene
- Keep `requirements.txt` pinned to specific versions once the build stabilizes, not loose ranges, so a future `pip install` doesn't silently pull in a breaking or compromised update.
- If any skill from `SKILLS.md` involves running an install script from a third-party repo, read what the install script actually does before running it (especially anything with elevated permissions or that touches files outside the project folder).

## Out of scope for v1 (don't over-build this)
- No need for OAuth, JWT, or any auth system — there's no user login in this version.
- No need for a WAF, no need for penetration testing tooling. This is proportionate security for a small free-tier project, not enterprise hardening.
