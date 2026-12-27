#!/usr/bin/env python3
"""Tests for notify-gate.py:  python3 .github/scripts/test_notify_gate.py"""
import contextlib
import importlib.util
import io
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("notify_gate", os.path.join(HERE, "notify-gate.py"))
ng = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ng)

ENV = {"RC": "v4.6.1-rc.2", "TAG": "v4.6.1", "REPO": "dmartsapp/shint", "RUN_ID": "7", "SERVER_URL": "https://github.com",
       "DRAFT_URL": "https://example/draft", "SLACK_WEBHOOK_URL": "https://hooks.invalid/secret-abc"}
RELEASES = '[{"tagName": "v4.7.0"}, {"tagName": "v4.6.0"}, {"tagName": "v4.5.2"}]'


class Gate(unittest.TestCase):
    def setUp(self):
        self.posted, self.answer = [], True
        self.gh, self.post = ng.gh, ng.notify_slack.post
        ng.notify_slack.post = lambda url, payload: self.posted.append((url, payload)) or self.answer
        self.addCleanup(lambda: (setattr(ng, "gh", self.gh), setattr(ng.notify_slack, "post", self.post)))

    def fake(self, result="PASS", releases=RELEASES):
        def gh(*args):
            if args[:2] == ("release", "list"):
                return releases
            if result is None:
                raise RuntimeError("no assets match")
            with open(os.path.join(args[args.index("--dir") + 1], args[args.index("--pattern") + 1]), "w") as f:
                f.write('{"verdict": {"result": "%s"}}' % result)
            return ""
        ng.gh = gh

    def go(self, gate, **env):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ng.main(["x", gate], dict(ENV, **env)), 0)
        text = self.posted[-1][1]["attachments"][0]["blocks"][0]["text"]["text"] if self.posted else ""
        return text, out.getvalue()

    def test_gate_1(self):
        self.fake()
        text, _ = self.go("1")
        self.assertEqual(self.posted[0][1]["text"], "Waiting for you: Gate 1, shint v4.6.1-rc.2")
        self.assertIn("Approving publishes the pre-release.", text)
        self.assertIn("<https://github.com/dmartsapp/shint/actions/runs/7|approve>", text)
        self.assertIn("<https://example/draft|draft release>", text)
        self.assertIn("compare/v4.6.0...v4.6.1-rc.2|changes since v4.6.0>", text)      # not a newer line's release

    def test_gate_2_says_what_the_assurance_report_found(self):
        for result in ("PASS", "FAIL"):
            self.fake(result)
            text, _ = self.go("2")
            self.assertIn("Approving publishes *v4.6.1 to everyone*, from v4.6.1-rc.2's own files.", text)
            self.assertIn("says *%s*" % result, text)
            self.assertIn("/releases/tag/v4.6.1-rc.2|pre-release>", text)

    def test_what_cannot_be_read_is_left_out(self):
        self.fake(None, releases="not json")
        text, _ = self.go("2")
        self.assertIn("could not be read: look at it first", text)
        self.assertNotIn("changes since", text)

    def test_slack_down_or_no_webhook_never_fails_and_never_prints_it(self):
        self.fake()
        self.answer = False
        _, out = self.go("1")
        self.assertIn("::warning title=Slack::", out)
        self.assertNotIn("secret-abc", out)
        self.posted.clear()
        _, out = self.go("1", SLACK_WEBHOOK_URL="")
        self.assertEqual(self.posted, [])
        self.assertIn("::notice title=Slack::", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
