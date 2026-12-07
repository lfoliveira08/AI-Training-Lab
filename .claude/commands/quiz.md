---
description: Create LeetCode-style practice problems for a concept (or for whatever is due for review).
argument-hint: [concept or topic, optional]
---

Problem request: $ARGUMENTS

1. Decide which concepts need problems: the one named, otherwise concepts that are **due for review** (the "Next review" column in `logs/progress.md`), then the lowest mastery. Look at `problems/` to see how many problems each concept has.
2. Delegate to `problem-setter` (sonnet) to write 3-6 new problems for them. For a Hard problem on advanced material, have `tutor-deep` review the idea first. The agent must cite only verified real-world sources and must pass `python tools/check_problems.py`.
3. Log the routing in `logs/routing.md` and the result in `logs/sessions/<today>.md`.
4. Tell the user to open `http://127.0.0.1:8765/problems.html` (start it with `python tools/serve.py`). The server judges answers instantly, unlocks the explanation and real-world examples when a problem is solved, and updates mastery and the next review date by itself. There is nothing to grade by hand.
