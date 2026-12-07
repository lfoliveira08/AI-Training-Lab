# Agents and routing

`CLAUDE.md` tells the main Claude Code session to act as an orchestrator: classify each request by **complexity** and **type**, state the routing in one line, then delegate to a specialist agent pinned to a model.

| Signal | Agent | Model |
|---|---|---|
| Lookup, definition, glossary, "where in the references is X", short summaries, formatting notes | `tutor-quick` | haiku |
| Normal explanation, worked example, comparing two ideas, chapter summary | `tutor-core` | sonnet |
| Hard theory, math or proofs, architecture or security reasoning, cross-source synthesis, contradictions, debugging a failed lab, exam-level questions | `tutor-deep` | opus |
| Hands-on exercise design and verification | `lab-builder` | sonnet |
| Practice problems, spaced review | `problem-setter` | sonnet |
| Bulk reading of large PDFs and books | `reference-scout` | haiku |

Agent definitions live in `.claude/agents/*.md`; the `model:` field in each file's frontmatter is what pins the model.

## Escalation

- An agent that is not confident, finds a contradiction, or hits the limit of its tier replies `ESCALATE`. The orchestrator re-runs the request one tier up, or goes straight to `tutor-deep` for proofs, security synthesis or cross-source reasoning.
- "I still don't get it" from the learner also escalates.
- A "deep" request that is really a lookup is routed down. When unsure between two tiers, the cheaper one is chosen and escalated on failure.
- Every decision, including escalations, is a row in `logs/routing.md`.

## Rules every agent follows

1. Ground in `references/` first and cite file plus page or section. Nothing relevant? Say so and label the answer "general knowledge, not from your references".
2. Never fabricate citations.
3. Teach rather than only answer: explain, check understanding, then a lab; end study turns with one question or mini-exercise.

## Slash commands

| Command | What it does |
|---|---|
| `/ingest` | Convert and index new files in `references/` |
| `/study <concept>` | Route, explain, write `topics/<slug>.md`, log |
| `/lab <concept>` | Build a lab with `lab-builder` |
| `/quiz [concept]` | Write problems with `problem-setter` for the named concept or whatever is due |
| `/progress` | Summarise status, weak spots, due reviews and next actions |

## Tools per agent

`problem-setter` has Read, Grep, Glob, Write, Edit, Bash, WebSearch and WebFetch. Its instructions restrict Bash to `python tools/check_problems.py`; that is an instruction, not a technical limit. Other agents' tool lists are in their frontmatter.
