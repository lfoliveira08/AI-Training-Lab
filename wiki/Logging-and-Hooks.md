# Logging and hooks

Logging is not optional in this project. There are two layers: Claude logs what it does, and the website logs what you do.

## What Claude logs (after every study interaction)

| File | Content |
|---|---|
| `logs/routing.md` | One row per request: date, concept, type, complexity, agent (model), escalated?, note |
| `logs/sessions/<date>.md` | Daily journal: what was covered, sources used, struggles, outcome |
| `logs/progress.md` | Dashboard: one row per concept (status, mastery 0-5, last studied, next review, next step) and a labs table |
| `topics/<slug>.md` | Created or updated when a concept was explained |

Subagents do not write to `logs/` (except `reference-scout`, per its own instructions). The orchestrating session owns these files.

## What the website logs (while `python tools/serve.py` runs)

`page_viewed`, `tutorial_completed`, `lab_started`, `lab_step_done`, `lab_step_undone`, `lab_completed`, `reflection`, `problem_hint`, `problem_submitted`, `problem_accepted`, `problem_gave` (give up).

Each event goes to `logs/events.jsonl` (append-only), to the day's session file under "Web activity" (except page views), and to `logs/progress.md` (lab status; a concept moves from `learning` to `practiced` when its lab is completed or its mastery reaches 3). Do not duplicate these entries by hand.

## The Stop hooks

`.claude/settings.json` registers two commands that run when a Claude Code turn ends:

1. `.claude/hooks/check_logging.py`
   - Looks at the newest modification time among `topics/`, `labs/`, `problems/` and `references/INDEX.md`.
   - If `logs/routing.md`, `logs/progress.md` or today's session file is older, it blocks the stop once and lists the stale logs.
   - It also runs `tools/check_problems.py` and blocks if any problem file is invalid.
   - A `stop_hook_active` guard means it blocks at most once per stop, so it cannot loop.
2. `tools/build_site.py` rebuilds the website.

If `logs/` does not exist the logging check does nothing, so a fresh clone is not blocked. Create it with `Copy-Item -Recurse templates\logs logs` to turn the check on.

## Reading the logs

- "What did I do today?" Read `logs/sessions/<date>.md`.
- "Which model handled this, and why?" Read `logs/routing.md`.
- "What did the learner tick or answer on the site?" Read `logs/events.jsonl` first; Claude should do the same before asking you.
