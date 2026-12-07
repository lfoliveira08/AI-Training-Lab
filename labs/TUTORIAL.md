# How to use the AI Training Lab (basic tutorial)

Read this before every lab. It takes about three minutes. The website shows it one step at a time before each lab opens.

## 1. How the pieces fit together

- `references/` holds your real sources (books, PDFs, markdown). Claude reads them but never edits them.
- `topics/` holds one note per concept, written from those sources with citations.
- `labs/` holds hands-on exercises. Each lab has a README, starter files and a hidden solution.
- `logs/` records everything: what was studied, which model handled it, and your progress.
- The website (`site/`) is the front door. It has a home page, one training page per concept, and a lab page for each lab.

## 2. Open the website

1. In a terminal, from the project folder, run `python tools/serve.py`.
2. Open `http://127.0.0.1:8765` in your browser.
3. Look at the badge in the top-right corner. `logging: on` means everything you do here is recorded. `logging: off` means you opened the files directly; start the server to record your work.

## 3. Learn in Claude Code

Use these commands in Claude Code. The site updates itself afterwards.

- `/ingest` indexes new files you add to `references/`.
- `/study <concept>` explains a concept. Claude picks the model by difficulty and logs the choice in `logs/routing.md`.
- `/lab <concept>` builds a lab for a concept you have studied.
- `/quiz` creates LeetCode-style practice problems. You solve them on the website (Problems page): answers are judged instantly, and a solved problem unlocks the explanation and real-world examples. Mastery and your next review date update automatically.
- `/progress` shows weak spots and what to do next.

## 4. Do a lab

1. Open the lab page from the concept page. Finish this tutorial to unlock it.
2. Read the goal, prerequisites and safety note. Every lab runs on your own computer only (`127.0.0.1`).
3. Work through the numbered steps. Tick each one when it is done; each tick is logged.
4. Run commands in a terminal inside the lab folder, for example `cd labs/modbus-tcp-basics`. Use two terminals when a lab has a server and a client.
5. Try the starter file first. Open `solution/` only after you have tried.

## 5. Where your progress is recorded

- `logs/events.jsonl`: every action on the website (tutorial finished, lab started, step ticked, lab completed, notes you save).
- `logs/sessions/<date>.md`: a readable daily journal. Website actions appear under "Web activity".
- `logs/progress.md`: the dashboard with status and mastery for each concept and lab.
- `logs/routing.md`: which agent and model handled each request, and why.

You do not have to write any of this by hand. A hook checks at the end of each Claude turn that the logs are up to date, and the site is rebuilt automatically.

## 6. Finish the lab

When every step is done, press **Mark lab complete**. It records the result and moves the concept from `learning` to `practiced`. Then answer the reflection prompt, solve the concept's problems on the Problems page, and check **Due for review** on the home page for what to revisit.
