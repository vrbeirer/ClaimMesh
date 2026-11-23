# ClaimMesh — Memory

This file is a running log, not a static spec. Codex should update it as work happens, so a future session (or a human, or a different AI) can pick up context without re-reading the whole chat history.

## How to use this file
- After any meaningful chunk of work (a phase from `tasks.md`, a design decision, a workaround for a free-tier limitation), append a dated entry below.
- Keep entries short: what changed, why, and anything a future session needs to know to not redo or undo it.
- If a decision in `prd.md`, `architecture.md`, `rules.md`, or `design.md` gets revised during the build, note it here with the reason — don't silently diverge from the spec docs without a record.
- If a skill from `SKILLS.md` was tried and dropped, log it here too, so nobody wastes time trying it again.

## Log

### [Session 1 — initial build kickoff]
- Status: not started yet. This is the first entry placeholder — replace/extend as work begins.
- Known constraints going in: Groq + Gemini free tiers, 9k Tavily tokens total, Render/Railway free tier, no paid services, no Ollama.
- Pipeline is fixed: Extractor → Research → Verifier → Critic, max 2 retries, hard-stop to `unverified`.

<!-- Add new dated entries below this line as work progresses. Do not delete prior entries — this is a history, not a status snapshot. -->

### 2026-11-23 — Phase 0 preflight, implementation paused

- Read all nine handoff files in order. The user's REST correction supersedes the older Tavily MCP wording. Check ChromaDB before calling Tavily directly with an API key.
- The user requested an Apple-style badge and panel. Installed apple-design in the user Codex skills directory at upstream revision 91e1566 and applied its disclosure guidance to the written brief. Automatic skill discovery in a fresh session is still untested.
- UI UX Pro Max was already installed and its UX search returned keyboard-focus guidance. Keep Apple Design as the primary reference. Impeccable's Windows engine and Taste's copy linter ran from temporary clones. Neither was installed into ClaimMesh. Skip Emil Kowalski's motion guidance for this small disclosure. gstack's Windows setup stopped because Bun was missing.
- Phase 0 awaits the user's decision on duckduckgo-search, whose maintainer directs users to ddgs. Proposed using its DuckDuckGo-only backend. No dependency substitution or implementation has occurred.
- Keep the handoff files at the root to avoid duplicate task and memory logs. The first Phase 1 test should observe one initial research pass plus exactly two retries on persistent rejection, then an unverified verdict. Prove the pipeline on plain text before building any extension files.

### 2026-11-23 — Phase 0 setup

- Approved ddgs with its DuckDuckGo backend selected explicitly. Installed the fixed stack in backend/.venv on Python 3.11.9, pinned the direct dependencies, and verified pip check passed. Added placeholder settings and gitignore rules. Apple Design now appears in the host skill catalog. Earlier skill drops still apply.
- Updated the handoff documents to reflect direct Tavily REST calls. The user approved 9,000 lifetime evidence tokens plus 1,000 basic requests per UTC month. Keep paid usage disabled in the provider account. Persistent SQLite counters share the Chroma data directory.

### 2026-11-23 — Phase 1 partial, live verification blocked

- Wrote the retry-cap test first. Both persistent rejection and approval at the cap forced unverified after exactly two retries for each of 12 claims. Implemented the four nodes and browser-free LangGraph. Research currently uses a structured search query to act on Critic feedback. The Extractor currently caps a post at 12 claims.
- Eight offline tests passed, including a plain-text run through the four node implementations using scripted providers. A separate real ChromaDB smoke check passed. Ten live tests are opt-in and have not run.
- The live DuckDuckGo-only adapter returned no evidence for two public queries. A direct ddgs call raised DDGSException: No results found. The cause is unconfirmed. Keep the approved provider and re-test before marking Research complete.
- The provider keys and model settings were empty during preflight. Phase 1 awaits a credentialed plain-text run. No extension or later phase started.

### 2026-11-23 — Phase 1 live run and fallback handling

- Used the supplied provider credentials in the ignored local environment and selected openai/gpt-oss-120b for this run. DuckDuckGo now makes up to three attempts with 0.5 s and 1 s backoff. Research carries prior evidence through retries of the same claim. All 11 offline tests passed.
- Ran all ten live plain-text cases. Eight matched their labels. Groq occasionally rejected a missing structured tool call and enforced a per-minute rate limit. Added bounded retries for those responses. Reran the two failures. Both reached a terminal verdict with empty sources and returned unverified instead of the expected verified.
- The remaining cases are Japan hosting the 1964 Summer Olympics and the 1969 first crewed Moon landing. The local ledger recorded 8,948 of 9,000 evidence tokens and nine basic search reservations. The user reports a separate 1,000-credit limit on the Tavily key. Below 128 remaining evidence tokens, Research uses fallback. No quota reset or provider substitution. Phase 1 accuracy gate remains open.

### 2026-11-23 — Phase 1 cache and evidence audit

- Replayed the ten public inputs live with instrumentation before changing retrieval. Initial cache hits were Venus, Moon size, Japan, Pacific size, Canberra and CO2. Moon landing, the four extracted survey claims and the two envelope claims missed. The opinion produced no lookup. Six hits in 13 initial lookups (46.2%), zero hits in 15 retry lookups, six in 28 overall (21.4%). Seven cases failed and three passed with 52 evidence tokens left. The original live run had only aggregate counters, so its exact historical hit ratio is unknown.
- Japan had four Tavily sources cached at 154, 342, 377 and 376 serialized evidence tokens. The old whole-result admission step rejected all four. The Moon landing had no entry. The earlier planner failed before searching, and the later budget guard skipped Tavily. There was no captured historical Moon-landing response size. The instrumented replay showed zero sources entering Verifier in both cases.
- Moved initial cache lookup ahead of query planning, added direct key lookup, and passed prior evidence to the retry planner so it can reuse sources or seek missing information. Added counts for cache hits, source handoff, citation grounding and Tavily evidence tokens. Admission now prefers a relevant whole sentence when the source exceeds the available allowance or the 160-token per-source ceiling.
- Fourteen offline tests passed. In a targeted live rerun Japan passed with one grounded Olympedia citation, 45 tokens admitted from cache and no fresh Tavily call. Moon landing still failed without evidence. Final counters: 8,993 lifetime evidence tokens and nine monthly request reservations. A full ten-case pass under the revised code is still outstanding.
### 2026-11-23 — Phase 2 routing

- Wired Groq primary and Gemini fallback into the pipeline. Models come from provider defaults or per-agent environment overrides. Simulated Groq 429 and 500 responses routed to Gemini. The installed Gemini adapter initialized locally. A live Gemini request requires the missing key and model settings.

### 2026-11-23 — Phase 3 API

- Added POST /check with the architecture's response shape, a 12,000-character limit and an optional exact extension origin for CORS. Tavily logs the monthly reservation count. Verified HTTP 200 from local Uvicorn with a synthetic opinion through live Groq. Simulated HTTP checks exercised a nonempty response, invalid inputs and safe handling of upstream failures.
- The Phase 1 ten-case live accuracy check remains open.

### 2026-11-23 — Phase 4 evaluation suite

- Added deterministic DeepEval scoring to the existing ten-case corpus. It checks verdicts against hand labels and requires an empty result for opinions. Scoring uses no judge model. Source and retry assertions remain in the live harness.
- Verified five scoring scenarios and the existing termination tests. The default suite passed 22 tests and skipped 10 opt-in live cases. The live opinion case passed separately through Groq and DeepEval.
- A full live accuracy pass remains open under Phase 1. The Moon landing has no cached evidence, and the remaining Tavily evidence allowance is below the search threshold. No extension work started.

### 2026-11-23 — Live accuracy gate passed

- Raised the lifetime evidence cap to the approved 12,000 tokens. Measured all six cached verdict cases at 1,925 tokens before the rerun. Preserved the existing usage ledger.
- All ten live cases and five DeepEval scoring checks passed, including the Moon landing with a grounded source. The rerun admitted 2,969 tokens and reserved three Tavily searches. Final ledger totals were 11,962 tokens and 12 November search reservations.
- Phase 1's live gate is complete. Phase 5 can begin.

### 2026-11-23 — Web checker and extension badge theme

- Built the single-page React and TypeScript checker with shadcn/ui primitives, Lenis, one ScrollTrigger reveal, and a cream and ink Vanta Globe. Applied Apple Design feedback and disclosure guidance plus UI UX Pro Max focus and reduced-motion guidance.
- Used UnifrakturMaguntia for the hero title under the SIL Open Font License because a free commercial Purgatory license could not be verified. Kept DM Sans and IBM Plex Mono for the interface. Inspected Aceternity and Skiper registry items and the Uiverse catalog. None shipped.
- Added public link resolution to complement pasted text. Verified local browser submit and empty result through live Groq, unsupported-link feedback, and successful live public X text resolution. LinkedIn metadata parsing and truncation are covered with fixtures.
- Created the reusable extension badge and panel with the shared palette. There was no existing Phase 5 extension shell. Manifest, content-script injection, worker integration and feed validation remain open.

### 2026-11-23 — Web typography and evaluation examples

- Identified the requested Purgatory as Burntilldead’s paid blackletter family with a webfont license. Switched the web hero to the free Pirata One and used Spectral for the web interface and body.
- Replaced the section-wide reveal with scroll-linked fade and rise for each of the four process steps. Added Test cases and Read the evidence sections and a flat bordered platform selector.
- Included all ten live evaluation posts verbatim. Nine carry factual assertions and the tenth is the opinion control. Verified corpus parity, production build, staggered opacity and position in the browser, and Apollo 11 loading and focusing the checker.

### 2026-11-23 — Horror title and checker refinements

- Rendered Eater, Butcherman and MedievalSharp on the ClaimMesh title. Chose Eater for its thorned serifs and legible horror-poster lettering. Spectral remains the UI face.
- Moved the ten evaluation inputs to a picker inside the checker, gave the evidence guide icon-led panels, added the Pranav Patil credit, and used the aperture geometry for the favicon.
- Verified the production build, ten dropdown entries, selection and focus, and the rotating aperture and moving progress bar during a real request. The opinion case replaced loading with an empty verdict.

### 2026-11-23 — Claim trace hero and verdict styling

- Replaced the globe with a CSS scan tracing Post to Claim to Evidence. Removed Vanta, Three.js and Eater. The exact Purgatory webfont is pending a licensed copy. Spectral is used temporarily.
- Removed the aperture favicon background and adapted the VengeanceUI pricing-card styling for the three evidence verdicts, with shorter guide copy. Retained the Uiverse loader's original blue colors and animation timings with its MIT credit.
- Production build passed. The browser showed all three evidence cards, the animated hero without a canvas, and the supplied loader during a live opinion check.

### 2026-11-23 — Evidence card colors and hero annotation

- Updated the evidence guide to match the supplied pricing-card reference with a green Verified card, neutral Unverified card and red False card in that order. Tightened the platform selector, installed Qwigley for the hero title and replaced the three-node diagram with an animated Moon-landing excerpt.
- Capped the loader fill at 88% while letting its stripes keep moving until the response. Production build passed. Browser checks confirmed the card order, tint, font, dropdown width and the loader transition during a live opinion check.

### 2026-11-23 — Unframed hero and original loader

- Removed the hero paper frame. The open typographic animation enlarges and underlines the year in the Moon-landing excerpt and reveals a short caption. Kept Qwigley.
- Restored the original six-second fill and one-second stripe loops. Verified the production build and observed the loader give way to a live result.

### 2026-11-23 — Case folder hero

- Reviewed the VengeanceUI folder-preview registry item and built a compact ClaimMesh adaptation with CSS. Hover and activation fan out three monochrome emoji slips and reveal the celebration. Escape closes it.
- Production build passed. Verified the open composition and keyboard controls in the local browser.

### 2026-11-23 — Illustrated avatar reveal

- Replaced the emoji slips with the five original VengeanceUI avatar illustrations from the Ravi reference. Kept their colors and arrangement and included the repository license with the assets. Production build passed and all five rendered in the open folder in the browser.

### 2026-11-23 — Embedded demo and loading messages

- Embedded the existing brag MP4 and poster directly after How it works. The player starts only on user action, plays once, and pauses when it scrolls fully out of view or the tab becomes hidden.
- Added the ten requested rotating messages to the Verdict loading state, with one message every 2.4 seconds. The rotation begins anew on each check.
- Production build passed. Confirmed that the built media matches the brag exports byte for byte. In the local browser, playback paused offscreen and stayed paused on return. A live opinion check displayed the first loading message and replaced it with the result.

### 2026-11-23 — Restrained coral accents

- Added coral to the Check claims outline and light fill, selected input underline and header aperture. The cream and ink palette covers the rest of the interface. Production build passed.
- Reverted the coral accents and restored the prior cream-and-ink controls.

### 2026-11-23 — DDGS primary search and backend delivery checks

- Diagnosed DuckDuckGo returning an HTTP 202 bot challenge with no result markup. Literal, shorter and Groq-rephrased queries for Apollo 11 and Tokyo 1964 all failed on that backend. Longer 2 s and 4 s waits did not help. Brave, Mojeek and several explicitly probed engines also returned no results. The installed DDGS disables Bing and falls back to auto for that name, explaining intermittent results from the Bing probe.
- Put cached DDGS evidence and explicit DDGS auto search first, then retry alternate wording and the DuckDuckGo engine within a bounded attempt count. Tavily cache and REST remain secondary under the existing caps. The preliminary run passed 8 of 10, with Venus and Apollo 11 failing. The final run passed all 10 live cases in about 4 minutes. November Tavily reservations stayed at 12, and the evidence ledger finished at 11,994 tokens.
- Verified live Gemini fallback with a real Groq 404 from a deliberately invalid model. Early Gemini calls returned 503 or 504. Bounded structured JSON output through Gemini 3.1 Flash-Lite returned the expected Canberra extraction. Credentials are in the ignored backend environment file.
- Added a backend Dockerfile and context exclusions. Local docker build was blocked because Docker Desktop's Linux daemon was unavailable after startup and WSL was absent. The push/PR workflow YAML parsed, and its local pytest command passed 30 tests with 10 live opt-ins skipped, including execution of the retry-cap tests. GitHub execution is unverified because this workspace lacks a Git checkout.

### 2026-11-23 — Docker build and GitHub Actions follow-up

- Docker Desktop's Linux engine built `claimmesh-backend:local-check` successfully (exit 0, linux/amd64, image ID prefix `4a6cb83ec239`). Docker reported 1.11 GB disk usage (1,109,754,258 bytes in image inspection) and 230 MB content size. The build finished without errors. Pip warned about installing as root during the build. A non-root container started successfully and returned HTTP 200 from `/openapi.json`, which exposed `POST /check`.
- GitHub Actions is blocked. This workspace has no Git checkout, branch, or configured remote. Asked for the repository URL or checkout path. No push, PR, or GitHub run ID is available.
- Marked Phase 1 complete in `tasks.md`. Extractor, Verifier, and loop-termination were already checked. Updated the end-to-end item to record the verified DDGS-primary result of 10/10 with zero new Tavily requests.

### 2026-11-23 — First GitHub push and hosted CI

- Initialized Git and pushed `main` to `vrbeirer/ClaimMesh`. The ignored local environment file and caches were excluded.
- GitHub Actions completed successfully on the initial commit `751a27a`. The hosted `pytest` job installed the backend requirements and passed `python -m pytest -q`, which includes the two-retry loop-termination regression test. [Backend tests run 45221254321](https://github.com/vrbeirer/ClaimMesh/actions/runs/45221254321)
