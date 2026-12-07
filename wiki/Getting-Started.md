# Getting started

## Requirements

- Python 3 (developed and tested on 3.11). The tools use only the standard library.
- [Claude Code](https://claude.com/claude-code), to run the study commands and agents.

## Set up

```powershell
git clone https://github.com/lfoliveira08/AI-Training-Lab.git
cd AI-Training-Lab
mkdir references\books, references\pdfs, references\markdown, references\company-docs
Copy-Item -Recurse templates\logs logs
```

`references/` and `logs/` are git-ignored on purpose: they hold your private material and progress.

## First session

1. Copy a book, PDF or markdown file into `references/`.
2. In Claude Code, run `/ingest`. PDFs are converted to markdown once, and `references/INDEX.md` lists every source.
3. Run `/study <concept>`. Claude searches your references first, announces its routing (for example `Routing: medium complexity, concept explanation -> tutor-core (sonnet)`), explains, writes `topics/<slug>.md`, logs the interaction and ends with a check question.
4. Run `/quiz <concept>` to create problems, and `/lab <concept>` for a hands-on exercise.
5. Start the site:

   ```powershell
   python tools/serve.py
   ```

   Open <http://127.0.0.1:8765>. Pick a port with `python tools/serve.py 8800`.

## The website

| Page | What it does |
|---|---|
| Home | Stats, concepts due for review, one card per concept, up-next problems, recent activity, latest routing decisions |
| Concept page | The topic note, lab status, linked problems, a reflection box, activity |
| Lab page | A six-step tutorial first, then the lab README with tick-box steps and "Mark lab complete" |
| Problems | Searchable list with filters for difficulty, status and concept |
| Problem page | Description, Hints and Solution tabs, an answer panel and your submissions |

The `logging: on` badge means the server is running and recording. `logging: off` means you opened the HTML files directly.

## Rebuilding the site

`python tools/build_site.py` regenerates `site/`. A Stop hook also does it after every Claude turn. Never edit `site/` by hand.
