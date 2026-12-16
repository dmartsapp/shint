#!/usr/bin/env python3
"""Tests for rc-notes.py: the parts on their own, and end to end in a throw-away repository
with rc tags.

    python3 .github/scripts/test_rc_notes.py
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "rc-notes.py")
spec = importlib.util.spec_from_file_location("rc_notes", SCRIPT)
rc_notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc_notes)

ISSUE = "https://github.com/o/r/issues/"


def changelog(*entries, tag="v1.2.0"):
    return "# Changelog\n\n## %s - unreleased\n\n%s\n\n## v1.1.0 - 2026-01-01\n\n- **Old.** Not this release.\n" % (tag, "\n".join(entries))


A = "- **New: disk ([#85](%s85)).** Measures a disk." % ISSUE
A2 = "- **New: disk, faster ([#85](%s85)).** Measures a disk, quickly." % ISSUE
B = "- **Windows clock.** Microseconds."
C = "- Release process: **logs are kept.** Beside the report."
D = "- **Escaping.** Every field."


class Parts(unittest.TestCase):
    def test_section_and_entries(self):
        lines = rc_notes.section(changelog(A, B + "\n  - a sub-item", C), "v1.2.0")
        got = rc_notes.entries(lines)
        self.assertEqual(got, [A, B + "\n  - a sub-item", C])
        self.assertIsNone(rc_notes.section(changelog(A), "v9.9.9"))

    def test_an_entry_is_the_same_by_issue_title_or_text(self):
        self.assertTrue(rc_notes.same(A, A2))  # same issue, title reworded
        self.assertTrue(rc_notes.same(B, "- **Windows clock.** Microseconds, now everywhere."))  # same title
        self.assertFalse(rc_notes.same(B, C))

    def test_lineage(self):
        rcs = [("v1.2.0-rc.1", [A, B]), ("v1.2.0-rc.2", [A, B, C]), ("v1.2.0-rc.3", [A2, C, D])]
        items, dropped = rc_notes.lineage(rcs)
        self.assertEqual([(e, first, upd) for e, first, upd in items],
                         [(A2, "v1.2.0-rc.1", ["v1.2.0-rc.3"]), (C, "v1.2.0-rc.2", []), (D, "v1.2.0-rc.3", [])])
        self.assertEqual(dropped, [B])


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.com"], ["config", "user.name", "t"],
                     ["config", "commit.gpgsign", "false"], ["config", "tag.gpgsign", "false"]):
            self.git(*args)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.dir, check=True, capture_output=True, text=True).stdout

    def commit(self, text, tag=None):
        with open(os.path.join(self.dir, "CHANGELOG.md"), "w") as f:
            f.write(text)
        self.git("add", "CHANGELOG.md")
        self.git("commit", "-q", "--allow-empty", "-m", "x")
        if tag:
            self.git("tag", "-a", tag, "-m", tag)

    def run_it(self, rc, *extra):
        r = subprocess.run([sys.executable, SCRIPT, rc, *extra], cwd=self.dir, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_the_first_rc_is_all_new(self):
        self.commit(changelog(A, B))
        out = self.run_it("v1.2.0-rc.1")
        self.assertIn("### What's new in v1.2.0-rc.1", out)
        self.assertIn("rc.1 is the first release candidate of v1.2.0", out)
        self.assertEqual(out.count(A), 1)
        self.assertNotIn("so far", out)

    def test_a_later_rc_says_what_is_new_and_which_rc_brought_each_change(self):
        self.commit(changelog(A, B), "v1.2.0-rc.1")
        self.commit(changelog(A, B, C), "v1.2.0-rc.2")
        self.git("tag", "-a", "v1.1.0-rc.7", "-m", "another release's rc")  # not this release's
        self.commit(changelog(A2, C, D))  # rc.3, being built: B dropped, A reworded, D new
        out = self.run_it("v1.2.0-rc.3", "--repo-url", "https://github.com/o/r")
        new, total = out.split("### Everything in v1.2.0 so far")
        self.assertIn("### What's new in v1.2.0-rc.3", new)
        self.assertIn("Since v1.2.0-rc.2:", new)
        self.assertIn(D, new)
        self.assertNotIn(C, new)
        self.assertIn("Updated since rc.2:\n\n" + A2, new)
        self.assertIn("No longer in the release since rc.2: **Windows clock.**", new)
        self.assertIn("https://github.com/o/r/compare/v1.2.0-rc.2...v1.2.0-rc.3", new)
        groups = total.split("#### ")[1:]
        self.assertEqual([g.split("\n")[0] for g in groups], ["rc.3 (this one)", "rc.2", "rc.1"])
        self.assertIn(D, groups[0])
        self.assertIn(C, groups[1])
        self.assertIn(A2 + " *(updated in rc.3)*", groups[2])
        self.assertNotIn(B, total)
        self.assertNotIn("rc.7", out)

    def test_a_skipped_rc_number_and_no_changes(self):
        self.commit(changelog(A), "v1.2.0-rc.1")
        self.commit(changelog(A))
        out = self.run_it("v1.2.0-rc.3")
        self.assertIn("Since v1.2.0-rc.1:\n\n- No new changes to the release.", out)

    def test_no_section_prints_nothing(self):
        self.commit(changelog(A, tag="v1.3.0"))
        self.assertEqual(self.run_it("v1.2.0-rc.2"), "")

    def test_a_bad_name_is_refused(self):
        self.commit(changelog(A))
        r = subprocess.run([sys.executable, SCRIPT, "v1.2.0"], cwd=self.dir, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
