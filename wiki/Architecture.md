# Architecture

## Folders

| Path | Purpose |
|---|---|
| `references/` | Source of truth (books, PDFs, markdown, company docs). Read-only for Claude, git-ignored. |
| `topics/` | One note per concept: summary, citations, open questions. |
| `labs/` | `labs/<slug>/README.md` with goal, steps and expected result, plus starter files; `labs/TUTORIAL.md` is the shared tutorial. |
| `problems/` | One JSON per problem. Server-side only: never copied into `site/`. |
| `logs/` | `progress.md` dashboard, `routing.md` decision table, `sessions/<date>.md` journal, `events.jsonl` machine log. Git-ignored. |
| `site/` | Generated website. |
| `tools/` | `build_site.py`, `serve.py`, `check_problems.py`. |
| `.claude/` | Agents, slash commands and the Stop hook configuration. |

## Components

**build_site.py** reads topics, labs, `logs/progress.md`, `logs/routing.md`, `logs/events.jsonl` and `problems/*.json` and writes static HTML plus one CSS and one JS file. Problem data is copied through a whitelist (id, number, title, difficulty, concepts, tags, statement, hints, and each part's id, label, type, options); answers, solutions and examples are never copied.

**serve.py** is a small `ThreadingHTTPServer` bound to `127.0.0.1`. It serves `site/` and a JSON API:

| Endpoint | Purpose |
|---|---|
| `POST /api/log` | Record page views, tutorial and lab events, reflections, hints |
| `POST /api/judge` | Judge a submission; on success also returns the solution |
| `POST /api/giveup` | Reveal the solution (needs at least one attempt) |
| `GET /api/solution?id=` | Returns the solution only if the problem is solved or revealed (403 otherwise) |
| `GET /api/events`, `GET /api/ping` | Activity feed and logging badge |

Every recorded event is appended to `logs/events.jsonl`, summarised in the day's session file, reflected in `logs/progress.md` and followed by a site rebuild.

**check_problems.py** validates every problem file (schema, difficulty, concept slugs, part types and answers, solution text, at least one example with all fields, https URLs, referenced files). Details in [Problems and judging](Problems-and-Judging).

## Data flow for one submission

1. The browser posts the answers for a problem to `/api/judge`.
2. The server loads `problems/<id>.json`, judges each part, appends `problem_submitted` (and `problem_accepted` when all parts pass) to the event log.
3. The concept's mastery, status, last-studied date and next-review date are recomputed in `logs/progress.md`.
4. The site is rebuilt so statuses and the home page stay current. If all parts passed, the response includes the rendered solution and examples.
