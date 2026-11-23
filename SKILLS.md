# ClaimMesh — Skills to check and use

Codex CLI is the environment. Before relying on any skill below, verify it actually installs and is usable here. If it isn't, drop it cleanly — no partial folders, no broken references anywhere in the project.

## How to verify a skill before using it
1. Try its documented Codex install path (most of these ship a `.agents/` or `.codex/` folder, or an `npx`/install script with a Codex target — check each repo's README for the exact command).
2. Confirm the skill's command actually responds in this session (e.g. `$impeccable init`, `/office-hours`, whatever the skill's own invocation is).
3. If install fails, times out, or the skill has no real Codex support (instruction-only or unsupported), skip it. Note in your summary which ones you tried and which ones you dropped, and why.
4. Do not leave empty or partial skill directories in the project folder either way — only commit what's actually working and in use.

## Candidate 1: gstack
Repo: https://github.com/garrytan/gstack
What it is: a broad engineering-workflow skill pack (PRD review, eng review, QA, security audit, release/ship flow) — not frontend-specific. It has an experimental Codex CLI install tier (`./setup --host codex`).
How to use it here if it installs: it's optional overhead for this project, not core. If it installs cleanly and you find `/plan-eng-review`, `/review`, or `/cso` (security audit) genuinely useful for this build, feel free to use those specific pieces. Don't feel obligated to run the whole gstack sprint workflow (`/office-hours` → `/plan-ceo-review` → etc.) for a single-developer portfolio project — that's overkill here. If it doesn't install cleanly on Codex (it's marked experimental there), skip it entirely rather than fighting it.

## Candidate 2: impeccable
Repo: https://github.com/pbakaus/impeccable
What it is: a design-quality skill (slop detection, UI critique/audit, polish passes) with explicit, first-class Codex CLI support (ships a `.agents/` folder, invoked as `$impeccable init` then commands like `$impeccable critique`, `$impeccable polish`, `$impeccable harden` on Codex).
How to use it here if it installs: this is a strong candidate for the badge/panel UI work. Install it (`npx impeccable install`), run its init, and use `critique` / `polish` / `harden` passes on the badge and panel components once they exist. This one is likely your best bet for the frontend work given it has confirmed Codex support — but still check it actually targets general web components well, not just full pages, before leaning on it heavily.

## Candidates 3–6: check before using
- https://github.com/dickwu/apple-design-skill
- https://github.com/Leonxlnx/taste-skill
- https://github.com/emilkowalski/skills
- https://github.com/nextlevelbuilder/ui-ux-pro-max-skill

These weren't individually verified before this doc was written. For each:
1. Check the README for a Codex CLI install path. If there's none (Claude-Code-only, Cursor-only, etc.), skip it.
2. If it installs, judge fit against `design.md`'s UI requirements — a small injected badge/panel, not a full app or native UI.
3. apple-design-skill in particular: check whether it's scoped to native Apple HIG (iOS/macOS) design, which would be the wrong fit for a Chrome extension, or whether it also covers general web/UI polish.

## Final rule
Use the minimum set of skills that are (a) actually verified working in Codex and (b) genuinely useful for this specific project. More skills installed isn't better — a clean build with one well-used skill beats a project folder cluttered with half-working skill references.
