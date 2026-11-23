# ClaimMesh — Rules for Codex

Read this before writing any code. These are not suggestions.

## 1. Skills
- Only use a skill if you've actually verified it installs/works in this environment. If a skill from `SKILLS.md` fails to install or clone, **do not** add a stub, placeholder, or partial folder for it in the project. Skip it, and say so plainly in your output (e.g. "skipped X, could not verify install — here's why").
- Never fabricate that a skill ran or was applied if it wasn't.
- For the frontend/design skills, you don't need all of them. Pick the single best fit for a Chrome extension badge/panel UI (small, inline, needs to look clean and modern inside someone else's page — LinkedIn/Twitter's DOM). Explain your pick in one or two lines in your output.

## 2. Tech stack is fixed
- Don't swap LangGraph for a hand-rolled state machine, don't swap ChromaDB for another vector store, don't swap Tavily/duckduckgo for another search provider, without flagging it first and getting explicit confirmation. If something in `architecture.md` turns out to be broken or deprecated, stop and report it — don't silently substitute.

## 3. Budget discipline
- Every external call that costs tokens or quota (Tavily, Groq, Gemini) must be loggable/countable. Don't write code that could silently burn through the 12,000-token Tavily lifetime evidence budget with no visibility.
- Cache before search. Always check ChromaDB before hitting Tavily.
- No paid services, no Ollama, no local model hosting. Cloud free-tier APIs only.

## 4. Loop safety
- The Critic→Research retry loop has a hard cap of 2 retries. This must be enforced in the graph's conditional edge logic, not just "hoped for" via prompting. Write a test that proves this (feed it an adversarial claim that would keep failing verification, confirm it terminates at `unverified` after exactly 2 retries, not more).

## 5. Structured output everywhere
- Every agent (Extractor, Research, Verifier, Critic) must return validated Pydantic output via Instructor. No agent is allowed to return raw unstructured text that then gets parsed downstream with string matching or regex.

## 6. Code style
- Simple, readable, step-by-step code. This is a portfolio/learning project — prioritize clarity over cleverness. Avoid deep abstraction layers, avoid overengineering a plugin system for 4 fixed agents.
- Comment the non-obvious parts (why the retry cap is enforced where it is, why ChromaDB sits where it does), not the obvious parts.
- Keep functions short. If a node function is doing LLM call + parsing + retry logic + logging all inline and it's getting long, split it.

## 7. Security baseline (see `security.md` for the full list, this is the summary)
- Never commit API keys. `.env` is gitignored, `.env.example` has placeholder values only.
- Validate/sanitize any text coming from the DOM before sending it to the backend or into a prompt.
- CORS on the FastAPI backend should be scoped to the extension's origin, not wide open `*`, once you know the extension ID.

## 8. Don't scope-creep
- Stick to what's in `prd.md`'s "in scope" list. If you think of a good feature that's in the "out of scope" list, mention it as a future idea, don't build it.

## 9. Testing before calling anything "done"
- Don't mark a task complete in `tasks.md` until the relevant test actually passes locally (pipeline test, loop termination test, or DeepEval case).
- Test the pipeline end-to-end with text input (no browser involved) before touching the extension. Debugging the agent loop through a live Chrome extension is slow and painful — get the backend right in isolation first.

## 10. Be honest about state
- If something doesn't work, isn't finished, or you had to cut a corner due to the free-tier constraints, say so clearly in your summary. Don't paper over gaps.
