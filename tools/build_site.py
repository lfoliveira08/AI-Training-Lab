#!/usr/bin/env python3
"""Generate the static training site into site/ from topics/, labs/, problems/ and logs/.

Home page          site/index.html
Concept pages      site/concepts/<slug>.html   (one per topics/<slug>.md or progress row)
Lab pages          site/labs/<slug>.html       (behind the system tutorial)
Problem list       site/problems.html          (LeetCode-style table with filters)
Problem pages      site/problems/<id>.html     (statement, hints, answer panel, locked solution)
Tutorial           site/tutorial.html          (from labs/TUTORIAL.md)

Standard library only. It only writes inside site/.

SECURITY: problems/<id>.json holds answers, solutions and examples. This builder copies only a
whitelist of public fields (see load_problems); answers and solutions are served by tools/serve.py
after the learner has earned them, never baked into the pages.
"""
import datetime
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
esc = html.escape

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}$")
REVIEW_DAYS = {0: 1, 1: 1, 2: 3, 3: 7, 4: 14, 5: 30}   # spaced-repetition gap by mastery (days)
POINTS = {"Easy": 1, "Medium": 2, "Hard": 3}


# ---------------------------------------------------------------- markdown
def _inline(s):
    parts = re.split(r"(`[^`]+`)", s)
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            out.append("<code>" + esc(part[1:-1], quote=False) + "</code>")
            continue
        t = esc(part, quote=False)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)

        def link(m):
            url = m.group(2).strip()
            if not re.match(r"^(https?://|#|[\w./-]+$)", url):
                return m.group(0)
            return '<a href="%s">%s</a>' % (url.replace('"', "%22"), m.group(1))

        t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, t)
        out.append(t)
    return "".join(out)


def _slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


_LIST_ITEM = re.compile(r"^(\d+\.|[-*])\s+(.*)$")


def md(text):
    lines = text.replace("\r\n", "\n").split("\n")
    out, i, n = [], 0, len(lines)
    while i < n:
        ln = lines[i]
        if ln.strip().startswith("```"):
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>%s</code></pre>" % esc("\n".join(buf)))
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            lvl = len(m.group(1))
            out.append('<h%d id="%s">%s</h%d>' % (lvl, _slugify(m.group(2)), _inline(m.group(2)), lvl))
            i += 1
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", ln):
            out.append("<hr>")
            i += 1
            continue
        if ln.startswith("|") and i + 1 < n and re.match(r"^\|[\s:|-]+\|?\s*$", lines[i + 1]):
            rows = []
            while i < n and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, body = rows[0], rows[2:]
            t = "<table><thead><tr>" + "".join("<th>%s</th>" % _inline(c) for c in head) + "</tr></thead><tbody>"
            for r in body:
                t += "<tr>" + "".join("<td>%s</td>" % _inline(c) for c in r) + "</tr>"
            out.append(t + "</tbody></table>")
            continue
        if ln.startswith(">"):
            buf = []
            while i < n and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> ").rstrip())
                i += 1
            out.append("<blockquote>%s</blockquote>" % _inline(" ".join(buf)))
            continue
        m = _LIST_ITEM.match(ln)
        if m:
            ordered = m.group(1)[0].isdigit()
            items = []
            while i < n:
                cur = lines[i]
                mm = _LIST_ITEM.match(cur)
                if mm:
                    items.append([mm.group(2)])
                    i += 1
                elif cur.strip() == "":
                    j = i + 1
                    while j < n and lines[j].strip() == "":
                        j += 1
                    if j < n and _LIST_ITEM.match(lines[j]):
                        i = j
                    else:
                        break
                elif cur.startswith((" ", "\t")) and items:
                    items[-1].append(re.sub(r"^[-*]\s+", "• ", cur.strip()))
                    i += 1
                else:
                    break
            tag = "ol" if ordered else "ul"
            out.append("<%s>%s</%s>" % (tag, "".join("<li>%s</li>" % "<br>".join(_inline(x) for x in it) for it in items), tag))
            continue
        if ln.strip() == "":
            i += 1
            continue
        buf = []
        while i < n and lines[i].strip() != "" and not (
            lines[i].startswith(("#", ">", "|", "```")) or _LIST_ITEM.match(lines[i])
        ):
            buf.append(lines[i].strip())
            i += 1
        if not buf:  # safety: never loop forever
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % _inline(" ".join(buf)))
    return "\n".join(out)


# ---------------------------------------------------------------- data
def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def parse_progress():
    """Concept rows: | Concept | Topic note | Status | Mastery | Last studied | Next review | Next step |
    (the older 6-column table without 'Next review' is still understood)."""
    concepts, labs = {}, {}
    for ln in read(ROOT / "logs" / "progress.md").splitlines():
        if not ln.startswith("|"):
            continue
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if len(c) >= 7 and c[1].startswith("topics/"):
            concepts[Path(c[1]).stem] = dict(name=c[0], status=c[2], mastery=c[3], last=c[4], review=c[5], next=c[6])
        elif len(c) == 6 and c[1].startswith("topics/"):
            concepts[Path(c[1]).stem] = dict(name=c[0], status=c[2], mastery=c[3], last=c[4], review="", next=c[5])
        elif len(c) >= 4 and c[0].startswith("labs/"):
            labs[c[0].split("/", 1)[1].strip("/")] = dict(status=c[2], date=c[3])
    return concepts, labs


def parse_routing(limit=8):
    rows = []
    for ln in read(ROOT / "logs" / "routing.md").splitlines():
        if re.match(r"^\|\s*20\d\d-", ln):
            c = [x.strip() for x in ln.strip().strip("|").split("|")]
            if len(c) >= 7:
                rows.append(c[:7])
    return rows[-limit:][::-1]


def load_events():
    out = []
    for ln in read(ROOT / "logs" / "events.jsonl").splitlines():
        try:
            out.append(json.loads(ln))
        except ValueError:
            pass
    return out


def load_problems():
    """Public view of problems/*.json: ONLY whitelisted fields. Answers, solutions and examples
    are deliberately not copied."""
    out = []
    d = ROOT / "problems"
    if not d.is_dir():
        return out
    for f in sorted(d.glob("*.json")):
        try:
            raw = json.loads(read(f))
        except ValueError:
            continue
        if not isinstance(raw, dict) or not SLUG_RE.match(str(raw.get("id", ""))):
            continue
        parts = []
        for p in raw.get("parts", []):
            if isinstance(p, dict) and re.match(r"^[a-z0-9]{1,8}$", str(p.get("id", ""))) and p.get("type") in ("choice", "multi", "number", "text"):
                parts.append({k: p[k] for k in ("id", "label", "type", "options", "base") if k in p})
        diff = raw.get("difficulty") if raw.get("difficulty") in POINTS else "Easy"
        out.append(dict(
            id=raw["id"], number=int(raw.get("number") or 0), title=str(raw.get("title", raw["id"])), difficulty=diff,
            concepts=[c for c in raw.get("concepts", []) if SLUG_RE.match(str(c))], tags=[str(t) for t in raw.get("tags", [])][:6],
            statement_md=str(raw.get("statement_md", "")), hints=[str(h) for h in raw.get("hints", [])][:5], parts=parts,
        ))
    out.sort(key=lambda p: (p["number"], p["id"]))
    return out


def problem_states(events):
    st = {}
    for e in events:
        t, pid = e.get("type"), e.get("slug")
        if t not in ("problem_submitted", "problem_accepted", "problem_gave_up", "problem_hint") or not pid:
            continue
        s = st.setdefault(pid, dict(attempts=0, accepted_subs=0, solved=False, revealed=False, hints=0, history=[], last_ts=""))
        s["last_ts"] = e.get("ts", "")
        if t == "problem_submitted":
            s["attempts"] += 1
            s["accepted_subs"] += 1 if str(e.get("detail", "")).startswith("accepted") else 0
            s["history"].append(e)
        elif t == "problem_accepted":
            s["solved"] = True
        elif t == "problem_gave_up":
            s["revealed"] = True
        else:
            s["hints"] += 1
    return st


def status_of(s):
    if not s:
        return "todo"
    if s["solved"]:
        return "solved"
    if s["revealed"]:
        return "revealed"
    return "attempted" if s["attempts"] else "todo"


def concept_mastery(problems, states, concept):
    """Mastery 0-5 from points of solved problems (Easy 1, Medium 2, Hard 3) tagged with the concept."""
    mine = [p for p in problems if concept in p["concepts"]]
    total = sum(POINTS[p["difficulty"]] for p in mine)
    if not total:
        return None
    got = sum(POINTS[p["difficulty"]] for p in mine if states.get(p["id"], {}).get("solved"))
    return min(5, int(5.0 * got / total + 0.5))


def next_review(mastery, today=None):
    today = today or datetime.date.today()
    return (today + datetime.timedelta(days=REVIEW_DAYS.get(int(mastery), 1))).isoformat()


def title_case(slug):
    return slug.replace("-", " ").title()


def count_sources():
    return sum(1 for ln in read(ROOT / "references" / "INDEX.md").splitlines() if ln.startswith("- "))


def due_state(review, today=None):
    """'overdue' / 'due' (today) / '' for an ISO review date."""
    try:
        d = datetime.date.fromisoformat(review)
    except ValueError:
        return ""
    today = today or datetime.date.today()
    return "overdue" if d < today else ("due" if d == today else "")


# ---------------------------------------------------------------- layout
def layout(title, body, root, page="", slug=""):
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title><link rel="stylesheet" href="%sstyle.css"></head>
<body data-page="%s" data-slug="%s">
<header class="top"><a class="brand" href="%sindex.html">AI Training Lab</a>
<nav><a href="%sindex.html">Home</a><a href="%sproblems.html">Problems</a><a href="%stutorial.html">Tutorial</a></nav>
<span id="logstate" class="badge" title="">logging: checking</span></header>
<main>%s</main>
<script src="%sapp.js"></script></body></html>
""" % (esc(title), root, esc(page), esc(slug), root, root, root, root, body, root)


def chip(text, kind=""):
    return '<span class="chip %s">%s</span>' % (esc(kind or _slugify(text)), esc(text))


def diff_chip(d):
    return '<span class="diff %s">%s</span>' % (esc(d.lower()), esc(d))


STATUS_LABEL = {"solved": "Solved", "revealed": "Seen solution", "attempted": "Attempted", "todo": "Todo"}


def status_chip(s):
    return '<span class="st %s">%s</span>' % (s, STATUS_LABEL[s])


def meter(value):
    try:
        v = max(0, min(5, int(value)))
    except ValueError:
        v = 0
    return '<span class="meter" title="mastery %d of 5">%s</span>' % (v, "".join('<i class="%s"></i>' % ("on" if k < v else "") for k in range(5)))


def events_list(events, empty="No activity yet."):
    if not events:
        return '<li class="muted">%s</li>' % esc(empty)
    return "".join(
        "<li><time>%s</time> <b>%s</b> %s</li>"
        % (esc(e.get("ts", "")[5:16].replace("T", " ")), esc(e.get("type", "")), esc(": ".join(x for x in (e.get("slug", ""), e.get("detail", "")) if x)))
        for e in events
    )


# ---------------------------------------------------------------- pages
def tutorial_parts():
    text = read(ROOT / "labs" / "TUTORIAL.md")
    chunks = re.split(r"(?m)^## ", text)
    intro = md(re.sub(r"(?m)^# .*$", "", chunks[0]))  # the page supplies its own title
    steps = []
    for ch in chunks[1:]:
        head, _, rest = ch.partition("\n")
        steps.append((re.sub(r"^\d+\.\s*", "", head.strip()), md(rest)))
    return intro, steps


def solved_counts(problems, states):
    out = {d: [0, 0] for d in POINTS}
    for p in problems:
        out[p["difficulty"]][1] += 1
        if states.get(p["id"], {}).get("solved"):
            out[p["difficulty"]][0] += 1
    return out


def first_unsolved(problems, states, concept=None):
    for p in problems:
        if (concept is None or concept in p["concepts"]) and not states.get(p["id"], {}).get("solved"):
            return p
    return None


def problem_rows(problems, states, concepts, root):
    rows = []
    for p in problems:
        s = states.get(p["id"])
        stt = status_of(s)
        acc = ("%d%%" % round(100.0 * s["accepted_subs"] / s["attempts"])) if s and s["attempts"] else "-"
        names = ", ".join(concepts[c]["name"] if c in concepts else title_case(c) for c in p["concepts"])
        rows.append(
            '<tr data-status="%s" data-diff="%s" data-concepts="%s" data-text="%s">'
            '<td>%s</td><td class="num">%d</td><td><a href="%sproblems/%s.html">%s</a></td>'
            '<td class="small muted">%s</td><td>%s</td><td class="num small">%s</td></tr>'
            % (stt, esc(p["difficulty"].lower()), esc(" ".join(p["concepts"])), esc((p["title"] + " " + " ".join(p["tags"])).lower()),
               status_chip(stt), p["number"], root, esc(p["id"]), esc(p["title"]), esc(names), diff_chip(p["difficulty"]), acc)
        )
    return "".join(rows)


def stats_bar(problems, states):
    c = solved_counts(problems, states)
    tot = sum(v[1] for v in c.values())
    got = sum(v[0] for v in c.values())
    cells = "".join(
        '<div class="stat"><div class="small muted">%s</div><b>%d</b><span class="muted small">/%d</span>'
        '<div class="bar"><i class="%s" style="width:%d%%"></i></div></div>'
        % (d, c[d][0], c[d][1], d.lower(), round(100.0 * c[d][0] / c[d][1]) if c[d][1] else 0)
        for d in POINTS
    )
    return '<div class="stats"><div class="stat big"><div class="small muted">Solved</div><b>%d</b><span class="muted">/%d</span></div>%s</div>' % (got, tot, cells)


def build_home(concepts, labs, events, problems, states):
    today = datetime.date.today()
    cards, due_items = [], []
    for slug, c in concepts.items():
        lab = labs.get(slug) or {"status": "ready"}
        lab_html = (
            '<a class="btn small ghost" href="labs/%s.html">Lab: %s</a>' % (esc(slug), esc(lab["status"]))
            if (ROOT / "labs" / slug / "README.md").exists()
            else '<span class="muted small">No lab yet</span>'
        )
        nxt = first_unsolved(problems, states, slug)
        practice = ('<a class="btn small" href="problems/%s.html">Practice</a>' % esc(nxt["id"])) if nxt else (
            '<span class="muted small">All problems solved</span>' if any(slug in p["concepts"] for p in problems) else '<span class="muted small">No problems yet</span>')
        ds = due_state(c["review"], today)
        review_html = ('<p class="small"><b>Next review:</b> <span class="rv" data-due="%s">%s</span></p>' % (esc(c["review"]), esc(c["review"] or "not scheduled")))
        cards.append(
            '<article class="card concept" data-due="%s" data-slug="%s" data-name="%s"><h3><a href="concepts/%s.html">%s</a></h3>'
            '<div class="chips">%s %s <span class="duechip"></span></div>%s'
            '<p class="small"><b>Next:</b> %s</p>'
            '<div class="row"><a class="btn small ghost" href="concepts/%s.html">Training page</a> %s %s</div></article>'
            % (esc(c["review"]), esc(slug), esc(c["name"]), esc(slug), esc(c["name"]), chip(c["status"]), meter(c["mastery"]), review_html, esc(c["next"]), esc(slug), practice, lab_html)
        )
        if ds:
            due_items.append((c["review"], slug, c["name"], ds, nxt))
    due_items.sort()
    due_html = "".join(
        '<li><span class="chip %s">%s</span> <a href="concepts/%s.html">%s</a> <span class="muted small">review %s</span> %s</li>'
        % ("in-progress" if ds == "due" else "overdue", "due today" if ds == "due" else "overdue", esc(slug), esc(name), esc(rev),
           ('<a class="btn small" href="problems/%s.html">Practice</a>' % esc(nxt["id"])) if nxt else "")
        for rev, slug, name, ds, nxt in due_items
    )
    routing = parse_routing()
    rtable = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % esc(x) for x in (r[0], r[1], r[4], r[5])) for r in routing)
    up_next = [p for p in problems if not states.get(p["id"], {}).get("solved")][:5]
    body = """
<h1>Training home</h1>
<p class="muted">%d concepts, %d problems, %d sources indexed. Every action on this site is logged when the server is running.</p>
%s
<section id="due" class="card" %s><h2 style="margin-top:0">Due for review</h2><ul id="due-list" class="plain">%s</ul>
<p class="muted small" id="due-empty" %s>Nothing due. Reviews are scheduled automatically when you solve problems.</p></section>
<h2>Concepts</h2>
<section class="grid">%s</section>
<div class="row" style="justify-content:space-between"><h2>Up next</h2><a href="problems.html">Browse all problems</a></div>
<table class="plist"><thead><tr><th>Status</th><th>#</th><th>Title</th><th>Concepts</th><th>Difficulty</th><th>Acceptance</th></tr></thead><tbody>%s</tbody></table>
<div class="grid2">
<section><h2>Recent activity</h2><ul id="events" class="events">%s</ul></section>
<section><h2>Model routing (latest)</h2>
<table class="small"><thead><tr><th>Date</th><th>Concept</th><th>Agent (model)</th><th>Escalated</th></tr></thead><tbody>%s</tbody></table>
</section></div>
""" % (
        len(concepts), len(problems), count_sources(), stats_bar(problems, states),
        "" if due_items else "hidden", due_html, "hidden" if due_items else "",
        "".join(cards) or '<p class="muted">No concepts yet. In Claude Code run <code>/study &lt;concept&gt;</code>.</p>',
        problem_rows(up_next, states, concepts, "") or '<tr><td colspan="6" class="muted">All problems solved. Run <code>/quiz</code> for new ones.</td></tr>',
        events_list(events[-12:][::-1]),
        rtable or '<tr><td colspan="4" class="muted">No requests logged yet.</td></tr>',
    )
    return layout("AI Training Lab", body, "", "home")


def build_problems_index(problems, states, concepts):
    opts = "".join('<option value="%s">%s</option>' % (esc(s), esc(c["name"])) for s, c in concepts.items())
    body = """
<h1>Problems</h1>
%s
<div class="filters"><input id="f-text" type="search" placeholder="Search title or tag">
<select id="f-diff"><option value="">All difficulties</option><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select>
<select id="f-status"><option value="">All statuses</option><option value="todo">Todo</option><option value="attempted">Attempted</option><option value="solved">Solved</option><option value="revealed">Seen solution</option></select>
<select id="f-concept"><option value="">All concepts</option>%s</select></div>
<table class="plist" id="plist"><thead><tr><th>Status</th><th>#</th><th>Title</th><th>Concepts</th><th>Difficulty</th><th>Acceptance</th></tr></thead><tbody>%s</tbody></table>
<p class="muted small" id="none" hidden>No problems match.</p>
""" % (stats_bar(problems, states), opts, problem_rows(problems, states, concepts, "") or '<tr><td colspan="6" class="muted">No problems yet. Run <code>/quiz</code> in Claude Code.</td></tr>')
    return layout("Problems", body, "", "problems")


def part_html(p):
    t = p["type"]
    if t in ("choice", "multi"):
        kind = "radio" if t == "choice" else "checkbox"
        opts = "".join(
            '<label class="opt"><input type="%s" name="p-%s" value="%d"> <span>%s</span></label>' % (kind, esc(p["id"]), i, esc(o))
            for i, o in enumerate(p.get("options", []))
        )
        hint = "" if t == "choice" else '<span class="muted small"> (select all that apply)</span>'
        return '<fieldset class="part" data-part="%s" data-type="%s"><legend>%s%s <span class="mark"></span></legend>%s</fieldset>' % (esc(p["id"]), t, esc(p["label"].replace("*", "")), hint, opts)
    ph = "hex or decimal, e.g. 0x1F" if p.get("base") == 16 else "your answer"
    return ('<fieldset class="part" data-part="%s" data-type="%s"><legend>%s <span class="mark"></span></legend>'
            '<input type="text" class="txt" maxlength="60" placeholder="%s" autocomplete="off"></fieldset>') % (esc(p["id"]), t, esc(p["label"].replace("*", "")), ph)


def build_problem(p, concepts, states, events):
    s = states.get(p["id"])
    stt = status_of(s)
    links = " ".join('<a class="chip plain" href="../concepts/%s.html">%s</a>' % (esc(c), esc(concepts[c]["name"] if c in concepts else title_case(c))) for c in p["concepts"])
    tags = " ".join('<span class="chip plain">%s</span>' % esc(t) for t in p["tags"])
    hints = "".join('<div class="hint" data-n="%d" hidden>%s</div>' % (i + 1, md(h)) for i, h in enumerate(p["hints"]))
    hist = "".join(
        "<li><time>%s</time> %s</li>" % (esc(e.get("ts", "")[5:16].replace("T", " ")), esc(e.get("detail", ""))) for e in reversed((s or {}).get("history", [])[-8:])
    ) or '<li class="muted">No submissions yet.</li>'
    body = """
<p class="crumbs"><a href="../index.html">Home</a> / <a href="../problems.html">Problems</a> / %d</p>
<div class="layout2 prob" data-attempts="%d" data-status="%s" data-hints="%d" data-total-hints="%d">
<section class="card left">
<div class="tabs" role="tablist"><button class="tab on" data-tab="desc">Description</button><button class="tab" data-tab="hints">Hints (%d)</button><button class="tab" data-tab="sol" id="tab-sol">Solution <span id="lock">&#128274;</span></button></div>
<div id="pane-desc" class="pane note-inline"><h1>%d. %s</h1><div class="chips">%s %s %s</div><div class="chips">%s</div>%s</div>
<div id="pane-hints" class="pane" hidden><p class="muted small">Reveal one hint at a time. Using hints is logged.</p>%s<button id="more-hint" class="btn ghost" %s>Show next hint</button></div>
<div id="pane-sol" class="pane" hidden><p id="sol-locked" class="muted">Locked. Solve the problem to unlock the explanation and real-world examples. After at least one attempt you can also choose <b>Give up</b> to reveal it.</p><div id="sol-body" hidden></div></div>
</section>
<aside><div class="card"><h3>Your answer</h3>
<form id="answer" onsubmit="return false">%s
<div class="row"><button id="submit-answer" class="btn go">Submit</button><button id="giveup" class="btn ghost" hidden>Give up and show solution</button></div></form>
<div id="verdict" class="verdict" hidden></div></div>
<div class="card"><h3>Submissions</h3><ul id="history" class="events">%s</ul></div></aside>
</div>
""" % (
        p["number"], (s or {}).get("attempts", 0), stt, (s or {}).get("hints", 0), len(p["hints"]), len(p["hints"]),
        p["number"], esc(p["title"]), diff_chip(p["difficulty"]), status_chip(stt), '<span class="muted small">%d pt%s</span>' % (POINTS[p["difficulty"]], "" if POINTS[p["difficulty"]] == 1 else "s"), links + " " + tags,
        md(p["statement_md"]), hints or '<p class="muted">No hints for this problem.</p>', "" if p["hints"] else "hidden",
        "".join(part_html(x) for x in p["parts"]), hist,
    )
    return layout("%d. %s" % (p["number"], p["title"]), body, "../", "problem", p["id"])


def build_concept(slug, c, labs, events, problems, states):
    note = read(ROOT / "topics" / (slug + ".md"))
    note_html = md(note) if note else '<p class="muted">No topic note yet. Run <code>/study %s</code> in Claude Code.</p>' % esc(slug)
    has_lab = (ROOT / "labs" / slug / "README.md").exists()
    lab = labs.get(slug, {})
    if has_lab:
        lab_card = '<div class="card"><h3>Lab</h3><p>%s</p><a class="btn" href="../labs/%s.html">Start lab</a><p class="muted small">A short tutorial comes first.</p></div>' % (chip(lab.get("status", "ready")), esc(slug))
    else:
        lab_card = '<div class="card"><h3>Lab</h3><p class="muted">No lab yet. In Claude Code run <code>/lab %s</code>.</p></div>' % esc(slug)
    mine = [p for p in problems if slug in p["concepts"]]
    if mine:
        rows = "".join('<li>%s <a href="../problems/%s.html">%d. %s</a> %s</li>' % (status_chip(status_of(states.get(p["id"]))), esc(p["id"]), p["number"], esc(p["title"]), diff_chip(p["difficulty"])) for p in mine)
        prob_card = '<div class="card"><h3>Problems</h3><ul class="files">%s</ul></div>' % rows
    else:
        prob_card = '<div class="card"><h3>Problems</h3><p class="muted">No problems yet. In Claude Code run <code>/quiz %s</code>.</p></div>' % esc(slug)
    evs = [e for e in events if e.get("slug") == slug][-10:][::-1]
    review = c["review"] or "not scheduled"
    body = """
<p class="crumbs"><a href="../index.html">Home</a> / %s</p>
<div class="chips">%s %s <span class="muted small">last studied %s</span> <span class="muted small">next review <span class="rv" data-due="%s">%s</span></span> <span class="duechip"></span></div>
<p><b>Next step:</b> %s</p>
<div class="layout2">
<article class="note">%s</article>
<aside>%s%s
<div class="card"><h3>Your reflection</h3>
<p class="muted small">What did you learn, or what is still unclear? Saved to your logs.</p>
<textarea id="reflection" rows="4" maxlength="500" placeholder="In my own words..."></textarea>
<button id="save-reflection" class="btn">Save reflection</button></div>
<div class="card"><h3>Activity</h3><ul id="events" class="events">%s</ul></div>
</aside></div>
""" % (esc(c["name"]), chip(c["status"]), meter(c["mastery"]), esc(c["last"]), esc(c["review"]), esc(review), esc(c["next"]), note_html, lab_card, prob_card, events_list(evs))
    return layout(c["name"], body, "../", "concept", slug)


def build_lab(slug, concept_name, intro_html, steps):
    readme = read(ROOT / "labs" / slug / "README.md")
    files = sorted(
        str(p.relative_to(ROOT / "labs" / slug)).replace("\\", "/")
        for p in (ROOT / "labs" / slug).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith(".")
    )
    tsteps = "".join('<section class="tstep" hidden><h2>%d. %s</h2>%s</section>' % (i + 1, esc(t), h) for i, (t, h) in enumerate(steps))
    body = """
<p class="crumbs"><a href="../index.html">Home</a> / <a href="../concepts/%(slug)s.html">%(name)s</a> / Lab</p>
<section id="tutorial-gate" class="card">
<p class="chip tutorial">Before you start: how to use this system</p>
<p class="muted small">%(intro)s</p>
%(tsteps)s
<div class="row"><button id="t-back" class="btn ghost">Back</button><span id="t-pos" class="muted small"></span>
<button id="t-next" class="btn">Next</button><button id="start-lab" class="btn go" hidden>I read it: start the lab</button></div>
</section>
<section id="lab-body" hidden>
<div class="layout2"><article id="lab-content" class="note">%(readme)s</article>
<aside><div class="card"><h3>Lab files</h3><ul class="files">%(files)s</ul>
<p class="muted small">Folder: <code>labs/%(slug)s/</code></p></div>
<div class="card"><h3>Finished?</h3><p class="muted small">Tick the steps as you go. When all are done:</p>
<button id="complete-lab" class="btn go">Mark lab complete</button></div>
<div class="card"><h3>Activity</h3><ul id="events" class="events"></ul></div></aside></div>
</section>
""" % dict(
        slug=esc(slug), name=esc(concept_name), intro=re.sub(r"</?p>", "", intro_html), tsteps=tsteps,
        readme=re.sub(r'(<h2 id="steps">[^<]*</h2>\s*)<ol>', r'\1<ol class="steps">', md(readme), count=1),
        files="".join("<li><code>%s</code></li>" % esc(f) for f in files),
    )
    return layout("Lab: " + concept_name, body, "../", "lab", slug)


def build_tutorial(intro, steps):
    body = '<h1>How to use the AI Training Lab</h1>%s%s' % (
        intro, "".join("<h2>%d. %s</h2>%s" % (i + 1, esc(t), h) for i, (t, h) in enumerate(steps)))
    return layout("Tutorial", body, "", "tutorial")


# ---------------------------------------------------------------- assets
CSS = """
:root{--bg:#f7f7f4;--fg:#1d2230;--mut:#6b7280;--card:#fff;--bd:#e3e3dc;--ac:#1f6feb;--ok:#1a7f4b;--warn:#b7791f;--bad:#c0392b}
@media(prefers-color-scheme:dark){:root{--bg:#14161c;--fg:#e8eaf0;--mut:#9aa1b2;--card:#1d2029;--bd:#2d313d;--ac:#6ea8ff;--ok:#4cc38a;--warn:#e0b252;--bad:#ff7b6b}}
*{box-sizing:border-box}[hidden]{display:none!important}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,Segoe UI,sans-serif}
a{color:var(--ac)}.top{display:flex;gap:1.2rem;align-items:center;padding:.8rem 1.4rem;border-bottom:1px solid var(--bd);background:var(--card);position:sticky;top:0;z-index:5}
.brand{font-weight:700;text-decoration:none;color:var(--fg)}.top nav{display:flex;gap:1rem;flex:1}.top nav a{text-decoration:none}
main{max-width:1150px;margin:0 auto;padding:1.4rem}h1{margin:.2rem 0 .6rem}h2{margin-top:1.6rem}
.muted{color:var(--mut)}.small{font-size:.88rem}.crumbs{color:var(--mut);font-size:.9rem}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:1rem;margin:1rem 0}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:1.4rem}@media(max-width:800px){.grid2,.layout2{grid-template-columns:1fr!important}}
.layout2{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:1.4rem;align-items:start}.layout2.prob{grid-template-columns:minmax(0,1.15fr) minmax(0,.85fr)}
.card{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:1rem 1.1rem;margin-bottom:1rem}
.card h3{margin:.1rem 0 .4rem}.card h3 a{text-decoration:none;color:var(--fg)}
.note{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:.4rem 1.4rem 1rem;overflow-x:auto}
.note h1{font-size:1.6rem}.note h2{font-size:1.25rem}
.chips{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap;margin:.3rem 0}
.chip{display:inline-block;padding:.1rem .6rem;border-radius:99px;font-size:.8rem;border:1px solid var(--bd);background:var(--bg)}
.chip.learning,.chip.in-progress,.chip.tutorial{color:var(--warn);border-color:var(--warn)}.chip.practiced,.chip.mastered,.chip.completed{color:var(--ok);border-color:var(--ok)}.chip.overdue{color:var(--bad);border-color:var(--bad)}
.chip.plain{color:var(--mut);text-decoration:none}
.diff{font-weight:600;font-size:.85rem}.diff.easy{color:var(--ok)}.diff.medium{color:var(--warn)}.diff.hard{color:var(--bad)}
.st{font-size:.8rem;padding:.05rem .5rem;border-radius:6px;border:1px solid var(--bd);color:var(--mut)}.st.solved{color:var(--ok);border-color:var(--ok)}.st.attempted{color:var(--warn);border-color:var(--warn)}.st.revealed{color:var(--bad);border-color:var(--bad)}
.meter{display:inline-flex;gap:3px}.meter i{width:14px;height:8px;border-radius:2px;background:var(--bd)}.meter i.on{background:var(--ok)}
.btn{display:inline-block;padding:.45rem .9rem;border-radius:8px;border:1px solid var(--ac);background:var(--ac);color:#fff;text-decoration:none;cursor:pointer;font:inherit;font-size:.92rem}
.btn.small{padding:.2rem .6rem;font-size:.82rem}.btn.ghost{background:transparent;color:var(--ac)}.btn.go{background:var(--ok);border-color:var(--ok)}
.btn:disabled{opacity:.4;cursor:default}.row{display:flex;gap:.7rem;align-items:center;flex-wrap:wrap;margin-top:.7rem}
table{border-collapse:collapse;width:100%;margin:.6rem 0}th,td{border:1px solid var(--bd);padding:.35rem .6rem;text-align:left;vertical-align:top}th{background:var(--bg)}
table.plist{background:var(--card)}table.plist td,table.plist th{border-left:0;border-right:0}table.plist td.num{text-align:right;color:var(--mut)}table.plist tr:hover td{background:var(--bg)}
code{background:var(--bg);border:1px solid var(--bd);border-radius:5px;padding:0 .3rem;font-size:.9em}pre{background:var(--bg);border:1px solid var(--bd);border-radius:8px;padding:.8rem;overflow-x:auto}pre code{border:0;padding:0}
blockquote{margin:.8rem 0;padding:.2rem 1rem;border-left:3px solid var(--ac);color:var(--mut)}
.badge{font-size:.78rem;padding:.15rem .6rem;border-radius:99px;border:1px solid var(--bd)}.badge.on{color:var(--ok);border-color:var(--ok)}.badge.off{color:var(--warn);border-color:var(--warn)}
.events,.files,ul.plain{list-style:none;padding:0;margin:0;font-size:.88rem}.events li,ul.plain li{padding:.3rem 0;border-bottom:1px dashed var(--bd)}.events time{color:var(--mut)}
textarea,input.txt,#f-text,select{width:100%;background:var(--bg);color:var(--fg);border:1px solid var(--bd);border-radius:8px;padding:.5rem;font:inherit}textarea{margin-bottom:.5rem}
li.stepdone{color:var(--mut)}li.stepdone>label{text-decoration:line-through}#lab-content ol>li>label{margin-right:.4rem}
.stats{display:flex;gap:.8rem;flex-wrap:wrap;margin:.8rem 0}.stat{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:.6rem 1rem;min-width:130px}.stat.big{min-width:150px}
.stat b{font-size:1.5rem}.bar{height:6px;background:var(--bd);border-radius:3px;margin-top:.3rem;overflow:hidden}.bar i{display:block;height:100%}.bar i.easy{background:var(--ok)}.bar i.medium{background:var(--warn)}.bar i.hard{background:var(--bad)}
.filters{display:grid;grid-template-columns:2fr 1fr 1fr 1fr;gap:.6rem;margin:.8rem 0}@media(max-width:700px){.filters{grid-template-columns:1fr}}
.tabs{display:flex;gap:.3rem;border-bottom:1px solid var(--bd);margin:-.2rem 0 .8rem}.tab{background:none;border:0;border-bottom:2px solid transparent;color:var(--mut);padding:.5rem .8rem;cursor:pointer;font:inherit}.tab.on{color:var(--fg);border-bottom-color:var(--ac)}
.pane h1{font-size:1.5rem}.hint{background:var(--bg);border-left:3px solid var(--warn);padding:.3rem .8rem;margin:.6rem 0;border-radius:4px}
fieldset.part{border:1px solid var(--bd);border-radius:8px;margin:0 0 .8rem;padding:.6rem .8rem}fieldset.part legend{font-weight:600;padding:0 .3rem}
.opt{display:flex;gap:.5rem;align-items:flex-start;padding:.2rem 0;cursor:pointer}.mark{margin-left:.3rem}.mark.ok{color:var(--ok)}.mark.bad{color:var(--bad)}
.verdict{margin-top:.8rem;padding:.7rem .9rem;border-radius:8px;border:1px solid var(--bd);font-weight:600}.verdict.accepted{color:var(--ok);border-color:var(--ok)}.verdict.wrong{color:var(--bad);border-color:var(--bad)}
.ex{background:var(--bg);border:1px solid var(--bd);border-radius:10px;padding:.7rem .9rem;margin:.7rem 0}.ex h4{margin:.1rem 0 .3rem}
#toast{position:fixed;bottom:1rem;left:50%;transform:translateX(-50%);background:var(--fg);color:var(--bg);padding:.5rem 1rem;border-radius:8px;font-size:.9rem;z-index:10}
"""

JS = r"""
(function () {
  var body = document.body, page = body.dataset.page || "", slug = body.dataset.slug || "";
  var badge = document.getElementById("logstate");
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function toast(msg) {
    var t = document.getElementById("toast") || document.body.appendChild(Object.assign(document.createElement("div"), { id: "toast" }));
    t.textContent = msg; t.hidden = false; clearTimeout(t._h); t._h = setTimeout(function () { t.hidden = true; }, 4500);
  }
  function api(path, opts) {
    return fetch(path, opts).then(function (r) { return r.json().then(function (j) { if (!r.ok) { var e = new Error(j.error || r.status); e.data = j; throw e; } return j; }); });
  }
  function post(path, obj) { return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(obj) }); }
  function ping() {
    return api("/api/ping").then(function () {
      badge.textContent = "logging: on"; badge.className = "badge on"; badge.title = "Everything you do here is recorded in logs/"; return true;
    }).catch(function () {
      badge.textContent = "logging: off"; badge.className = "badge off"; badge.title = "Start the server: python tools/serve.py"; return false;
    });
  }
  function loadEvents() {
    var ul = document.getElementById("events");
    if (!ul) return;
    api("/api/events?limit=12&slug=" + encodeURIComponent(page === "home" ? "" : slug)).then(function (list) {
      ul.textContent = "";
      if (!list.length) ul.appendChild(el("li", "muted", "No activity yet."));
      list.forEach(function (e) {
        var li = el("li"); li.appendChild(el("time", "", (e.ts || "").slice(5, 16).replace("T", " "))); li.appendChild(el("b", "", " " + e.type + " "));
        li.appendChild(document.createTextNode([page === "home" ? e.slug : "", e.detail].filter(Boolean).join(": "))); ul.appendChild(li);
      });
    }).catch(function () {});
  }
  function logEvent(type, detail, silent) {
    return post("/api/log", { type: type, slug: slug, detail: detail || "" })
      .then(function () { loadEvents(); return true; })
      .catch(function () { if (!silent) toast("Not logged. Start the site with: python tools/serve.py"); return false; });
  }

  ping().then(function (on) {
    if (on) {
      loadEvents();
      var key = "pv:" + location.pathname;
      if (!sessionStorage.getItem(key)) { sessionStorage.setItem(key, "1"); logEvent("page_viewed", page, true); }
    }
  });

  /* ---- spaced repetition: live due/overdue, even when the page was built yesterday ---- */
  (function dueLive() {
    var t = new Date(); t.setHours(0, 0, 0, 0);
    function state(iso) {
      var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || ""); if (!m) return "";
      var d = new Date(+m[1], +m[2] - 1, +m[3]); return d < t ? "overdue" : (d.getTime() === t.getTime() ? "due" : "");
    }
    function paintChip(chip, st) {
      if (!chip) return;
      chip.textContent = st === "due" ? "due today" : (st === "overdue" ? "overdue" : "");
      chip.className = "duechip" + (st ? " chip " + (st === "due" ? "in-progress" : "overdue") : "");
    }
    [].slice.call(document.querySelectorAll(".card.concept")).forEach(function (card) { paintChip(card.querySelector(".duechip"), state(card.dataset.due)); });
    var rv = document.querySelector("main > .chips .rv");   /* concept page: one review date in the header row */
    if (rv) paintChip(rv.closest(".chips").querySelector(".duechip"), state(rv.dataset.due));
    var list = document.getElementById("due-list"); if (!list) return;
    var items = [].slice.call(document.querySelectorAll(".card.concept")).filter(function (c) { return state(c.dataset.due); })
      .sort(function (a, b) { return a.dataset.due < b.dataset.due ? -1 : 1; });
    list.textContent = "";
    items.forEach(function (c) {
      var st = state(c.dataset.due), li = el("li");
      li.appendChild(el("span", "chip " + (st === "due" ? "in-progress" : "overdue"), st === "due" ? "due today" : "overdue")); li.appendChild(document.createTextNode(" "));
      var a = el("a", "", c.dataset.name); a.href = "concepts/" + c.dataset.slug + ".html"; li.appendChild(a);
      li.appendChild(el("span", "muted small", "  review " + c.dataset.due));
      var pr = c.querySelector("a.btn:not(.ghost)"); if (pr) { var b = el("a", "btn small", "Practice"); b.href = pr.getAttribute("href"); li.appendChild(document.createTextNode(" ")); li.appendChild(b); }
      list.appendChild(li);
    });
    document.getElementById("due").hidden = !items.length;
  })();

  var sr = document.getElementById("save-reflection");
  if (sr) sr.addEventListener("click", function () {
    var ta = document.getElementById("reflection"), v = ta.value.trim();
    if (!v) return toast("Write something first.");
    logEvent("reflection", v).then(function (ok) { if (ok) { ta.value = ""; toast("Saved to your logs."); } });
  });

  /* ---- problems list filters ---- */
  if (page === "problems") {
    var fs = { t: document.getElementById("f-text"), d: document.getElementById("f-diff"), s: document.getElementById("f-status"), c: document.getElementById("f-concept") };
    function filter() {
      var shown = 0;
      [].slice.call(document.querySelectorAll("#plist tbody tr")).forEach(function (r) {
        var ok = (!fs.d.value || r.dataset.diff === fs.d.value) && (!fs.s.value || r.dataset.status === fs.s.value) &&
          (!fs.c.value || (" " + r.dataset.concepts + " ").indexOf(" " + fs.c.value + " ") >= 0) && (!fs.t.value || (r.dataset.text || "").indexOf(fs.t.value.toLowerCase()) >= 0);
        r.hidden = !ok; if (ok) shown++;
      });
      document.getElementById("none").hidden = shown > 0;
    }
    Object.keys(fs).forEach(function (k) { fs[k].addEventListener("input", filter); });
  }

  /* ---- problem page ---- */
  if (page === "problem") {
    var root = document.querySelector(".prob"), attempts = +root.dataset.attempts, status = root.dataset.status;
    var hintsShown = +root.dataset.hints, totalHints = +root.dataset.totalHints;
    var tabs = [].slice.call(document.querySelectorAll(".tab"));
    function openTab(name) { tabs.forEach(function (t) { t.classList.toggle("on", t.dataset.tab === name); }); ["desc", "hints", "sol"].forEach(function (n) { document.getElementById("pane-" + n).hidden = n !== name; }); }
    tabs.forEach(function (t) { t.addEventListener("click", function () { openTab(t.dataset.tab); }); });
    var hints = [].slice.call(document.querySelectorAll(".hint")), more = document.getElementById("more-hint");
    function paintHints() { hints.forEach(function (h, i) { h.hidden = i >= hintsShown; }); more.hidden = hintsShown >= totalHints || !totalHints; }
    paintHints();
    more.addEventListener("click", function () { hintsShown++; paintHints(); logEvent("problem_hint", "hint " + hintsShown, true); });

    var giveup = document.getElementById("giveup"), verdict = document.getElementById("verdict");
    function paintGiveup() { giveup.hidden = !(attempts > 0 && status !== "solved" && status !== "revealed"); }
    paintGiveup();

    function renderSolution(sol) {
      var box = document.getElementById("sol-body"); box.textContent = "";
      var main = el("div", "note-inline"); main.innerHTML = sol.html; box.appendChild(main);   /* html is rendered and escaped by the server */
      box.appendChild(el("h2", "", "Real-world examples"));
      (sol.examples || []).forEach(function (x) {
        var d = el("div", "ex"); d.appendChild(el("h4", "", x.title));
        var p1 = el("p"); p1.appendChild(el("b", "", "What happened. ")); p1.appendChild(document.createTextNode(x.what_happened || "")); d.appendChild(p1);
        var p2 = el("p"); p2.appendChild(el("b", "", "Why it matters here. ")); p2.appendChild(document.createTextNode(x.why_it_matters || "")); d.appendChild(p2);
        var p3 = el("p", "small muted"); p3.appendChild(document.createTextNode("Source: "));
        if (/^https:\/\//.test(x.url || "")) { var a = el("a", "", x.source_title || x.url); a.href = x.url; a.target = "_blank"; a.rel = "noopener noreferrer"; p3.appendChild(a); } else p3.appendChild(document.createTextNode(x.source_title || ""));
        if (x.accessed) p3.appendChild(document.createTextNode(" (accessed " + x.accessed + ")"));
        if (x.ref) p3.appendChild(document.createTextNode(". Notes in your references: " + x.ref));
        d.appendChild(p3); box.appendChild(d);
      });
      if ((sol.references || []).length) {
        var r = el("p", "small muted"); r.appendChild(document.createTextNode("References: " + sol.references.join(", "))); box.appendChild(r);
      }
      document.getElementById("sol-locked").hidden = true; box.hidden = false; document.getElementById("lock").textContent = "";
    }
    function loadSolution(switchTab) {
      return api("/api/solution?id=" + encodeURIComponent(slug)).then(function (sol) { renderSolution(sol); if (switchTab) openTab("sol"); }).catch(function () {});
    }
    if (status === "solved" || status === "revealed") loadSolution(false);

    function collect() {
      var ans = {}, any = false;
      [].slice.call(document.querySelectorAll("fieldset.part")).forEach(function (f) {
        var id = f.dataset.part, type = f.dataset.type;
        if (type === "choice") { var c = f.querySelector("input:checked"); if (c) { ans[id] = +c.value; any = true; } }
        else if (type === "multi") { var v = [].slice.call(f.querySelectorAll("input:checked")).map(function (i) { return +i.value; }); ans[id] = v; if (v.length) any = true; }
        else { var t = f.querySelector("input.txt").value.trim(); ans[id] = t; if (t) any = true; }
      });
      return any ? ans : null;
    }
    function paintMarks(results) {
      [].slice.call(document.querySelectorAll("fieldset.part")).forEach(function (f) {
        var m = f.querySelector(".mark"), r = results[f.dataset.part]; m.textContent = r === true ? "✓" : (r === false ? "✗" : ""); m.className = "mark" + (r === true ? " ok" : (r === false ? " bad" : ""));
      });
    }
    function addHistory(text) {
      var ul = document.getElementById("history"); var first = ul.firstChild; if (first && first.classList.contains("muted")) ul.removeChild(first);
      var li = el("li"); li.appendChild(el("time", "", new Date().toISOString().slice(5, 16).replace("T", " "))); li.appendChild(document.createTextNode(" " + text)); ul.insertBefore(li, ul.firstChild);
    }
    document.getElementById("submit-answer").addEventListener("click", function () {
      var ans = collect(); if (!ans) return toast("Answer at least one part first.");
      post("/api/judge", { problem: slug, answers: ans }).then(function (r) {
        attempts++; paintMarks(r.results || {}); verdict.hidden = false;
        verdict.className = "verdict " + (r.verdict === "accepted" ? "accepted" : "wrong");
        verdict.textContent = r.verdict === "accepted" ? "Accepted: " + r.passed + "/" + r.total + " parts correct" : "Wrong Answer: " + r.passed + "/" + r.total + " parts correct";
        addHistory(r.verdict + " " + r.passed + "/" + r.total);
        if (r.verdict === "accepted") { status = "solved"; renderSolution(r.solution); openTab("sol"); toast("Solved. Review the explanation and the real examples."); }
        paintGiveup(); loadEvents();
      }).catch(function (e) { toast(e.message === "Failed to fetch" ? "Not judged. Start the site with: python tools/serve.py" : "Error: " + e.message); });
    });
    giveup.addEventListener("click", function () {
      if (!confirm("Show the solution without solving it? This is logged, and the problem will not count as solved.")) return;
      post("/api/giveup", { problem: slug }).then(function (r) { status = "revealed"; renderSolution(r.solution); openTab("sol"); paintGiveup(); loadEvents(); })
        .catch(function (e) { toast("Error: " + e.message); });
    });
  }

  /* ---- lab page ---- */
  if (page === "lab") {
    var steps = [].slice.call(document.querySelectorAll(".tstep")), idx = 0;
    var back = document.getElementById("t-back"), next = document.getElementById("t-next"),
        start = document.getElementById("start-lab"), pos = document.getElementById("t-pos");
    function show() {
      steps.forEach(function (s, i) { s.hidden = i !== idx; });
      back.disabled = idx === 0; next.hidden = idx === steps.length - 1; start.hidden = idx !== steps.length - 1;
      pos.textContent = "Step " + (idx + 1) + " of " + steps.length;
    }
    if (!steps.length) { document.getElementById("tutorial-gate").hidden = true; document.getElementById("lab-body").hidden = false; }
    else {
      show();
      back.addEventListener("click", function () { idx = Math.max(0, idx - 1); show(); });
      next.addEventListener("click", function () { idx = Math.min(steps.length - 1, idx + 1); show(); });
      start.addEventListener("click", function () {
        logEvent("tutorial_completed", "").then(function () { return logEvent("lab_started", "", true); }).then(function () {
          document.getElementById("tutorial-gate").hidden = true; document.getElementById("lab-body").hidden = false; window.scrollTo(0, 0); loadEvents();
        });
      });
    }
    var key = "steps:" + slug, saved = {};
    try { saved = JSON.parse(localStorage.getItem(key) || "{}"); } catch (e) {}
    var stepSel = document.querySelector("#lab-content ol.steps") ? "#lab-content ol.steps > li" : "#lab-content ol > li";
    [].slice.call(document.querySelectorAll(stepSel)).forEach(function (li, i) {
      var n = i + 1, cb = document.createElement("input"), lab = document.createElement("label");
      cb.type = "checkbox"; cb.checked = !!saved[n]; li.classList.toggle("stepdone", cb.checked);
      lab.appendChild(cb); li.insertBefore(lab, li.firstChild);
      cb.addEventListener("change", function () {
        saved[n] = cb.checked; localStorage.setItem(key, JSON.stringify(saved)); li.classList.toggle("stepdone", cb.checked);
        logEvent(cb.checked ? "lab_step_done" : "lab_step_undone", "step " + n);
      });
    });
    document.getElementById("complete-lab").addEventListener("click", function () {
      var total = document.querySelectorAll(stepSel).length, done = Object.keys(saved).filter(function (k) { return saved[k]; }).length;
      if (done < total && !confirm("Only " + done + " of " + total + " steps are ticked. Mark the lab complete anyway?")) return;
      logEvent("lab_completed", done + " of " + total + " steps").then(function (ok) { if (ok) toast("Lab complete. Progress updated."); });
    });
  }
})();
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8", newline="\n")


def build():
    concepts, labs = parse_progress()
    for p in sorted((ROOT / "topics").glob("*.md")):
        concepts.setdefault(p.stem, dict(name=title_case(p.stem), status="new", mastery="0", last="-", review="", next="Run /study " + p.stem))
    events = load_events()
    problems = load_problems()
    states = problem_states(events)
    intro, steps = tutorial_parts()

    write(SITE / "style.css", CSS.strip() + "\n")
    write(SITE / "app.js", JS.strip() + "\n")
    write(SITE / "index.html", build_home(concepts, labs, events, problems, states))
    write(SITE / "problems.html", build_problems_index(problems, states, concepts))
    write(SITE / "tutorial.html", build_tutorial(intro, steps))
    pages = 3
    for slug, c in concepts.items():
        write(SITE / "concepts" / (slug + ".html"), build_concept(slug, c, labs, events, problems, states))
        pages += 1
    for p in problems:
        write(SITE / "problems" / (p["id"] + ".html"), build_problem(p, concepts, states, events))
        pages += 1
    for d in sorted((ROOT / "labs").iterdir()) if (ROOT / "labs").is_dir() else []:
        if d.is_dir() and (d / "README.md").exists():
            name = concepts.get(d.name, {}).get("name", title_case(d.name))
            write(SITE / "labs" / (d.name + ".html"), build_lab(d.name, name, intro, steps))
            pages += 1
    # remove pages of the retired free-text quiz, if an older build left them behind
    old = SITE / "quizzes"
    if old.is_dir():
        for f in old.glob("*.html"):
            f.unlink()
        try:
            old.rmdir()
        except OSError:
            pass
    return pages


if __name__ == "__main__":
    try:
        count = build()
        if "--verbose" in sys.argv:
            print("built %d pages into %s" % (count, SITE))
    except Exception as exc:  # never break a hook or the server
        print("build_site failed: %r" % (exc,), file=sys.stderr)
        sys.exit(0)
