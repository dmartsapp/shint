#!/usr/bin/env python3
"""Tests for pr-guard.py: which pull requests a release line takes, and how it says no.
The last tests run it on a real merge commit in a scratch repository.

    python3 .github/scripts/test_pr_guard.py
"""
import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pr_guard", os.path.join(HERE, "pr-guard.py"))
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

LOG46 = "# Changelog\n\n## v4.6.1 - unreleased\n\n- a fix\n\n## v4.6.0 - 2026-12-24\n"
LOG47 = "# Changelog\n\n## v4.7.0 - unreleased\n\n## v4.6.1 - unreleased\n\n## v4.6.0 - 2026-12-24\n"
ME = "farhansabbir"


def check(head, base="release/v4.6", files=("lib/x.go",), changelog=LOG46, author=ME):
    return guard.problems(base, head, author, list(files), changelog)


class Branches(unittest.TestCase):
    def test_a_dev_branch_for_the_open_patch(self):
        self.assertEqual(check("dev/v4.6.1/web"), [])
        self.assertEqual(check("dev/v4.6.1/docker-hub-tags"), [])
        self.assertEqual(check("dev/v4.6.1/go1.27.6_bump"), [])

    def test_the_open_version_is_the_newest_heading(self):
        # release/v4.7 also carries v4.6.1's section; its own open version is v4.7.0
        self.assertEqual(check("dev/v4.7.0/web", base="release/v4.7", changelog=LOG47), [])
        self.assertIn("open version is v4.7.0", check("dev/v4.7.1/web", base="release/v4.7", changelog=LOG47)[0])
        self.assertEqual(guard.open_version(LOG47), (4, 7, 0))
        self.assertIsNone(guard.open_version("## v4.6.0 - 2026-12-24\n"))

    def test_a_dated_version_is_open_until_its_tag_exists(self):
        # make release dates the heading for the rc; a rejected rc is fixed by pull request (v4.6.1's rehearsal)
        dated = LOG46.replace("v4.6.1 - unreleased", "v4.6.1 - 2026-12-31")
        asked = []
        self.assertEqual(guard.open_version(dated, lambda tag: asked.append(tag)), (4, 6, 1))
        self.assertEqual(asked, ["v4.6.1"])
        self.assertEqual(guard.problems("release/v4.6", "dev/v4.6.1/fix", ME, ["lib/x.go"], dated, lambda tag: False), [])
        self.assertIn("has no open version", guard.problems("release/v4.6", "dev/v4.6.1/fix", ME, ["lib/x.go"], dated, lambda tag: True)[0])
        self.assertIn("open version is v4.6.1", guard.problems("release/v4.6", "dev/v4.6.2/fix", ME, ["lib/x.go"], dated, lambda tag: False)[0])

    def test_work_for_another_line_is_refused(self):
        p = check("dev/v4.7.0/web")
        self.assertEqual(len(p), 1)
        self.assertIn("the branch is for v4.7.0, but `release/v4.6` is the v4.6 line: open it against `release/v4.7`", p[0])

    def test_a_patch_that_is_not_open_waits(self):
        p = check("dev/v4.6.2/web")
        self.assertIn("open version is v4.6.1: rename the branch `dev/v4.6.1/web`", p[0])
        self.assertIn("has no open version", check("dev/v4.6.1/web", changelog="## v4.6.1 - 2027-01-02\n")[0])
        self.assertIn("not on its own line", check("dev/v4.6.1/web", changelog=LOG47)[0])

    def test_other_branch_names_are_refused(self):
        for head in ("feature/web", "dev/v4.6.1", "dev/v4.6.1/", "dev/v4.6/web", "dev/4.6.1/web", "dev/v4.6.1/Web",
                     "dev/v4.6.1/a/b", "release/v4.7", "main", "dev/v4.6.1/-x", ""):
            p = check(head)
            self.assertEqual(len(p), 1, head)
            self.assertIn("is not `dev/vX.Y.Z/<topic>`", p[0], head)

    def test_only_into_a_release_line(self):
        for base in ("main", "release/v4.6.0", "release/v4.6.x", "dev/v4.6.1/web", "docs/v4.6", ""):
            p = check("dev/v4.6.1/web", base=base)
            self.assertEqual(len(p), 1, base)
            self.assertIn("pull requests go into a release line, `release/vX.Y`", p[0])

    def test_dependabot(self):
        self.assertEqual(check("dependabot/github_actions/release/v4.6/actions-91d1d3def6", author="dependabot[bot]"), [])
        p = check("dependabot/go_modules/x", author=ME)
        self.assertIn("is a Dependabot branch name, but the pull request is by `farhansabbir`", p[0])

    def test_a_name_is_printed_escaped(self):
        p = check("dev/v4.6.1/x\n::error::forged`")
        self.assertNotIn("\n", p[0])
        self.assertIn("\\x0a::error::forged\\x60", p[0])


class Files(unittest.TestCase):
    def test_the_readme_is_for_main(self):
        p = check("dev/v4.6.1/web", files=("README.md", "lib/x.go"))
        self.assertEqual(p, ["it changes README.md, which is edited on main only, not in a release line: take it out of this pull request"])
        self.assertEqual(check("dev/v4.6.1/web", files=("readme.md",)),    # what the file is called here
                         ["it changes readme.md, which is edited on main only, not in a release line: take it out of this pull request"])
        self.assertEqual(check("dev/v4.6.1/web", files=("test/battery/README.md", "releases/README.md")), [])

    def test_the_documentation_is_for_docs(self):
        for name in ("docs/src/web.md", "ROADMAP.md", "LIMITATIONS.md", "drafts/v4.7/docs/src/web.md"):
            p = check("dev/v4.6.1/web", files=(name, "lib/x.go"))
            self.assertEqual(p, ["it changes documentation (%s), which is on the branch docs: open that part as `dev/docs/<topic>` into docs" % name])
        self.assertIn("and 2 more", check("dev/v4.6.1/web", files=["docs/%d.html" % i for i in range(7)])[0])
        self.assertEqual(check("dev/v4.6.1/web", files=("test/docs/x.txt", "docs_flags_test.go")), [])

    def test_every_reason_is_given_at_once(self):
        self.assertEqual(len(check("feature/x", files=("README.md",))), 2)


class OnAMergeCommit(unittest.TestCase):
    """main() on the commit GitHub checks out for a pull request: a merge of the branch
    into the line, the line as its first parent."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.git("init", "-q", "-b", "release/v4.6")
        self.write("CHANGELOG.md", LOG46)
        self.write("README.md", "readme\n")
        os.mkdir(os.path.join(self.dir, "docs"))
        self.write("docs/old.md", "a page\n")
        self.write("docs/kept.md", "another\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "line")
        self.git("checkout", "-q", "-b", "topic")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"] + list(args),
                       cwd=self.dir, check=True, capture_output=True)

    def write(self, name, text):
        with open(os.path.join(self.dir, name), "w") as f:
            f.write(text)

    def merge_and_run(self, head):
        self.git("add", ".")
        self.git("commit", "-q", "-m", "change")
        self.git("checkout", "-q", "release/v4.6")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "topic")
        out, cwd = io.StringIO(), os.getcwd()
        os.chdir(self.dir)
        try:
            with contextlib.redirect_stdout(out):
                result = guard.main({"BASE": "release/v4.6", "HEAD": head, "AUTHOR": ME, "GITHUB_ACTIONS": "true"})
        finally:
            os.chdir(cwd)
        return result, out.getvalue()

    def test_taken(self):
        self.write("x.go", "package x\n")
        result, out = self.merge_and_run("dev/v4.6.1/x")
        self.assertEqual(result, 0, out)
        self.assertIn("the line takes it (1 files changed)", out)

    def test_a_fix_after_a_rejected_rc(self):
        self.write("CHANGELOG.md", LOG46.replace("v4.6.1 - unreleased", "v4.6.1 - 2026-12-31"))
        self.git("commit", "-q", "-am", "the release commit of a rejected rc")
        self.git("branch", "-q", "-f", "release/v4.6", "topic")
        self.git("init", "-q", "--bare", "origin.git")
        self.git("remote", "add", "origin", os.path.join(self.dir, "origin.git"))
        self.write(".git/info/exclude", "origin.git\n")
        self.write("x.go", "package x\n")
        result, out = self.merge_and_run("dev/v4.6.1/x")
        self.assertEqual(result, 0, out)
        self.git("tag", "v4.6.1")
        self.git("push", "-q", "origin", "v4.6.1")
        self.git("checkout", "-q", "topic")
        self.write("x.go", "package y\n")
        result, out = self.merge_and_run("dev/v4.6.1/x")
        self.assertEqual(result, 1)
        self.assertIn("has no open version", out)

    def test_an_origin_that_cannot_be_asked_refuses(self):
        self.write("CHANGELOG.md", LOG46.replace("v4.6.1 - unreleased", "v4.6.1 - 2026-12-31"))
        self.git("commit", "-q", "-am", "dated")
        self.git("branch", "-q", "-f", "release/v4.6", "topic")
        self.write("x.go", "package x\n")
        result, out = self.merge_and_run("dev/v4.6.1/x")          # no remote here at all
        self.assertEqual(result, 1)
        self.assertIn("cannot read the pull request's changes", out)

    def test_documentation_may_be_taken_out_but_not_changed(self):
        self.git("rm", "-q", "docs/old.md")
        self.assertEqual(self.merge_and_run("dev/v4.6.1/x")[0], 0)
        self.git("checkout", "-q", "topic")
        self.write("docs/kept.md", "changed\n")
        result, out = self.merge_and_run("dev/v4.6.1/x")
        self.assertEqual(result, 1)
        self.assertIn("it changes documentation (docs/kept.md)", out)

    def test_refused_with_annotations(self):
        self.write("README.md", "changed\n")
        self.write("CHANGELOG.md", LOG46.replace("v4.6.1", "v4.6.2"))   # the line's own CHANGELOG decides, not the branch's
        result, out = self.merge_and_run("dev/v4.6.2/x")
        self.assertEqual(result, 1)
        self.assertEqual(out.count("::error title=Pull request::"), 2, out)
        self.assertIn("open version is v4.6.1", out)


if __name__ == "__main__":
    unittest.main()
