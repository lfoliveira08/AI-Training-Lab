#!/usr/bin/env python3
"""Validate problems/*.json so a malformed problem can never break the site or the judge.

    python tools/check_problems.py          exit 0 = all good, 1 = problems found

Checks: ids and file names, unique numbers, difficulty, concept slugs that exist in topics/, every part's
type/options/answer, a solution, at least one real-world example, https source URLs, and that every
`ref` / `references` path points at an existing file in the project (anchors after '#' are not checked).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}$")
errors = []


def err(pid, msg):
    errors.append("%s: %s" % (pid, msg))


# references/ is not published with the repository (it is each learner's own source material).
# When the folder is absent, source-file existence cannot be checked, so those checks are skipped.
HAVE_REFERENCES = (ROOT / "references").is_dir()


def path_ok(ref):
    if not HAVE_REFERENCES and ref.split("#", 1)[0].startswith("references/"):
        return True
    return (ROOT / ref.split("#", 1)[0]).exists()


numbers = {}
topics = {p.stem for p in (ROOT / "topics").glob("*.md")}
files = sorted((ROOT / "problems").glob("*.json"))
for f in files:
    pid = f.stem
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except ValueError as e:
        err(pid, "invalid JSON (%s)" % e)
        continue
    if d.get("id") != pid or not SLUG.match(pid):
        err(pid, "id must equal the file name and be lowercase-kebab-case")
    if not isinstance(d.get("number"), int) or d["number"] < 1:
        err(pid, "number must be a positive integer")
    elif d["number"] in numbers:
        err(pid, "number %d already used by %s" % (d["number"], numbers[d["number"]]))
    else:
        numbers[d["number"]] = pid
    if d.get("difficulty") not in ("Easy", "Medium", "Hard"):
        err(pid, "difficulty must be Easy, Medium or Hard")
    if not d.get("title") or not d.get("statement_md"):
        err(pid, "title and statement_md are required")
    cons = d.get("concepts") or []
    if not cons:
        err(pid, "at least one concept")
    for c in cons:
        if c not in topics:
            err(pid, "concept '%s' has no topics/%s.md" % (c, c))
    parts = d.get("parts") or []
    if not parts:
        err(pid, "at least one part")
    seen = set()
    for p in parts:
        pidn = str(p.get("id", ""))
        if not re.match(r"^[a-z0-9]{1,8}$", pidn) or pidn in seen:
            err(pid, "bad or duplicate part id '%s'" % pidn)
        seen.add(pidn)
        t, opts, ans = p.get("type"), p.get("options", []), p.get("answer")
        if not p.get("label"):
            err(pid, "part %s needs a label" % pidn)
        if t == "choice":
            if not (isinstance(ans, int) and not isinstance(ans, bool) and 0 <= ans < len(opts)) or len(opts) < 2:
                err(pid, "part %s: choice needs >=2 options and answer = option index" % pidn)
        elif t == "multi":
            if len(opts) < 2 or not isinstance(ans, list) or not ans or any(not isinstance(i, int) or not 0 <= i < len(opts) for i in ans):
                err(pid, "part %s: multi needs >=2 options and answer = list of option indexes" % pidn)
        elif t == "number":
            if not isinstance(ans, int) or isinstance(ans, bool) or p.get("base", 10) not in (10, 16):
                err(pid, "part %s: number needs an integer answer and base 10 or 16" % pidn)
        elif t == "text":
            if not p.get("accept"):
                err(pid, "part %s: text needs a non-empty 'accept' list" % pidn)
        else:
            err(pid, "part %s: unknown type '%s'" % (pidn, t))
    if not str(d.get("solution_md", "")).strip():
        err(pid, "solution_md is required (explain WHY)")
    ex = d.get("examples") or []
    if not ex:
        err(pid, "at least one real-world example (a specification counts; say honestly when no incident applies)")
    for x in ex:
        for k in ("title", "what_happened", "why_it_matters", "source_title", "accessed"):
            if not x.get(k):
                err(pid, "example '%s' is missing '%s'" % (x.get("title", "?"), k))
        if not str(x.get("url", "")).startswith("https://"):
            err(pid, "example '%s': url must start with https://" % x.get("title", "?"))
        if not x.get("ref") or not path_ok(x["ref"]):
            err(pid, "example '%s': ref must point to an existing file in references/ (add the verified source there first)" % x.get("title", "?"))
    for r in d.get("references", []):
        if not path_ok(r):
            err(pid, "reference '%s' does not exist" % r)

if errors:
    print("%d problem(s) found:" % len(errors))
    for e in errors:
        print(" -", e)
    sys.exit(1)
print("OK: %d problem file(s) valid" % len(files))
