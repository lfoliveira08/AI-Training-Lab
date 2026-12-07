# Problems and judging

Problems follow the LeetCode layout: a numbered list, difficulty, status, acceptance, and a problem page with **Description**, **Hints** and **Solution** tabs.

## File format (`problems/<id>.json`)

```
{
  "id": "kebab-case-id", "number": 9, "title": "...",
  "difficulty": "Easy | Medium | Hard",
  "concepts": ["topic-slug"],            each must exist as topics/<slug>.md
  "tags": ["short", "labels"],
  "statement_md": "scenario, **Example.**, **Constraints.**",
  "hints": ["vague nudge", "more specific nudge"],
  "parts": [ { "id": "a", "label": "...", "type": "...", ... } ],
  "solution_md": "## Why ... ## Why it matters ... ## Common mistakes ... ## Takeaway",
  "examples": [ { "title", "what_happened", "why_it_matters", "source_title", "url", "ref", "accessed" } ],
  "references": ["topics/<slug>.md", "references/markdown/<file>.md#<anchor>"]
}
```

### Part types

| Type | Fields | Judged as |
|---|---|---|
| `choice` | `options`, `answer` (index) | exact index |
| `multi` | `options`, `answer` (list of indexes) | set equality, order ignored |
| `number` | `answer` (integer), `base` 10 or 16 | parsed integer; hex accepts `0x1F` or `1F` |
| `text` | `accept` (list) | match against the accepted strings, ignoring case and extra spaces (accents count) |

A problem is **Accepted** only when every part is right. A wrong submission shows a mark per part and counts as an attempt.

## Earning the solution

- The solution, the explanation of why and the real-world examples are returned by the server only after the problem is solved, or after you press "Give up" (which requires at least one attempt).
- `GET /api/solution?id=` answers 403 otherwise.
- Answers and solutions are never written into `site/`.

## Real-world examples must be verified

Every problem cites real sources. A source is first fetched and recorded in `references/markdown/real-world-cases.md` with a **States** list and a **Does not state** list; a problem then cites it through its `ref` anchor. Never cite an incident, figure or date from memory, and never from a search snippet alone. When no incident fits (pure specification facts), the specification itself is the example.

## Validation

```powershell
python tools/check_problems.py
```

Checks that ids match filenames, numbers are unique and positive, difficulty is valid, concept slugs exist, parts are well formed with valid answers, `solution_md` exists, at least one example has all fields and an https URL, and referenced files exist. If `references/` is absent (a fresh clone) the file-existence checks are skipped. The Stop hook runs the same checker.

## Writing problems with Claude

`/quiz [concept]` delegates to the `problem-setter` agent, which writes 3 to 6 problems, mixes difficulty (Easy = recall or decode, Medium = apply or compare, Hard = multi-step reasoning), adds verified sources and runs the checker.
