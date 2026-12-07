#!/usr/bin/env python3
"""Stop hook: block the end of a turn if study artifacts changed but logs were not updated.

Study artifacts: topics/*.md, labs/**, problems/*.json, references/INDEX.md (visible files only).
Required logs, each modified after the newest artifact:
  logs/routing.md, logs/progress.md, logs/sessions/<today>.md

Blocks at most once per stop (stop_hook_active guard) so it can never loop.
"""
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

TOLERANCE = 1.0  # seconds of mtime slack


def newest(paths):
    best = 0.0
    for p in paths:
        try:
            best = max(best, p.stat().st_mtime)
        except OSError:
            pass
    return best


def visible_files(root):
    if not root.is_dir():
        return []
    return [
        p for p in root.rglob("*")
        if p.is_file() and not any(part.startswith(".") or part == "__pycache__" for part in p.relative_to(root).parts)
    ]


def invalid_problems(project):
    """Run tools/check_problems.py; return its report if any problem file is invalid."""
    checker = project / "tools" / "check_problems.py"
    if not checker.is_file() or not (project / "problems").is_dir():
        return ""
    try:
        r = subprocess.run([sys.executable, str(checker)], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode != 0 else ""


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    if data.get("stop_hook_active"):
        return 0

    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    if not (project / "logs").is_dir():
        return 0

    artifacts = visible_files(project / "topics") + visible_files(project / "labs") + visible_files(project / "problems")
    index = project / "references" / "INDEX.md"
    if index.is_file():
        artifacts.append(index)
    latest = newest(artifacts)

    today = datetime.date.today().isoformat()
    required = {
        "logs/routing.md": project / "logs" / "routing.md",
        "logs/progress.md": project / "logs" / "progress.md",
        f"logs/sessions/{today}.md": project / "logs" / "sessions" / f"{today}.md",
    }
    stale = []
    if latest > 0.0:  # no study files yet: nothing to log
        for label, path in required.items():
            if newest([path]) + TOLERANCE < latest:
                stale.append(label)

    reasons = []
    if stale:
        reasons.append(
            "Study files (topics/, labs/ or references/INDEX.md) changed after these logs were last updated: "
            + ", ".join(stale)
            + ". Per CLAUDE.md, update them now: a routing row in logs/routing.md, the day's entry in "
            "logs/sessions/, and the concept row in logs/progress.md. If nothing needs logging, say why and stop."
        )

    bad = invalid_problems(project)
    if bad:
        reasons.append(
            "problems/ has invalid problem files, which would break the website or the judge. Fix them (see "
            ".claude/agents/problem-setter.md for the schema) and rerun python tools/check_problems.py. Report: " + bad[:900]
        )

    if not reasons:
        return 0
    print(json.dumps({"decision": "block", "reason": " ALSO: ".join(reasons)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
