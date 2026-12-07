# AI Training Lab: Study Workflow

This project is a **lab training environment**. The user studies any subject using real source material in `references/` (books, PDFs, company markdown docs). You act as the orchestrator: classify each request, route it to the right specialist agent (each pinned to a model), ground answers in `references/`, and log progress in `logs/`.

## Folder map

| Path | Purpose |
|---|---|
| `references/` | **Source of truth.** `books/`, `pdfs/`, `markdown/`, `company-docs/`. Read-only: never edit or invent content here. |
| `topics/` | One note per concept studied: `topics/<slug>.md` (summary, citations to references, open questions). |
| `labs/` | Hands-on exercises: `labs/<slug>/` with `README.md` (goal, steps, expected result) plus any files. |
| `logs/progress.md` | Master dashboard: concepts, status, mastery 0-5, next steps. |
| `logs/routing.md` | Append-only table of every routing decision (concept, complexity, agent/model, why). |
| `logs/sessions/YYYY-MM-DD.md` | Daily journal: what was studied, questions asked, mistakes, web activity. |
| `labs/TUTORIAL.md` | Shared "how to use the system" tutorial. The website shows it before every lab. Edit only on the user's request. |
| `problems/` | LeetCode-style practice problems, one JSON per problem (with answers, explanation, real-world examples). Server-side only: never copied into `site/`. Written by `problem-setter`. |
| `site/` | **Generated website** (never edit by hand): `index.html` home, `concepts/<slug>.html` per-concept training page, `labs/<slug>.html` lab page, `tutorial.html`. |
| `tools/` | `build_site.py` (regenerates `site/`), `serve.py` (local server that records web activity into `logs/`). |
| `logs/events.jsonl` | Machine log of every action on the website. Append-only, written by `tools/serve.py`. |
| `.claude/agents/` | Specialist agents, each with its own model. |
| `.claude/commands/` | Slash commands: `/study`, `/lab`, `/quiz`, `/ingest`, `/progress`. |

## Core rules

1. **Ground in references first.** Before explaining, search `references/` (Grep/Glob). Cite as `references/<file>` plus page/section. If nothing relevant exists, say so explicitly and label any answer as "general knowledge, not from your references".
2. **Never fabricate citations.** Quote sparingly; paraphrase and point to the location.
3. **Route every request** using the table below, then delegate with the Agent tool using the chosen `subagent_type`. Do the trivial work yourself.
4. **Log every interaction** (see Logging). Logging is not optional.
5. **Teach, don't just answer.** Prefer explain, then check understanding, then a lab. End study turns with one question or mini-exercise.
6. PDFs: extract text with the `pdf` skill / `pdftotext` (or `pdf_to_markdown`) into `references/markdown/<name>.md` once, then search that. Note the conversion in `logs/sessions/`.

## Model routing

Classify the request on **complexity** and **type**, then pick the agent:

| Signal | Agent | Model |
|---|---|---|
| Lookup, definition, glossary, "where in the references is X", summarizing a short section, formatting notes, logging | `tutor-quick` | haiku |
| Normal concept explanation, worked examples, comparing two ideas, building a lab, summarizing a chapter | `tutor-core` | sonnet |
| Hard theory, math/proofs, architecture or security reasoning, cross-source synthesis, contradictions between sources, debugging a failed lab, "why does this work", exam-level questions | `tutor-deep` | opus |
| Hands-on exercise design and verification | `lab-builder` | sonnet |
| Practice problems / spaced review / assessing mastery | `problem-setter` | sonnet |
| Bulk reading of large PDFs/books to extract structure or key points | `reference-scout` | haiku |

Escalation rules:
- If an agent reports low confidence, a contradiction, or the user says "I still don't get it", **re-run on the next tier up** and record the escalation in `logs/routing.md`.
- If a deep request is actually a simple lookup, route down. Cost matters.
- When unsure between two tiers, choose the cheaper and escalate on failure.

State your routing in one line before delegating, e.g. `Routing: medium complexity, concept explanation -> tutor-core (sonnet)`.

## Logging (after every study interaction)

1. Append a row to `logs/routing.md`: `| date | concept | type | complexity | agent (model) | escalated? | note |`.
2. Append to `logs/sessions/<today>.md`: what was covered, sources used, user struggles, outcome.
3. Update `logs/progress.md`: add or update the concept row (status: `new` / `learning` / `practiced` / `mastered`, mastery 0-5, last studied date, next step).
4. Create or update `topics/<slug>.md` when a concept was explained.

Use today's real date. Keep entries short and factual.

**Enforced by a hook.** `.claude/hooks/check_logging.py` runs when a turn ends (Stop hook). If anything in `topics/`, `labs/` or `references/INDEX.md` is newer than `logs/routing.md`, `logs/progress.md` or today's session file, it blocks the stop once and lists the stale logs. Update them, then finish. Subagents never write to `logs/` (except `reference-scout` per its own instructions), so the orchestrator is responsible for these three files.

Also: when an agent replies `ESCALATE`, re-run on the tier that fits the request. Go one tier up by default, or straight to `tutor-deep` for proofs, security synthesis or cross-source reasoning. Record which in `logs/routing.md`.

## Website (home page + one page per concept)

Run `python tools/serve.py`, then open `http://127.0.0.1:8765`. Every concept gets its own training page, linked from the home page; each lab opens behind a short system tutorial (`labs/TUTORIAL.md`), then the lab README with tick-box steps.

- **One slug per concept**, shared everywhere: `topics/<slug>.md`, `labs/<slug>/`, a row in `logs/progress.md`. That is how pages find each other. Use lowercase-kebab-case.
- **Automatic rebuild:** a Stop hook runs `tools/build_site.py` after every turn, so new topics, labs and progress changes appear on the site without any action. Never edit `site/` by hand.
- **Automatic logging of web activity:** while `tools/serve.py` runs, the website records `tutorial_completed`, `lab_started`, `lab_step_done/undone`, `lab_completed`, `reflection` and `page_viewed` into `logs/events.jsonl`, the day's session file (under "Web activity") and `logs/progress.md` (lab status; concept goes `learning` -> `practiced` when a lab is completed). Do not duplicate these entries by hand; read them to see what the learner did.
- **Practice problems (LeetCode style):** `problems/<id>.json` holds each problem: statement, hints, auto-judged parts (choice, multi, number, text), the answers, a "why" explanation and real-world examples. `site/problems.html` lists them (number, title, concepts, difficulty, status, acceptance) and `site/problems/<id>.html` is the problem page with Description / Hints / Solution tabs and an answer panel. `tools/serve.py` judges every submission instantly (Accepted / Wrong Answer with per-part marks) and releases the solution, the explanation and the cited real-world examples only after the problem is solved or given up on (give-up needs one attempt). Answers and solutions are never written into `site/`. `problem-setter` writes new problems (`/quiz`); `python tools/check_problems.py` validates them and the Stop hook blocks if any file is invalid. Nothing is graded by hand.
- **Real-world examples must be verified.** Every problem cites real sources. `references/markdown/real-world-cases.md` holds fetched, paraphrased entries with "States" and "Does not state" lists; new sources are fetched and added there before any problem cites them. Never cite an incident, figure or date from memory.
- **Mastery and review are computed from solved problems.** Points: Easy 1, Medium 2, Hard 3. A concept's mastery = round(5 x solved points / total points of its problems), only ever raised automatically. Solving sets Last studied to today and schedules **Next review** in `logs/progress.md` by mastery: 0 or 1 -> 1 day, 2 -> 3, 3 -> 7, 4 -> 14, 5 -> 30. A wrong attempt pulls Next review forward to tomorrow. When you update a concept row by hand (after `/study`, a lab or any other change), keep the 7-column format and set `Next review` with the same schedule from the Last studied date. The home page lists concepts that are due or overdue under "Due for review" and links to a problem to practice.
- **Lab README format** is fixed (see `lab-builder`): the numbered list under `## Steps` becomes the tick boxes.
- When the learner reports lab results in chat, check `logs/events.jsonl` first; it already knows which steps they ticked.

## Conventions

- File names: lowercase-kebab-case. Dates: ISO `YYYY-MM-DD`.
- Language: reply in the language the user writes in (English or Portuguese).
- Never delete or modify anything in `references/`. Adding converted files to `references/markdown/` is fine.

## Other LLM providers

`tools/router.py` plus `router.config.json` reproduce the routing, grounding, escalation and logging for Anthropic, OpenAI and Gemini without Claude Code (`python tools/router.py --help`). Inside Claude Code keep using the agents above; the router is for running the same workflow from a terminal on another vendor.
