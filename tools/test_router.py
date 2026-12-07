#!/usr/bin/env python3
"""Offline tests for tools/router.py (no network, no API keys). Run: python tools/test_router.py"""
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import router  # noqa: E402

REAL = Path(__file__).resolve().parent.parent


def make_project(tmp):
    root = Path(tmp)
    (root / "references" / "markdown").mkdir(parents=True)
    (root / "topics").mkdir()
    (root / "problems").mkdir()
    (root / ".claude" / "agents").mkdir(parents=True)
    (root / "templates" / "logs" / "sessions").mkdir(parents=True)
    for n in ("tutor-quick", "tutor-core", "tutor-deep", "problem-setter"):
        (root / ".claude" / "agents" / (n + ".md")).write_text("---\nname: %s\nmodel: x\n---\nRole text for %s." % (n, n), encoding="utf-8")
    for n in ("routing.md", "progress.md"):
        shutil_copy = (REAL / "templates" / "logs" / n).read_text(encoding="utf-8")
        (root / "templates" / "logs" / n).write_text(shutil_copy, encoding="utf-8")
    (root / "references" / "markdown" / "modbus.md").write_text(
        "# Modbus\n\n## Security\n\nModbus TCP has no authentication or encryption. Port 502 carries the MBAP header.\n\n"
        "## Cooking\n\nBoil pasta in salted water for ten minutes.\n", encoding="utf-8")
    (root / "topics" / "purdue.md").write_text("# Purdue\n\nLevels 0 to 5 and the DMZ between level 3 and 4.\n", encoding="utf-8")
    return root


class ClassifyTests(unittest.TestCase):
    def test_tiers(self):
        self.assertEqual(router.classify("define MBAP header")[0], "quick")
        self.assertEqual(router.classify("Explain how the Purdue model separates networks in a plant")[0], "core")
        self.assertEqual(router.classify("Why does Modbus lack authentication and what is the security implication?")[0], "deep")
        self.assertEqual(router.classify("I still don't get unit ids")[0], "deep")

    def test_long_lookup_word_is_not_quick(self):
        long_q = "what is the way that the whole plant network is arranged across all the buildings and the control rooms and the offices"
        self.assertNotEqual(router.classify(long_q)[0], "quick")

    def test_next_tier(self):
        self.assertEqual(router.next_tier("quick"), "core")
        self.assertEqual(router.next_tier("core"), "deep")
        self.assertEqual(router.next_tier("quick", "please prove it"), "deep")
        self.assertIsNone(router.next_tier("deep"))


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.cfg = router.load_config(REAL / "router.config.json")

    def test_every_agent_has_a_known_tier_and_agent_file(self):
        for agent, tier in self.cfg["agents"].items():
            self.assertIn(tier, router.TIERS)
            self.assertTrue((REAL / ".claude" / "agents" / (agent + ".md")).exists(), agent)

    def test_claude_profile_resolves(self):
        self.assertEqual(router.resolve(self.cfg, "claude", "core")[0], "anthropic")

    def test_empty_model_is_a_clear_error(self):
        with self.assertRaises(router.RouterError) as cm:
            router.resolve(self.cfg, "openai", "core")
        self.assertIn("router.config.json", str(cm.exception))

    def test_unknown_profile(self):
        with self.assertRaises(router.RouterError):
            router.resolve(self.cfg, "nope", "core")

    def test_providers_declared_for_every_profile(self):
        for name, prof in self.cfg["profiles"].items():
            for t in router.TIERS:
                self.assertIn(prof[t]["provider"], self.cfg["providers"], (name, t))
                self.assertIn(prof[t]["provider"], router.ADAPTERS)


class RetrievalTests(unittest.TestCase):
    def test_ranks_relevant_chunk_first_and_skips_unrelated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_project(tmp)
            hits = router.retrieve("does Modbus have authentication", root=root)
            self.assertTrue(hits)
            self.assertEqual(hits[0][0], "references/markdown/modbus.md")
            self.assertIn("authentication", hits[0][2])
            self.assertEqual(router.retrieve("zebra quantum", root=root), [])

    def test_empty_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(router.retrieve("the a of", root=make_project(tmp)), [])


class RunTests(unittest.TestCase):
    def setUp(self):
        self.cfg = router.load_config(REAL / "router.config.json")
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_project(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_q(self, q, **kw):
        return router.run(q, self.cfg, "mock", root=self.root, out=lambda *_: None, **kw)

    def test_mock_call_uses_excerpts_and_agent_prompt(self):
        r = self.run_q("define Modbus authentication")
        self.assertEqual((r["tier"], r["agent"]), ("quick", "tutor-quick"))
        self.assertIn("1 excerpt", r["answer"].replace("excerpt(s)", "excerpt"))
        self.assertFalse(r["escalated"])

    def test_escalate_goes_up_one_tier(self):
        r = self.run_q("define Modbus [force-escalate]")
        self.assertTrue(r["escalated"])
        self.assertEqual(r["tier"], "core")
        self.assertIn("mock-core", r["answer"])

    def test_dry_run_sends_nothing(self):
        r = self.run_q("define Modbus", dry_run=True)
        self.assertEqual(r["answer"], "")

    def test_forced_tier_picks_matching_agent(self):
        self.assertEqual(self.run_q("anything", tier="deep")["agent"], "tutor-deep")

    def test_escalate_at_deep_is_shown_not_looped(self):
        def post(*a, **k):
            return {"content": [{"type": "text", "text": "ESCALATE: cannot"}]}
        cfg = json.loads(json.dumps(self.cfg))
        cfg["profiles"]["claude"]["deep"]["model"] = "m"
        os.environ["ANTHROPIC_API_KEY"] = "test-key"
        try:
            r = router.run("prove it", cfg, "claude", root=self.root, out=lambda *_: None, post=post)
        finally:
            del os.environ["ANTHROPIC_API_KEY"]
        self.assertTrue(r["answer"].startswith("ESCALATE"))
        self.assertEqual(r["tier"], "deep")


class ProviderTests(unittest.TestCase):
    def test_anthropic_request_and_parse(self):
        seen = {}

        def post(url, headers, body):
            seen.update(url=url, headers=headers, body=body)
            return {"content": [{"type": "text", "text": "hello"}, {"type": "other"}]}
        out = router.call_anthropic("K", "m1", "sys", "usr", 100, post)
        self.assertEqual(out, "hello")
        self.assertEqual(seen["headers"]["x-api-key"], "K")
        self.assertEqual(seen["body"]["system"], "sys")
        self.assertEqual(seen["body"]["max_tokens"], 100)

    def test_openai_request_and_parse(self):
        seen = {}

        def post(url, headers, body):
            seen.update(url=url, headers=headers, body=body)
            return {"choices": [{"message": {"content": "hi"}}]}
        self.assertEqual(router.call_openai("K", "m2", "sys", "usr", 50, post), "hi")
        self.assertEqual(seen["headers"]["Authorization"], "Bearer K")
        self.assertEqual(seen["body"]["messages"][0], {"role": "system", "content": "sys"})
        self.assertIn("max_completion_tokens", seen["body"])

    def test_gemini_request_and_parse(self):
        seen = {}

        def post(url, headers, body):
            seen.update(url=url, headers=headers, body=body)
            return {"candidates": [{"content": {"parts": [{"text": "a"}, {"text": "b"}]}}]}
        self.assertEqual(router.call_gemini("K", "g/1", "sys", "usr", 10, post), "ab")
        self.assertIn("models/g%2F1:generateContent", seen["url"])
        self.assertEqual(seen["headers"]["x-goog-api-key"], "K")
        self.assertEqual(seen["body"]["systemInstruction"]["parts"][0]["text"], "sys")

    def test_gemini_empty_response_is_an_error(self):
        with self.assertRaises(router.RouterError):
            router.call_gemini("K", "m", "s", "u", 10, lambda *a: {"candidates": []})

    def test_http_error_does_not_leak_key(self):
        def post(url, headers, body):
            raise urllib.error.HTTPError(url, 401, "no", {}, io.BytesIO(b'{"error": {"message": "bad key"}}'))
        with self.assertRaises(router.RouterError) as cm:
            router.call_openai("SECRET-KEY-123", "m", "s", "u", 10, post)
        self.assertIn("401", str(cm.exception))
        self.assertNotIn("SECRET-KEY-123", str(cm.exception))

    def test_missing_key_is_a_clear_error(self):
        cfg = router.load_config(REAL / "router.config.json")
        os.environ.pop("OPENAI_API_KEY", None)
        with self.assertRaises(router.RouterError) as cm:
            router.call_model(cfg, "openai", "m", "s", "u", "core")
        self.assertIn("OPENAI_API_KEY", str(cm.exception))


class LoggingTests(unittest.TestCase):
    def test_rows_and_progress_upsert(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_project(tmp)
            router.log_route(root, "define | pipe", "question", "quick", "tutor-quick", "mock", "mock-quick", False, "note")
            routing = (root / "logs" / "routing.md").read_text(encoding="utf-8")
            row = [l for l in routing.splitlines() if l.startswith("| 20")][0]
            self.assertEqual(len(row.strip().strip("|").split("|")), 7)
            self.assertNotIn("define | pipe", row)
            self.assertTrue(router.upsert_concept(root, "new-topic", "New topic", "next"))
            self.assertFalse(router.upsert_concept(root, "new-topic", "New topic", "next"))
            prog = (root / "logs" / "progress.md").read_text(encoding="utf-8")
            rows = [l for l in prog.splitlines() if "topics/new-topic.md" in l]
            self.assertEqual(len(rows), 1)
            self.assertEqual(len(rows[0].strip().strip("|").split("|")), 7)
            self.assertLess(prog.index("topics/new-topic.md"), prog.index("## Labs"))
            router.log_session(root, "T", ["a", "b"])
            self.assertIn("## T", (root / "logs" / "sessions" / (router.today() + ".md")).read_text(encoding="utf-8"))


class QuizTests(unittest.TestCase):
    def test_parse_fenced_json(self):
        self.assertEqual(router.parse_json_array('```json\n[{"a":1}]\n```'), [{"a": 1}])
        with self.assertRaises(router.RouterError):
            router.parse_json_array("no json here")

    def test_quiz_writes_renumbers_and_removes_invalid(self):
        cfg = router.load_config(REAL / "router.config.json")
        cfg = json.loads(json.dumps(cfg))
        cfg["profiles"]["claude"]["core"]["model"] = "m"
        good = {"id": "good-one", "number": 99, "title": "T"}
        bad = {"id": "bad-one", "number": 100, "title": "T"}
        weird = {"id": "../escape", "title": "T"}
        reply = json.dumps([good, bad, weird])
        with tempfile.TemporaryDirectory() as tmp:
            root = make_project(tmp)
            (root / "problems" / "old.json").write_text(json.dumps({"id": "old", "number": 7}), encoding="utf-8")
            msgs = []

            def post(url, headers, body):
                return {"content": [{"type": "text", "text": reply}]}

            def check(_root):
                return 1, "1 problem(s) found:\n - bad-one: missing something"
            os.environ["ANTHROPIC_API_KEY"] = "k"
            try:
                res = router.quiz("purdue", 3, cfg, "claude", root=root, post=post, out=msgs.append, check=check)
            finally:
                del os.environ["ANTHROPIC_API_KEY"]
            self.assertEqual(res["written"], ["good-one"])
            self.assertEqual(res["removed"], ["bad-one"])
            self.assertFalse((root / "problems" / "bad-one.json").exists())
            self.assertFalse((root.parent / "escape.json").exists())
            self.assertEqual(json.loads((root / "problems" / "good-one.json").read_text(encoding="utf-8"))["number"], 8)

    def test_quiz_needs_a_topic_note(self):
        cfg = router.load_config(REAL / "router.config.json")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(router.RouterError):
                router.quiz("missing", 1, cfg, "mock", root=make_project(tmp))


if __name__ == "__main__":
    unittest.main(verbosity=1)
