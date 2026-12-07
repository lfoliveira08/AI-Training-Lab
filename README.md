# AI Training Lab

**A study environment that runs inside Claude Code.** You drop real source material (books, PDFs, company docs) into a folder. Claude reads it, routes each request to the cheapest model that can handle it, writes notes and labs with citations back to your sources, and a local website lets you practice LeetCode-style, with instant judging, explanations and verified real-world examples. Everything you do is logged automatically.

![Home page: concepts, review schedule, activity and routing](docs/screenshots/home.png)

## What you get

| | |
|---|---|
| **Model routing** | Every request is classified and sent to a specialist agent pinned to a model: haiku for lookups and bulk reading, sonnet for normal explanations, labs and problems, opus for hard reasoning. Escalation rules re-run a request one tier up when an agent is unsure. Each decision is logged. |
| **Any LLM vendor** | `tools/router.py` runs the same routing, grounding, escalation and logging against Anthropic, OpenAI or Gemini (or a mix) from one config file, without Claude Code. See [Multi-provider router](wiki/Multi-Provider-Router.md). |
| **Grounded in your sources** | Answers cite `references/<file>` and a page or section. If nothing relevant exists, the answer says so and labels itself "general knowledge". |
| **One website, one page per concept** | A home page, a training page per concept (note, lab, reflection box, activity), a lab page behind a short tutorial, and a problems page. Everything is generated from your notes and logs. |
| **LeetCode-style problems** | Numbered problems with Easy/Medium/Hard, hints, multi-part answers and instant judging on a local server. Answers are never shipped to the browser: the solution, the explanation of *why* and the real-world examples unlock only after you solve the problem (or give up after an attempt). |
| **Verified real-world examples** | Every problem cites real sources. A source is fetched and recorded with "States" and "Does not state" lists before any problem may cite it. |
| **Automatic mastery and review** | Mastery is computed from solved problems (Easy 1, Medium 2, Hard 3 points). The next review date follows a spaced schedule and the home page lists what is due. |
| **Automatic logging** | Hooks check at the end of every turn that the routing log, session journal and progress dashboard are up to date, and rebuild the site. The website logs every click that matters. |

## Screenshots

| | |
|---|---|
| ![Problems list](docs/screenshots/problems.png) **Problems.** Status, difficulty, acceptance, filters. | ![A problem](docs/screenshots/problem.png) **A problem.** Description, hints, locked solution, per-part judging. |
| ![Solution](docs/screenshots/solution.png) **Earned solution.** The why, common mistakes, takeaway and cited real-world examples. | ![Concept page](docs/screenshots/concept.png) **Concept page.** Note, lab status, linked problems, reflection, activity. |

![Tutorial shown before each lab](docs/screenshots/tutorial-gate.png)

Every lab opens behind a six-step tutorial on how the system works.

## Quick start

You need Python 3 (developed and tested on 3.11) and [Claude Code](https://claude.com/claude-code). No third-party Python packages.

```powershell
git clone https://github.com/lfoliveira08/AI-Training-Lab.git
cd AI-Training-Lab

# your private working folders (git-ignored, never published)
mkdir references\books, references\pdfs, references\markdown, references\company-docs
Copy-Item -Recurse templates\logs logs

claude        # open the project in Claude Code
```

1. Put books, PDFs and docs in `references/`, then run **`/ingest`** to index them.
2. **`/study <concept>`** explains a concept (routed to the right model, logged, saved as `topics/<slug>.md`).
3. **`/lab <concept>`** builds a hands-on lab. **`/quiz [concept]`** writes practice problems. **`/progress`** shows what is weak or due.
4. Start the website and practice:

```powershell
python tools/serve.py
```

Open <http://127.0.0.1:8765>. The badge in the top-right corner says `logging: on` while the server runs. `python tools/build_site.py` rebuilds the pages by hand (a Stop hook also does it after every Claude turn).

## How routing works

| Request | Agent | Model |
|---|---|---|
| Lookup, definition, "where is X in the references", formatting, logging | `tutor-quick` | haiku |
| Normal explanation, worked example, comparison, chapter summary | `tutor-core` | sonnet |
| Hard theory, proofs, security reasoning, cross-source synthesis, debugging a failed lab | `tutor-deep` | opus |
| Hands-on exercise design and verification | `lab-builder` | sonnet |
| Practice problems and spaced review | `problem-setter` | sonnet |
| Bulk reading of big PDFs and books | `reference-scout` | haiku |

When unsure between two tiers the cheaper one is chosen and escalated on failure. Details: [Agents and routing](wiki/Agents-and-Routing.md).

## Repository layout

```
CLAUDE.md          orchestration rules, routing table, logging rules (read by Claude Code)
.claude/agents/    model-pinned specialist agents
.claude/commands/  /study /lab /quiz /ingest /progress
.claude/hooks/     Stop hook that blocks a turn if logs are stale or problems are invalid
tools/             build_site.py (generator), serve.py (local server + judge), check_problems.py,
                   router.py (provider-agnostic router), test_router.py
router.config.json tiers and models per provider profile
topics/            one note per concept, with citations
labs/              hands-on labs and the shared tutorial (TUTORIAL.md)
problems/          one JSON per problem: statement, answers, explanation, real examples
templates/logs/    starter progress and routing logs
docs/screenshots/  images used by this README
references/        YOUR sources (git-ignored)
logs/              YOUR progress, routing and session journal (git-ignored)
site/              generated website (git-ignored)
```

## About the included content

The repository ships with working example material so you can try everything straight away: four concepts (Modbus TCP basics, Modbus defense in depth, the Purdue model, and Italian foundations), one lab, and 18 problems.

- `references/` is **not** included. Problems and topic notes cite files in it. Without that folder the checker skips source-file existence checks, and the citations stay readable as text but will not resolve to local files. Add your own sources to study your own subjects.
- The Italian problems were written from public-domain FSI course material and condensed notes. The PDFs are not included.

## Safety and privacy

- The server listens on `127.0.0.1` only and checks the Host and Origin headers; requests must be JSON and are size-capped.
- Problem answers and solutions are never written into `site/`. They stay on the server.
- `logs/` and `references/` stay on your machine.
- The Modbus and OT material is defensive study content. Labs run against a simulator on your own computer.

## Documentation

The full guide is in [`wiki/`](wiki/Home.md): [Getting started](wiki/Getting-Started.md), [Architecture](wiki/Architecture.md), [Agents and routing](wiki/Agents-and-Routing.md), [Multi-provider router](wiki/Multi-Provider-Router.md), [Logging and hooks](wiki/Logging-and-Hooks.md), [Problems and judging](wiki/Problems-and-Judging.md), [Mastery and review](wiki/Mastery-and-Review.md), [Adding your own content](wiki/Adding-Your-Own-Content.md), [Security notes](wiki/Security-Notes.md) and [FAQ](wiki/FAQ.md). The same pages can be published as the GitHub wiki.

## License

See [LICENSE](LICENSE).
