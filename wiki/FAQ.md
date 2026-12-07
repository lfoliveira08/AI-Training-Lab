# FAQ

**Do I need to run the website to use the project?** No. The Claude Code commands work without it. The website adds practice, judging, review dates and automatic web logging.

**The badge says `logging: off`.** You opened the HTML files directly. Start `python tools/serve.py` and use the `http://127.0.0.1:8765` address.

**The Stop hook keeps blocking.** Either study files changed after the logs (update `logs/routing.md`, today's session file and `logs/progress.md`) or a problem file is invalid (run `python tools/check_problems.py`).

**I cloned the repo and problem citations point to missing files.** `references/` is not published. The citations remain as text; the existence check is skipped when the folder is absent. Add your own sources to study your own subjects.

**Why is there no references/ or logs/ folder?** They are private and git-ignored. Create them as described in [Getting started](Getting-Started).

**Can I change the models?** Yes. In Claude Code, edit the `model:` line in an agent's file in `.claude/agents/`. To use OpenAI or Gemini, see the [Multi-provider router](Multi-Provider-Router).

**How do I reset my progress?** Delete `logs/events.jsonl` and recreate `logs/progress.md` from `templates/logs/progress.md`, then run `python tools/build_site.py`.

**A text answer was marked wrong but looks right.** Text parts accept only the listed answers (case and surrounding spaces ignored). Accents count unless the problem lists unaccented variants. Report or edit the `accept` list in the problem file.
