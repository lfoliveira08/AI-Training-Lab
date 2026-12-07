---
description: Build a hands-on lab for a concept using the lab-builder agent.
argument-hint: <concept>
---

Create a lab for: $ARGUMENTS

Check `topics/` and `references/` for the concept; if it hasn't been studied yet, run the `/study` flow first. Delegate to `lab-builder` (sonnet); if the concept is advanced, have `tutor-deep` review the lab design first. Log the routing and add the lab to `logs/progress.md`.

The lab README must follow the format in the `lab-builder` agent (its `## Steps` list becomes tick boxes on the website). The shared tutorial `labs/TUTORIAL.md` is shown before every lab on the website, and the lab page `site/labs/<slug>.html` is generated automatically. At the end, tell the user to run `python tools/serve.py` and open the lab from its concept page.
