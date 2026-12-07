# AI Training Lab wiki

AI Training Lab turns Claude Code into a study environment: your own sources in, routed explanations and labs out, LeetCode-style practice on a local website, and automatic logging of everything.

## Start here

- [Getting started](Getting-Started): install, first run, first concept.
- [Architecture](Architecture): how the pieces fit together.
- [Agents and routing](Agents-and-Routing): which model handles which request, and escalation.
- [Multi-provider router](Multi-Provider-Router): run the same workflow on OpenAI, Gemini or a mix.
- [Logging and hooks](Logging-and-Hooks): what is logged, where, and how the Stop hooks enforce it.
- [Problems and judging](Problems-and-Judging): the problem format, how answers are judged, how solutions unlock.
- [Mastery and review](Mastery-and-Review): points, mastery, the spaced-review schedule.
- [Adding your own content](Adding-Your-Own-Content): study a new subject end to end.
- [Security notes](Security-Notes): what the server checks and what it does not.
- [FAQ](FAQ)

## The idea in one picture

```
references/  ->  /ingest  ->  /study  ->  topics/<slug>.md
                                 |             |
                                 v             v
                            /lab -> labs/   /quiz -> problems/<id>.json
                                 \             /
                                  v           v
                       python tools/serve.py  (website + judge)
                                  |
                                  v
                logs/events.jsonl, logs/sessions/, logs/progress.md
```

One concept has one lowercase-kebab-case slug, shared by its note, lab, progress row and website pages.
