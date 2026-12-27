#!/usr/bin/env python3
"""Tests for tag-rules.py: which tag may sit on which commit, in a scratch repository with a
release line, a dev branch and a docs branch - and the pre-push hook's view of a push.

    python3 .github/scripts/test_tag_rules.py
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("tag_rules", os.path.join(HERE, "tag-rules.py"))
rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules)

MAIN_GO = 'package main\n\nvar (\n\tVersion string = "%s"\n)\n'
LOG = "# Changelog\n\n## v%s - %s\n\n- a change\n"


class Rules(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = os.getcwd()
        self.addCleanup(os.chdir, self.cwd)
        os.chdir(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.commit("4.6.0", "2026-12-24", "v4.6.0")
        self.git("tag", "v4.6.0-rc.1")
        self.git("tag", "v4.6.0")
        self.git("switch", "-q", "-c", "release/v4.6")
        self.commit("4.6.0", "unreleased", "open v4.6.1", log="# Changelog\n\n## v4.6.1 - unreleased\n")
        self.git("switch", "-q", "-c", "dev/v4.6.1/web")
        self.dev = self.commit("4.6.0", "unreleased", "a fix", log="# Changelog\n\n## v4.6.1 - unreleased\n\n- fix\n")
        self.git("switch", "-q", "release/v4.6")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "dev/v4.6.1/web")
        self.release = self.commit("4.6.1", "2027-01-02", "release: v4.6.1")
        self.git("switch", "-q", "--orphan", "docs/v4.6")
        self.docs = self.commit(None, None, "docs")
        self.git("switch", "-q", "main")
        self.main = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                               "-c", "tag.gpgsign=false"] + list(args), check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, version, day, message, log=None):
        if version:
            with open("main.go", "w") as f:
                f.write(MAIN_GO % version)
            with open("CHANGELOG.md", "w") as f:
                f.write(log or LOG % (version, day))
        else:
            with open("index.md", "w") as f:
                f.write("docs\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def check(self, tag, commit, pushing=None):
        return rules.problems(tag, commit, rules.Repo(pushing))

    def test_an_rc_on_the_stamped_release_commit(self):
        self.assertEqual(self.check("v4.6.1-rc.1", self.release), [])

    def test_an_rc_elsewhere(self):
        p = self.check("v4.6.1-rc.1", self.dev)          # in the line, not stamped
        self.assertEqual(len(p), 2, p)
        self.assertIn("main.go's Version there is '4.6.0', not '4.6.1'", p[0])
        self.assertIn("CHANGELOG.md's newest section there is '## v4.6.1 - unreleased'", p[1])
        self.assertIn("goes on a commit of release/v4.7", self.check("v4.7.0-rc.1", self.release)[0])
        self.assertIn("goes on a commit of release/v4.6, and", self.check("v4.6.1-rc.1", self.docs)[0])

    def test_a_final_tag_on_its_newest_rc(self):
        self.assertIn("there is no v4.6.1-rc.N", self.check("v4.6.1", self.release)[0])
        self.git("tag", "v4.6.1-rc.1", self.dev)
        self.git("tag", "-a", "-m", "rc", "v4.6.1-rc.2", self.release)     # annotated: its commit counts
        self.assertEqual(self.check("v4.6.1", self.release), [])
        p = self.check("v4.6.1", self.dev)
        self.assertIn("its newest rc, v4.6.1-rc.2", p[0])
        # an rc being pushed in the same push counts
        self.assertIn("newest rc, v4.6.1-rc.3", self.check("v4.6.1", self.release, {"refs/tags/v4.6.1-rc.3": self.dev})[0])

    def test_a_dev_tag_on_its_dev_branch(self):
        self.assertEqual(self.check("dev-v4.6.1-try1", self.dev), [])
        self.assertIn("dev/v4.6.2/<topic>", self.check("dev-v4.6.2-try1", self.dev)[0])
        self.assertIn("is in none", self.check("dev-v4.6.1-try1", self.docs)[0])

    def test_a_docs_tag_on_its_docs_branch(self):
        self.assertEqual(self.check("docs-v4.6.0", self.docs), [])
        self.assertEqual(self.check("docs-v4.6.1-rev2", self.docs), [])
        self.assertIn("docs/v4.7", self.check("docs-v4.7.0", self.docs)[0])
        self.assertIn("is not in it", self.check("docs-v4.6.0", self.release)[0])

    def test_other_tags(self):
        for tag in ("v4.6.1-beta", "v4.6", "4.6.1", "v4.6.1-rc.0", "docs-v4.6.0-rev0", "dev-v4.6.1", "dev-v4.6.1-Try", "release-1", "docs-4.6.0"):
            p = self.check(tag, self.release)
            self.assertEqual(len(p), 1, tag)
            self.assertIn("is not a tag this repository uses", p[0], tag)

    def test_a_branch_being_pushed_counts(self):
        # a new dev branch pushed with its tag, before origin has it
        self.git("branch", "-D", "dev/v4.6.1/web")
        self.assertIn("is in none", self.check("dev-v4.6.1-x", self.dev)[0])
        self.assertEqual(self.check("dev-v4.6.1-x", self.dev, {"refs/heads/dev/v4.6.1/web": self.dev}), [])

    def test_pre_push(self):
        zero = "0" * 40
        status, out = rules.pre_push(["refs/tags/dev-v4.6.1-x %s refs/tags/dev-v4.6.1-x %s" % (self.dev, zero),
                                      "refs/heads/main %s refs/heads/main %s" % (self.main, zero)])
        self.assertEqual((status, out), (0, []))
        status, out = rules.pre_push(["refs/tags/v4.6.1-rc.1 %s refs/tags/v4.6.1-rc.1 %s" % (self.dev, zero)])
        self.assertEqual(status, 1)
        self.assertTrue(all(l.startswith("pre-push: refused: ") for l in out), out)
        status, out = rules.pre_push(["(delete) %s refs/tags/v9.9.9 %s" % (zero, self.dev)])
        self.assertEqual(status, 0)
        self.assertIn("deleting the tag v9.9.9", out[0])

    def test_the_command(self):
        script = os.path.join(HERE, "tag-rules.py")
        r = subprocess.run([sys.executable, script, "check", "docs-v4.6.0", "docs/v4.6"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = subprocess.run([sys.executable, script, "pre-push"], input="refs/tags/v1 %s refs/tags/v1 %s\n" % (self.dev, "0" * 40),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("v1 is not a tag this repository uses", r.stderr)


if __name__ == "__main__":
    unittest.main()
