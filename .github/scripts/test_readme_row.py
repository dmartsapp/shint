#!/usr/bin/env python3
"""Tests for readme-row.py: one marked row changed, nothing else; a warning, never a failure.

    python3 .github/scripts/test_readme_row.py
"""
import base64
import contextlib
import importlib.util
import io
import json
import os
import sys
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("readme_row", os.path.join(HERE, "readme-row.py"))
rr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rr)

README = """# shint

| Line | Latest | Released | Supported |
|---|---|---|---|
| **4.7** | [v4.7.0](https://github.com/dmartsapp/shint/releases/tag/v4.7.0) | 2027-03-31 | yes | <!-- line v4.7 -->
| **4.6** | [v4.6.0](https://github.com/dmartsapp/shint/releases/tag/v4.6.0) | 2026-12-24 | until v4.8.0 | <!-- line v4.6 -->

Released v4.6.0 on 2026-12-24 - prose is not a row.
"""


def fake(readme=README, fail=None):
    sent = []

    def gh(args, stdin=None):
        if fail:
            raise RuntimeError(fail)
        if "-X" in args:
            sent.append(json.loads(stdin))
            return "{}"
        return json.dumps({"content": base64.b64encode(readme.encode()).decode(), "sha": "s1"})
    return gh, sent


def run(env, gh):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        status = rr.main(dict({"REPO": "dmartsapp/shint", "TODAY": "2027-01-02"}, **env), gh=gh)
    return status, out.getvalue()


class Row(unittest.TestCase):
    def test_only_the_lines_row_changes(self):
        gh, sent = fake()
        status, out = run({"TAG": "v4.6.1"}, gh)
        self.assertEqual(status, 0, out)
        new = base64.b64decode(sent[0]["content"]).decode()
        self.assertIn("| **4.6** | [v4.6.1](https://github.com/dmartsapp/shint/releases/tag/v4.6.1) | 2027-01-02 | until v4.8.0 | <!-- line v4.6 -->", new)
        self.assertIn("[v4.7.0](https://github.com/dmartsapp/shint/releases/tag/v4.7.0) | 2027-03-31", new)
        self.assertIn("Released v4.6.0 on 2026-12-24 - prose is not a row.", new)
        self.assertEqual(sent[0]["branch"], "main")
        self.assertEqual(sent[0]["sha"], "s1")
        self.assertEqual(sent[0]["message"], "README: the v4.6 row - v4.6.1, released 2027-01-02")
        self.assertEqual(len(new.splitlines()), len(README.splitlines()))

    def test_the_other_line(self):
        gh, sent = fake()
        run({"TAG": "v4.7.1"}, gh)
        new = base64.b64decode(sent[0]["content"]).decode()
        self.assertIn("[v4.7.1](https://github.com/dmartsapp/shint/releases/tag/v4.7.1) | 2027-01-02", new)
        self.assertIn("[v4.6.0](https://github.com/dmartsapp/shint/releases/tag/v4.6.0) | 2026-12-24", new)

    def test_a_rerun_changes_nothing(self):
        gh, sent = fake(README.replace("v4.6.0", "v4.6.1").replace("2026-12-24 | until", "2027-01-02 | until"))
        status, out = run({"TAG": "v4.6.1"}, gh)
        self.assertEqual((status, sent), (0, []))
        self.assertIn("already says v4.6.1", out)

    def test_warnings_never_fail_the_release(self):
        for readme, fragment in ((README.replace("<!-- line v4.6 -->", ""), "has 0 rows marked `<!-- line v4.6 -->`"),
                                 (README + "| x | v4.6.0 | <!-- line v4.6 -->\n", "has 2 rows marked")):
            gh, sent = fake(readme)
            status, out = run({"TAG": "v4.6.1"}, gh)
            self.assertEqual((status, sent), (0, []))
            self.assertIn("::warning title=README row::", out)
            self.assertIn(fragment, out)
        status, out = run({"TAG": "v4.6.1"}, fake(fail="HTTP 403: Resource not accessible")[0])
        self.assertEqual(status, 0)
        self.assertIn("was not changed (HTTP 403", out)
        status, out = run({"TAG": "v4.6.1-rc.1"}, fake()[0])
        self.assertEqual(status, 0)
        self.assertIn("is not vX.Y.Z", out)


if __name__ == "__main__":
    unittest.main()
