#!/usr/bin/env python3
"""Provider-agnostic study router (Anthropic, OpenAI, Gemini, or a mock for tests).

It does what CLAUDE.md asks of the orchestrator, without Claude Code:
  1. classify a request into a tier (quick / core / deep) and an agent,
  2. ground it in references/ and topics/ (keyword retrieval, done here, no provider tools needed),
  3. call the model configured for that tier in router.config.json,
  4. follow the ESCALATE rule (one tier up, or straight to deep),
  5. log the decision (logs/routing.md, logs/sessions/<today>.md, logs/progress.md).

Standard library only. API keys come from environment variables named in router.config.json.

  python tools/router.py route  "why does Modbus lack authentication?"          # classify only, no network
  python tools/router.py ask    "define MBAP header" --profile openai
  python tools/router.py study  "Purdue model levels" --save purdue-model       # writes topics/purdue-model.md
  python tools/router.py quiz   purdue-model --count 3                          # writes problems/*.json, then validates
  python tools/router.py ask    "..." --tier deep --dry-run                      # show prompt size and sources, no network
"""
import argparse
import datetime
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "router.config.json"
TIERS = ["quick", "core", "deep"]
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}$")

DEEP_WORDS = (
    "prove", "proof", "derive", "why does", "why do", "why is", "contradict", "synthes", "architecture",
    "threat model", "attack path", "security implication", "trade-off", "tradeoff", "across sources",
    "compare sources", "debug", "fails", "failed", "i still don't get", "i still do not get", "exam",
)
QUICK_WORDS = (
    "define", "definition", "what is", "what's", "what does", "meaning of", "glossary", "where in",
    "where is", "which page", "list the", "format", "summarize this section", "translate",
)
STOP = set(
    "the a an and or of to in on for with is are was were be been it this that these those what why how "
    "does do did can could should would i you we they he she as at by from about into than then there "
    "which who whom when where not no yes my your our their its".split()
)


# ----------------------------------------------------------------- config

class RouterError(Exception):
    pass


def load_config(path=CONFIG):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise RouterError("cannot read %s: %s" % (path, e))


def resolve(cfg, profile, tier):
    prof = cfg.get("profiles", {}).get(profile)
    if prof is None:
        raise RouterError("unknown profile '%s'. Available: %s" % (profile, ", ".join(cfg.get("profiles", {}))))
    spec = prof.get(tier)
    if not spec or not spec.get("provider"):
        raise RouterError("profile '%s' has no provider for tier '%s'" % (profile, tier))
    if not spec.get("model"):
        raise RouterError(
            "profile '%s', tier '%s': the model id is empty. Set it in router.config.json (provider '%s')."
            % (profile, tier, spec["provider"])
        )
    return spec["provider"], spec["model"]


# ----------------------------------------------------------------- classification

def classify(text):
    """Return (tier, agent, reason). Cheap, deterministic, no model call."""
    t = " " + text.lower().strip() + " "
    words = re.findall(r"[a-zà-ú0-9']+", t)
    deep = [w for w in DEEP_WORDS if w in t]
    quick = [w for w in QUICK_WORDS if w in t]
    if deep:
        return "deep", "tutor-deep", "reasoning signal: '%s'" % deep[0]
    if quick and len(words) <= 18:
        return "quick", "tutor-quick", "lookup signal: '%s'" % quick[0]
    return "core", "tutor-core", "default for a normal explanation"


def next_tier(tier, text=""):
    """ESCALATE rule: one tier up, or straight to deep for proofs, security or cross-source reasoning."""
    if tier == "deep":
        return None
    t = text.lower()
    if any(w in t for w in ("prove", "proof", "security", "synthes", "contradict", "across sources")):
        return "deep"
    return TIERS[TIERS.index(tier) + 1]


# ----------------------------------------------------------------- retrieval (grounding)

def _terms(text):
    return [w for w in re.findall(r"[a-zà-ú0-9]{3,}", text.lower()) if w not in STOP]


def _chunks(path):
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return
    heading, buf, size = "", [], 0
    for ln in lines:
        if ln.startswith("#"):
            heading = ln.lstrip("# ").strip()
        buf.append(ln)
        size += len(ln) + 1
        if size >= 1500 and not ln.strip():
            yield heading, "\n".join(buf).strip()
            buf, size = [], 0
    if buf and "".join(buf).strip():
        yield heading, "\n".join(buf).strip()


def corpus_files(root=ROOT):
    files = []
    for base in (root / "references" / "markdown", root / "topics"):
        if base.is_dir():
            files += sorted(p for p in base.rglob("*.md"))
    return files


def retrieve(query, k=6, root=ROOT, max_chars=12000):
    """Keyword (TF-IDF style) retrieval over references/markdown and topics. Returns [(path, heading, text, score)]."""
    q = set(_terms(query))
    if not q:
        return []
    docs = []
    for f in corpus_files(root):
        rel = f.relative_to(root).as_posix()
        for heading, text in _chunks(f):
            if text:
                docs.append((rel, heading, text, _terms(heading + " " + text), set(_terms(heading))))
    if not docs:
        return []
    n = len(docs)
    df = {}
    for _, _, _, toks, _ in docs:
        for term in set(toks):
            df[term] = df.get(term, 0) + 1
    scored = []
    for rel, heading, text, toks, htoks in docs:
        tf = {}
        for term in toks:
            if term in q:
                tf[term] = tf.get(term, 0) + 1
        if not tf:
            continue
        score = sum((1 + math.log(c)) * math.log(1 + n / df[term]) for term, c in tf.items())
        score += 2.0 * len(q & htoks)
        score *= 1 + 0.15 * len(tf)  # reward covering more query terms
        scored.append((score, rel, heading, text))
    scored.sort(key=lambda x: -x[0])
    out, total = [], 0
    for score, rel, heading, text in scored[:k]:
        if total + len(text) > max_chars:
            text = text[: max(0, max_chars - total)]
        if not text:
            break
        out.append((rel, heading, text, round(score, 2)))
        total += len(text)
    return out


# ----------------------------------------------------------------- prompts

def agent_prompt(agent, root=ROOT):
    f = root / ".claude" / "agents" / (agent + ".md")
    try:
        body = f.read_text(encoding="utf-8")
    except OSError:
        raise RouterError("agent file not found: %s" % f)
    if body.startswith("---"):
        parts = body.split("---", 2)
        body = parts[2] if len(parts) == 3 else body
    return body.strip()


PREAMBLE = (
    "You are running inside a provider-neutral router, not inside Claude Code. You have NO tools: you cannot read "
    "or write files, search, or browse. Everything you may use is in the user message (reference excerpts). "
    "Follow the role description below, but wherever it tells you to use a tool or write a file, instead put the "
    "content in your reply. Rules: ground answers in the excerpts and cite them as the given file path; if the "
    "excerpts do not cover the question, say so and label the answer 'general knowledge, not from your references'; "
    "never invent citations, page numbers, quotes, incidents or URLs. Reply in the language the learner writes in. "
    "If the question is beyond your tier, reply with a first line starting with the word ESCALATE and a short reason, "
    "and nothing else."
)


def build_user_message(question, excerpts):
    if excerpts:
        ctx = "\n\n".join("[source: %s | section: %s]\n%s" % (p, h or "-", t) for p, h, t, _ in excerpts)
    else:
        ctx = "(no relevant excerpts were found in references/ or topics/)"
    return "Reference excerpts:\n\n%s\n\n---\nLearner request:\n%s" % (ctx, question)


# ----------------------------------------------------------------- providers

def http_post_json(url, headers, body, timeout=120):
    req = urllib.request.Request(url, json.dumps(body).encode("utf-8"), headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _post_with_retry(post, url, headers, body, what):
    last = None
    for attempt in range(2):
        try:
            return post(url, headers, body)
        except urllib.error.HTTPError as e:
            code = e.code
            detail = ""
            try:
                detail = json.loads(e.read().decode("utf-8", "replace"))
                detail = (detail.get("error") or detail) if isinstance(detail, dict) else detail
                detail = detail.get("message") if isinstance(detail, dict) else str(detail)
            except Exception:
                pass
            last = "%s returned HTTP %d%s" % (what, code, (": " + str(detail)[:300]) if detail else "")
            if code in (429, 500, 502, 503, 529) and attempt == 0:
                time.sleep(2)
                continue
            break
        except (urllib.error.URLError, OSError, ValueError) as e:
            last = "%s request failed: %s" % (what, getattr(e, "reason", e))
            break
    raise RouterError(last)


def call_anthropic(key, model, system, user, max_tokens, post=http_post_json):
    r = _post_with_retry(
        post, "https://api.anthropic.com/v1/messages",
        {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        {"model": model, "max_tokens": max_tokens, "system": system, "messages": [{"role": "user", "content": user}]},
        "Anthropic",
    )
    return "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")


def call_openai(key, model, system, user, max_tokens, post=http_post_json):
    r = _post_with_retry(
        post, "https://api.openai.com/v1/chat/completions",
        {"Authorization": "Bearer " + key, "content-type": "application/json"},
        {"model": model, "max_completion_tokens": max_tokens,
         "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
        "OpenAI",
    )
    try:
        return r["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise RouterError("OpenAI returned an unexpected response shape")


def call_gemini(key, model, system, user, max_tokens, post=http_post_json):
    r = _post_with_retry(
        post, "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % urllib.request.quote(model, safe=""),
        {"x-goog-api-key": key, "content-type": "application/json"},
        {"systemInstruction": {"parts": [{"text": system}]},
         "contents": [{"role": "user", "parts": [{"text": user}]}],
         "generationConfig": {"maxOutputTokens": max_tokens}},
        "Gemini",
    )
    try:
        return "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError, TypeError):
        raise RouterError("Gemini returned no text (blocked or empty response)")


def call_mock(key, model, system, user, max_tokens, post=None):
    if model == "mock-quick" and "[force-escalate]" in user:
        return "ESCALATE: needs deeper reasoning (mock)"
    n = user.count("[source: ")
    return "[mock %s] answered with %d excerpt(s). Agent prompt chars: %d." % (model, n, len(system))


ADAPTERS = {"anthropic": call_anthropic, "openai": call_openai, "gemini": call_gemini, "mock": call_mock}


def call_model(cfg, provider, model, system, user, tier, post=http_post_json):
    if provider not in ADAPTERS:
        raise RouterError("unknown provider '%s'" % provider)
    key_env = cfg.get("providers", {}).get(provider, {}).get("key_env", "")
    key = os.environ.get(key_env, "") if key_env else ""
    if key_env and not key:
        raise RouterError("environment variable %s is not set (needed for provider '%s')" % (key_env, provider))
    max_tokens = int(cfg.get("max_output_tokens", {}).get(tier, 2000))
    fn = ADAPTERS[provider]
    return fn(key, model, system, user, max_tokens, post) if provider != "mock" else fn(key, model, system, user, max_tokens)


# ----------------------------------------------------------------- logging

def today():
    return datetime.date.today().isoformat()


def ensure_logs(root=ROOT):
    logs = root / "logs"
    if not (logs / "routing.md").exists() or not (logs / "progress.md").exists():
        tpl = root / "templates" / "logs"
        logs.mkdir(exist_ok=True)
        (logs / "sessions").mkdir(exist_ok=True)
        for name in ("routing.md", "progress.md"):
            if not (logs / name).exists() and (tpl / name).exists():
                shutil.copyfile(tpl / name, logs / name)
            elif not (logs / name).exists():
                (logs / name).write_text("", encoding="utf-8")
    (logs / "sessions").mkdir(parents=True, exist_ok=True)
    return logs


def _append(path, text):
    cur = path.read_text(encoding="utf-8") if path.exists() else ""
    if cur and not cur.endswith("\n"):
        cur += "\n"
    path.write_text(cur + text, encoding="utf-8")


def _cell(s):
    return re.sub(r"\s+", " ", str(s)).replace("|", "/").strip()


def log_route(root, concept, rtype, tier, agent, provider, model, escalated, note):
    logs = ensure_logs(root)
    row = "| %s | %s | %s | %s | %s (%s/%s) | %s | %s |\n" % (
        today(), _cell(concept)[:60], rtype, tier, agent, provider, model, "yes" if escalated else "no", _cell(note)[:160])
    _append(logs / "routing.md", row)
    return logs


def log_session(root, title, lines):
    logs = ensure_logs(root)
    f = logs / "sessions" / (today() + ".md")
    head = "" if f.exists() else "# Session %s\n" % today()
    _append(f, head + "\n## %s\n%s\n" % (title, "\n".join("- " + _cell(x) for x in lines)))


REVIEW_DAYS = {0: 1, 1: 1, 2: 3, 3: 7, 4: 14, 5: 30}


def upsert_concept(root, slug, name, next_step):
    """Add a concept row to logs/progress.md if the topic note is not listed yet (7-column format)."""
    logs = ensure_logs(root)
    f = logs / "progress.md"
    text = f.read_text(encoding="utf-8") if f.exists() else ""
    note = "topics/%s.md" % slug
    if note in text:
        return False
    d = datetime.date.today()
    row = "| %s | %s | learning | 0 | %s | %s | %s |" % (
        _cell(name), note, d.isoformat(), (d + datetime.timedelta(days=REVIEW_DAYS[0])).isoformat(), _cell(next_step))
    lines = text.splitlines()
    sep = next((i for i, ln in enumerate(lines) if re.match(r"^\|\s*-{3,}", ln)), None)
    if sep is None:
        lines += ["", "| Concept | Topic note | Status | Mastery | Last studied | Next review | Next step |",
                  "|---|---|---|---|---|---|---|", row]
    else:
        end = sep + 1
        while end < len(lines) and lines[end].startswith("|"):
            end += 1
        lines.insert(end, row)
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


# ----------------------------------------------------------------- core run

def run(question, cfg, profile, tier=None, agent=None, k=6, dry_run=False, root=ROOT, post=http_post_json, out=print):
    auto_tier, auto_agent, reason = classify(question)
    tier = tier or auto_tier
    agent = agent or (auto_agent if tier == auto_tier else {"quick": "tutor-quick", "core": "tutor-core", "deep": "tutor-deep"}[tier])
    excerpts = retrieve(question, k=k, root=root)
    out("Routing: %s -> %s (%s). Sources: %d excerpt(s)." % (reason if tier == auto_tier else "tier forced", agent, tier, len(excerpts)))
    for p, h, _, s in excerpts:
        out("  - %s  [%s]  score %s" % (p, h or "-", s))
    user = build_user_message(question, excerpts)
    escalated, answer, used = False, "", None
    seen = []
    while True:
        provider, model = resolve(cfg, profile, tier)
        system = PREAMBLE + "\n\n=== Role ===\n" + agent_prompt(agent, root)
        if dry_run:
            out("Dry run: would call %s/%s with %d chars of context. No request sent." % (provider, model, len(user) + len(system)))
            return dict(tier=tier, agent=agent, provider=provider, model=model, answer="", escalated=False, excerpts=excerpts)
        if provider != "mock":
            out("Sending the request and %d excerpt(s) from your local files to %s (%s)." % (len(excerpts), provider, model))
        answer = call_model(cfg, provider, model, system, user, tier, post=post)
        used = (provider, model)
        seen.append((tier, agent))
        if answer.strip().startswith("ESCALATE"):
            nt = next_tier(tier, question + " " + answer)
            if nt is None:
                break  # already at deep: show the agent's message as is
            out("%s replied ESCALATE (%s). Re-running on tier %s." % (agent, answer.strip().splitlines()[0][:100], nt))
            tier, escalated = nt, True
            agent = {"quick": "tutor-quick", "core": "tutor-core", "deep": "tutor-deep"}[nt]
            continue
        break
    return dict(tier=tier, agent=agent, provider=used[0], model=used[1], answer=answer, escalated=escalated,
                excerpts=excerpts, path=seen)


# ----------------------------------------------------------------- quiz (problem generation)

def next_problem_number(root):
    nums = []
    for f in (root / "problems").glob("*.json"):
        try:
            nums.append(int(json.loads(f.read_text(encoding="utf-8")).get("number", 0)))
        except (OSError, ValueError):
            pass
    return max(nums, default=0) + 1


def parse_json_array(text):
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S).strip()
    a, b = t.find("["), t.rfind("]")
    if a < 0 or b < a:
        raise RouterError("the model did not return a JSON array")
    try:
        data = json.loads(t[a:b + 1])
    except ValueError as e:
        raise RouterError("the model returned invalid JSON: %s" % e)
    if not isinstance(data, list):
        raise RouterError("the model did not return a JSON array")
    return data


def run_checker(root):
    r = subprocess.run([sys.executable, str(root / "tools" / "check_problems.py")], capture_output=True, text=True, cwd=str(root))
    return r.returncode, (r.stdout + r.stderr).strip()


def quiz(concept, count, cfg, profile, root=ROOT, post=http_post_json, out=print, check=run_checker):
    if not SLUG.match(concept) or not (root / "topics" / (concept + ".md")).exists():
        raise RouterError("concept '%s' needs a note at topics/%s.md" % (concept, concept))
    schema = agent_prompt("problem-setter", root)
    note = (root / "topics" / (concept + ".md")).read_text(encoding="utf-8")[:6000]
    cases = root / "references" / "markdown" / "real-world-cases.md"
    anchors = re.findall(r"(?m)^## (\S+)", cases.read_text(encoding="utf-8")) if cases.exists() else []
    excerpts = retrieve(concept.replace("-", " ") + " " + note[:300], k=8, root=root, max_chars=14000)
    start = next_problem_number(root)
    request = (
        "Write %d practice problems for the concept '%s' following the schema in your role description. Output ONLY a JSON "
        "array of problem objects, no prose. Start numbering at %d. Use only part types choice, multi, number or text. "
        "Every problem needs at least one example whose 'ref' is 'references/markdown/real-world-cases.md#<anchor>' "
        "with <anchor> chosen ONLY from this list: %s. If the list is empty or nothing fits, still include the example "
        "but you must say so in why_it_matters; never invent sources, incidents, numbers or URLs. 'concepts' must be "
        "[\"%s\"]. Topic note:\n%s"
        % (count, concept, start, ", ".join(anchors) or "(none)", concept, note)
    )
    tier = "core"
    provider, model = resolve(cfg, profile, tier)
    system = PREAMBLE + "\n\n=== Role ===\n" + schema
    user = build_user_message(request, excerpts)
    if provider != "mock":
        out("Sending the request and %d excerpt(s) from your local files to %s (%s)." % (len(excerpts), provider, model))
    answer = call_model(cfg, provider, model, system, user, tier, post=post)
    items = parse_json_array(answer)
    written = []
    for i, d in enumerate(items):
        if not isinstance(d, dict) or not SLUG.match(str(d.get("id", ""))):
            out("skipped item %d: missing or invalid id" % (i + 1))
            continue
        d["number"] = start + len(written)
        f = root / "problems" / (d["id"] + ".json")
        if f.exists():
            out("skipped %s: file already exists" % d["id"])
            continue
        f.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written.append(f)
    code, report = check(root)
    removed = []
    if code != 0:
        bad = {line.split(":", 1)[0].strip(" -") for line in report.splitlines() if ":" in line}
        for f in list(written):
            if f.stem in bad:
                f.unlink()
                written.remove(f)
                removed.append(f.stem)
    return dict(provider=provider, model=model, written=[f.stem for f in written], removed=removed,
                report=report if code != 0 else "OK")


# ----------------------------------------------------------------- CLI

def main(argv=None, post=http_post_json):
    ap = argparse.ArgumentParser(prog="router.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("route", "ask", "study"):
        p = sub.add_parser(name)
        p.add_argument("question")
        p.add_argument("--profile")
        p.add_argument("--tier", choices=TIERS)
        p.add_argument("--agent")
        p.add_argument("-k", type=int, default=6, help="number of reference excerpts")
        p.add_argument("--dry-run", action="store_true")
        if name == "study":
            p.add_argument("--save", metavar="SLUG", help="write the answer to topics/<slug>.md and add a progress row")
    q = sub.add_parser("quiz")
    q.add_argument("concept")
    q.add_argument("--count", type=int, default=3)
    q.add_argument("--profile")
    a = ap.parse_args(argv)

    try:
        cfg = load_config()
        profile = a.profile or os.environ.get("ROUTER_PROFILE") or cfg.get("default_profile", "claude")
        if a.cmd == "route":
            tier, agent, reason = classify(a.question)
            if a.tier:
                tier, agent, reason = a.tier, {"quick": "tutor-quick", "core": "tutor-core", "deep": "tutor-deep"}[a.tier], "tier forced"
            prov = ""
            try:
                prov = "%s/%s" % resolve(cfg, profile, tier)
            except RouterError as e:
                prov = "(not configured: %s)" % e
            print("Routing: %s -> %s (%s) via %s" % (reason, agent, tier, prov))
            return 0
        if a.cmd == "quiz":
            res = quiz(a.concept, a.count, cfg, profile, post=post)
            log_route(ROOT, a.concept, "practice problems", "core", "problem-setter", res["provider"], res["model"], False,
                      "router quiz: wrote %s; removed invalid %s" % (res["written"] or "none", res["removed"] or "none"))
            log_session(ROOT, "Router quiz: " + a.concept, [
                "Provider %s/%s wrote %d problem(s): %s" % (res["provider"], res["model"], len(res["written"]), ", ".join(res["written"]) or "none"),
                "Validator: %s" % res["report"][:200]])
            print("Wrote: %s" % (", ".join(res["written"]) or "nothing"))
            if res["removed"]:
                print("Removed (failed validation): %s" % ", ".join(res["removed"]))
            print("Validator: %s" % res["report"])
            print("Note: real-world examples can only cite entries already in references/markdown/real-world-cases.md. "
                  "Fetch and record new sources there before relying on them.")
            return 0 if res["written"] else 1
        res = run(a.question, cfg, profile, tier=a.tier, agent=a.agent, k=a.k, dry_run=a.dry_run, post=post)
        if a.dry_run:
            return 0
        print("\n" + res["answer"])
        rtype = "concept explanation" if a.cmd == "study" else "question"
        log_route(ROOT, a.question, rtype, res["tier"], res["agent"], res["provider"], res["model"], res["escalated"],
                  "router, profile %s; %d source excerpt(s)" % (profile, len(res["excerpts"])))
        entries = ["Request: %s" % a.question[:200],
                   "Routed to %s (%s) via %s/%s%s" % (res["agent"], res["tier"], res["provider"], res["model"], ", escalated" if res["escalated"] else ""),
                   "Sources: %s" % (", ".join(sorted({p for p, _, _, _ in res["excerpts"]})) or "none found (answer is general knowledge)")]
        if a.cmd == "study" and a.save:
            if not SLUG.match(a.save):
                raise RouterError("--save needs a lowercase-kebab-case slug")
            f = ROOT / "topics" / (a.save + ".md")
            if f.exists():
                print("topics/%s.md already exists: not overwritten (answer printed above)." % a.save)
            else:
                f.write_text(res["answer"].strip() + "\n", encoding="utf-8")
                upsert_concept(ROOT, a.save, a.save.replace("-", " ").capitalize(), "Run `router.py quiz %s` for practice problems" % a.save)
                entries.append("Saved topics/%s.md and added a progress row" % a.save)
                print("Saved topics/%s.md" % a.save)
        log_session(ROOT, "Router: " + a.question[:60], entries)
        return 0
    except RouterError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
