# ClaimMesh — Start Here (read this first, then the rest in this order)

You're building ClaimMesh: a Chrome extension (Manifest V3) + FastAPI/LangGraph backend that fact-checks claims in LinkedIn/Twitter posts using a 4-agent pipeline (Extractor → Research → Verifier → Critic) before the user reshares them.

Read the docs in this folder in this order before writing code:
1. `prd.md` — what you're building and why, scope boundaries, success criteria.
2. `architecture.md` — the fixed tech stack, repo layout, data contracts, the non-negotiable loop-termination rule.
3. `rules.md` — hard engineering rules. Read this carefully, especially the skills rule and the loop-safety rule.
4. `SKILLS.md` — which agent skills to try, how to verify they actually work in Codex CLI before relying on them, and what to do if one doesn't install (drop it cleanly, don't leave partial references).
5. `design.md` — UI/UX requirements for the badge + panel, and how to pick the right frontend skill from the candidates.
6. `tasks.md` — the build order. Follow this phase by phase. Don't build the extension before the backend pipeline works in isolation.
7. `security.md` — security baseline, scaled appropriately for this project's size.
8. `memory.md` — a running log you should update as you work, so progress and decisions survive across sessions.

## The one rule that overrides convenience
If a skill, a library, or a piece of this stack doesn't actually work in this environment, don't fake it or route around it silently. Stop, say what didn't work and why, and either propose the closest working alternative or ask before proceeding. This applies especially to the skills listed in `SKILLS.md` — a broken or half-installed skill reference left in the project is worse than no skill at all.

## Budget reminder
This is a $0-to-near-$0 project. Groq free tier, Gemini free tier, Tavily's 12,000-token lifetime evidence budget (protected by the ChromaDB cache + duckduckgo fallback), Render/Railway free tier. No paid APIs, no Ollama, no local model hosting. If you hit a wall that genuinely requires paying for something, flag it — don't silently find a workaround that compromises the architecture.

Start with Phase 0 in `tasks.md`.
