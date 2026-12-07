---
description: Study a concept. Auto-routes to the right tutor/model, grounded in references/.
argument-hint: <concept or question>
---

Study request: $ARGUMENTS

Follow CLAUDE.md:
1. Search `references/` for the concept (check `references/INDEX.md` first).
2. Classify complexity and type; print one routing line; delegate to `tutor-quick`, `tutor-core`, or `tutor-deep` via the Agent tool.
3. If the agent returns `ESCALATE`, re-run on the next tier and note it.
4. Log to `logs/routing.md`, `logs/sessions/<today>.md`, `logs/progress.md`, and update `topics/<slug>.md`.
5. End with one check-for-understanding question.
