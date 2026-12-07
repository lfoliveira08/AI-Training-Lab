#!/usr/bin/env python3
"""Serve the training site, judge problem answers, and record everything done on it.

    python tools/serve.py [port]        (default 8765, bound to 127.0.0.1 only)

Endpoints
  POST /api/log       tutorial, lab, reflection, hint and page events
  POST /api/judge     {problem, answers}: judges an attempt against problems/<id>.json.
                      Returns per-part results and, only when Accepted, the solution.
  POST /api/giveup    {problem}: reveals the solution after at least one attempt (logged, not counted as solved)
  GET  /api/solution?id=   solution of a problem the learner has solved or given up on (403 otherwise)
  GET  /api/events?slug=&limit=, GET /api/ping

Every accepted event is appended to logs/events.jsonl and logs/sessions/<today>.md ("## Web activity").
Solving a problem recomputes the mastery of its concepts in logs/progress.md and schedules the next
review (spaced repetition); a wrong attempt pulls the next review forward to tomorrow.

Security: localhost only; JSON content type required; Host and Origin checked; body size capped;
ids and types whitelisted; text sanitised. Answers and solutions never leave the server before they
are earned. The only file writes are inside logs/.
"""
import datetime
import json
import re
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site  # noqa: E402

ROOT = build_site.ROOT
SITE = build_site.SITE
LOGS = ROOT / "logs"
LOCK = threading.Lock()

TYPES = {
    "page_viewed", "tutorial_completed", "lab_started", "lab_step_done",
    "lab_step_undone", "lab_completed", "reflection", "problem_hint",
}
SLUG_RE = build_site.SLUG_RE
MAX_BODY = 4096
PORT = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 8765
ALLOWED_HOSTS = {"127.0.0.1:%d" % PORT, "localhost:%d" % PORT}
ALLOWED_ORIGINS = {"http://" + h for h in ALLOWED_HOSTS}


def clean(text, limit=500):
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(text)).strip()
    return text[:limit]


# ---------------------------------------------------------------- logs
def append_session(now, ev):
    path = LOGS / "sessions" / (now.date().isoformat() + ".md")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = path.read_text(encoding="utf-8") if path.exists() else "# Session %s\n" % now.date().isoformat()
    if "## Web activity" not in text:
        text = text.rstrip("\n") + "\n\n## Web activity\n"
    line = "- %s `%s`%s%s\n" % (
        now.strftime("%H:%M"), ev["type"],
        " " + ev["slug"] if ev["slug"] else "",
        (": " + ev["detail"]) if ev["detail"] else "",
    )
    path.write_text(text.rstrip("\n") + "\n" + line, encoding="utf-8", newline="\n")


def edit_progress(edit):
    """Apply edit(cells) -> bool to matching rows of logs/progress.md; rewrite the file if anything changed.
    Rows are split on '|' exactly as the dashboard expects; a legacy 6-column concept row gains the
    'Next review' column on the way."""
    path = LOGS / "progress.md"
    if not path.exists():
        return
    lines = path.read_text(encoding="utf-8").split("\n")
    changed = False
    for i, ln in enumerate(lines):
        if not ln.startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) == 6 and cells[1].startswith("topics/"):
            cells.insert(5, "")
        if edit(cells):
            lines[i] = "| " + " | ".join(cells) + " |"
            changed = True
    if changed:
        path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def update_labs(now, ev):
    """lab_started -> 'in progress' (only from 'ready...'); lab_completed -> 'completed' and the concept becomes 'practiced'."""
    if not ev["slug"] or ev["type"] not in ("lab_started", "lab_completed"):
        return
    today = now.date().isoformat()

    def edit(cells):
        if len(cells) >= 4 and cells[0] == "labs/" + ev["slug"]:
            if ev["type"] == "lab_started" and cells[2].startswith("ready"):
                cells[2], cells[3] = "in progress", today
                return True
            if ev["type"] == "lab_completed":
                cells[2], cells[3] = "completed", today
                return True
        elif ev["type"] == "lab_completed" and len(cells) >= 7 and cells[1] == "topics/%s.md" % ev["slug"] and cells[2] in ("new", "learning"):
            cells[2], cells[4] = "practiced", today
            return True
        return False

    edit_progress(edit)


def update_concepts_after_problem(now, problem, accepted):
    """Accepted: recompute mastery from solved problems (never lowered), set status, last studied and next review.
    Wrong: pull the next review forward to tomorrow."""
    today = now.date()
    problems = build_site.load_problems()
    states = build_site.problem_states(build_site.load_events())
    for concept in problem["concepts"]:
        mastery = build_site.concept_mastery(problems, states, concept)

        def edit(cells, concept=concept, mastery=mastery):
            if not (len(cells) >= 7 and cells[1] == "topics/%s.md" % concept):
                return False
            try:
                old = int(cells[3])
            except ValueError:
                old = 0
            if accepted:
                if mastery is None:
                    return False
                new = max(old, mastery)
                cells[3] = str(new)
                if new >= 5:
                    cells[2] = "mastered"
                elif new >= 3 and cells[2] in ("new", "learning"):
                    cells[2] = "practiced"
                elif cells[2] == "new":
                    cells[2] = "learning"
                cells[4] = today.isoformat()
                cells[5] = build_site.next_review(new, today)
                return True
            tomorrow = (today + datetime.timedelta(days=1)).isoformat()
            if not cells[5] or cells[5] > tomorrow:
                cells[5] = tomorrow
                return True
            return False

        edit_progress(edit)


def record(ev):
    now = datetime.datetime.now()
    ev = dict(ev, ts=now.isoformat(timespec="seconds"))
    with LOCK:
        LOGS.mkdir(exist_ok=True)
        with open(LOGS / "events.jsonl", "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
        if ev["type"] != "page_viewed":
            append_session(now, ev)
        update_labs(now, ev)
        if ev["type"] != "page_viewed":
            build_site.build()
    return ev


def read_events(slug, limit):
    out = [ev for ev in build_site.load_events() if not slug or ev.get("slug") == slug]
    return out[-limit:][::-1]


# ---------------------------------------------------------------- problems
def load_problem(pid):
    if not isinstance(pid, str) or not SLUG_RE.match(pid):
        return None
    try:
        data = json.loads((ROOT / "problems" / (pid + ".json")).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("id") == pid else None


def _number(text, base):
    text = str(text).strip()
    try:
        if base == 16:
            return int(text[2:] if text[:2].lower() == "0x" else text, 16) if re.fullmatch(r"(0[xX])?[0-9a-fA-F]{1,12}", text) else None
        return int(text) if re.fullmatch(r"-?\d{1,12}", text) else None
    except ValueError:
        return None


def judge_part(part, ans):
    t = part.get("type")
    if t == "choice":
        return isinstance(ans, int) and not isinstance(ans, bool) and ans == part.get("answer")
    if t == "multi":
        return (isinstance(ans, list) and all(isinstance(x, int) and not isinstance(x, bool) for x in ans)
                and sorted(set(ans)) == sorted(part.get("answer", [])))
    if t == "number":
        return isinstance(ans, str) and _number(ans, part.get("base", 10)) == part.get("answer")
    if t == "text":
        norm = re.sub(r"\s+", " ", str(ans)).strip().lower() if isinstance(ans, str) else None
        return norm is not None and norm in [re.sub(r"\s+", " ", str(a)).strip().lower() for a in part.get("accept", [])]
    return False


def solution_payload(problem):
    examples = []
    for x in problem.get("examples", []):
        if not isinstance(x, dict):
            continue
        url = str(x.get("url", ""))
        examples.append({
            "title": clean(x.get("title", ""), 200), "what_happened": clean(x.get("what_happened", ""), 1500),
            "why_it_matters": clean(x.get("why_it_matters", ""), 1500), "source_title": clean(x.get("source_title", ""), 300),
            "url": url if url.startswith("https://") and len(url) < 500 else "", "ref": clean(x.get("ref", ""), 200),
            "accessed": clean(x.get("accessed", ""), 20),
        })
    return {"html": build_site.md(str(problem.get("solution_md", ""))), "examples": examples,
            "references": [clean(r, 200) for r in problem.get("references", [])][:10]}


def judge(pid, answers):
    """Returns (response_dict, None) or (None, error)."""
    problem = load_problem(pid)
    if problem is None or not isinstance(answers, dict):
        return None, "unknown problem"
    parts = [p for p in problem.get("parts", []) if isinstance(p, dict)]
    results = {str(p["id"]): judge_part(p, answers.get(str(p["id"]))) for p in parts}
    passed, total = sum(results.values()), len(results)
    accepted = total > 0 and passed == total
    record({"type": "problem_submitted", "slug": pid, "detail": "%s %d/%d" % ("accepted" if accepted else "wrong", passed, total)})
    resp = {"verdict": "accepted" if accepted else "wrong", "results": results, "passed": passed, "total": total}
    now = datetime.datetime.now()
    if accepted:
        record({"type": "problem_accepted", "slug": pid, "detail": problem.get("title", "")[:100]})
        with LOCK:
            update_concepts_after_problem(now, problem, True)
            build_site.build()
        resp["solution"] = solution_payload(problem)
    else:
        with LOCK:
            update_concepts_after_problem(now, problem, False)
            build_site.build()
    return resp, None


def give_up(pid):
    problem = load_problem(pid)
    if problem is None:
        return None, "unknown problem"
    state = build_site.problem_states(build_site.load_events()).get(pid)
    if not state or state["attempts"] < 1:
        return None, "make at least one attempt first"
    record({"type": "problem_gave_up", "slug": pid, "detail": problem.get("title", "")[:100]})
    return {"solution": solution_payload(problem)}, None


# ---------------------------------------------------------------- http
class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(SITE), **kw)

    def log_message(self, fmt, *args):
        pass  # keep the console quiet; events go to logs/

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, code, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _host_ok(self):
        return self.headers.get("Host", "") in ALLOWED_HOSTS

    def do_GET(self):
        if not self._host_ok():
            return self._json(403, {"error": "bad host"})
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path == "/api/ping":
            return self._json(200, {"ok": True})
        if url.path == "/api/events":
            slug = (q.get("slug", [""])[0])[:61]
            if slug and not SLUG_RE.match(slug):
                return self._json(400, {"error": "bad slug"})
            try:
                limit = max(1, min(100, int(q.get("limit", ["20"])[0])))
            except ValueError:
                limit = 20
            return self._json(200, read_events(slug, limit))
        if url.path == "/api/solution":
            pid = q.get("id", [""])[0]
            problem = load_problem(pid)
            if problem is None:
                return self._json(404, {"error": "unknown problem"})
            state = build_site.problem_states(build_site.load_events()).get(pid)
            if not state or not (state["solved"] or state["revealed"]):
                return self._json(403, {"error": "solve the problem first"})
            return self._json(200, solution_payload(problem))
        if url.path.startswith("/api/"):
            return self._json(404, {"error": "not found"})
        self.path = url.path
        return super().do_GET()

    def _read_json(self):
        """Shared checks for every POST. Returns the parsed dict, or None after sending an error."""
        if not self._host_ok():
            self._json(403, {"error": "bad host"})
            return None
        origin = self.headers.get("Origin")
        if origin is not None and origin not in ALLOWED_ORIGINS:
            self._json(403, {"error": "bad origin"})
            return None
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            self._json(415, {"error": "json only"})
            return None
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, {"error": "bad length"})
            return None
        if length <= 0 or length > MAX_BODY:
            self._json(413, {"error": "bad size"})
            return None
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            data = None
        if not isinstance(data, dict):
            self._json(400, {"error": "bad json"})
            return None
        return data

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/log", "/api/judge", "/api/giveup"):
            return self._json(404, {"error": "not found"})
        data = self._read_json()
        if data is None:
            return
        if path == "/api/log":
            etype, slug = data.get("type"), data.get("slug", "")
            if etype not in TYPES or not isinstance(slug, str) or (slug and not SLUG_RE.match(slug)):
                return self._json(400, {"error": "bad event"})
            ev = record({"type": etype, "slug": slug, "detail": clean(data.get("detail", ""))})
            return self._json(200, {"ok": True, "ts": ev["ts"]})
        if path == "/api/judge":
            resp, err = judge(data.get("problem"), data.get("answers"))
        else:
            resp, err = give_up(data.get("problem"))
        if err:
            return self._json(400, {"error": err})
        return self._json(200, resp)


def main():
    build_site.build()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print("AI Training Lab on http://127.0.0.1:%d  (Ctrl+C to stop). Logging to %s" % (PORT, LOGS))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
