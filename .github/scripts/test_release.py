#!/usr/bin/env python3
"""Tests for release.py, end to end, in throw-away repositories: a bare "origin", a clone
of it, the real release-check.sh, and a fake gh that plays the two runs, release.yaml and final.yaml.

    python3 .github/scripts/test_release.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "release.py")

FAKE_GH = r'''#!/usr/bin/env python3
# The fake GitHub. A tag on origin is a run (headBranch the tag): vX.Y.Z-rc.N of release.yaml,
# vX.Y.Z of final.yaml. Each `run list --commit` polls it once: "waiting" at its gate
# state["gate"] times, then completed with state["rc"] or state["final"] (default success). A
# release is out once its run succeeded, or state["out"] says so.
import json, os, subprocess, sys
path = os.environ["FAKE_GH_STATE"]
state = json.load(open(path))
a = sys.argv[1:]
with open(path + ".log", "a") as log:
    log.write(" ".join(a) + "\n")
def save():
    json.dump(state, open(path, "w"))
def out(x):
    print(json.dumps(x)); sys.exit(0)
def tags():
    refs = subprocess.run(["git", "--git-dir", os.environ["FAKE_ORIGIN"], "for-each-ref", "refs/tags", "--format", "%(refname:short) %(*objectname) %(objectname)"],
                          capture_output=True, text=True).stdout.splitlines()
    return {l.split()[0]: l.split()[1] for l in refs}
polls = state.setdefault("polls", {})
kind = lambda t: "rc" if "-rc." in t else "final"
result = lambda t: state.get("results", {}).get(t) or state.get(kind(t), "success")
waiting = lambda t: polls.get(t, 0) <= state.get("gate", 0)
if a[:2] == ["auth", "status"]: sys.exit(0)
if a[:1] == ["api"]:
    if "-X" in a: sys.exit(0)
    out(state.get("milestones", []))
if a[:2] == ["issue", "list"]: out(state.get("issues", []))
if a[:2] == ["run", "cancel"]: sys.exit(0)
if a[:2] == ["pr", "create"]: print("https://example/pr/1"); sys.exit(0)
if a[:2] == ["run", "list"] and "--commit" not in a:
    out(state.get("older", []))
if a[:2] == ["run", "list"]:
    if state.get("interrupt") == a[a.index("--workflow") + 1]:     # Ctrl+C in make release while it waits
        state["interrupt"] = ""
        save()
        import signal
        os.kill(os.getppid(), signal.SIGINT)
        sys.exit(1)
    want = "rc" if "release.yaml" in a else "final"
    mine = sorted(t for t, c in tags().items() if c == a[a.index("--commit") + 1] and kind(t) == want)
    found = []
    for t in mine:
        polls[t] = polls.get(t, 0) + 1
        found.append({"databaseId": t, "status": "waiting" if waiting(t) else "completed", "headBranch": t,
                      "conclusion": "" if waiting(t) else result(t), "url": "https://example/%s-run" % kind(t)})
    save()
    out(found)
if a[:2] == ["run", "view"]:
    t = a[2]
    gate = "Gate 1 (rc): publish %s as a pre-release" % t if kind(t) == "rc" else "Gate 2 (final): release %s" % t
    if waiting(t):
        out({"jobs": [{"name": gate, "status": "waiting", "conclusion": ""}]})
    names = ["golangci-lint", "Build linux/amd64", "Draft %s" % t, gate, "Assurance (rc): check %s" % t] if kind(t) == "rc" else [gate, "Publish", "Docker Hub tags"]
    out({"jobs": [{"name": n, "status": "completed", "conclusion": "success"} for n in names]})
if a[:2] == ["release", "view"]:
    t = a[2]
    if t not in tags():
        out({"assets": [{"name": "shint.linux.amd64"}], "url": "https://example/older", "isDraft": False})
    is_out = state.get("out", {}).get(t, not waiting(t) and result(t) == "success")
    if kind(t) == "rc":
        out({"url": "https://example/rc", "isDraft": not is_out, "isPrerelease": True})
    if not is_out:
        sys.exit(1)
    v = t[1:]
    packages = ["shint_%s_%s.deb" % (v, d) for d in ("amd64", "arm64", "armhf", "ppc64el")] + ["shint-%s-1.%s.rpm" % (v, r) for r in ("x86_64", "aarch64", "armv7hl", "ppc64le")]
    names = state.get("assets", ["shint.linux.amd64", "shint.linux.amd64.sha256", "SHA256SUMS", "shint.intoto.jsonl", "shint.sboms.zip",
                                 "shint.reports.zip"] + [f for p in packages for f in (p, p + ".sha256")])
    out({"assets": [{"name": n} for n in names], "url": "https://example/release", "isDraft": False})
sys.exit(1)
'''

def outside_env():
    """This shell's environment without the settings that steer make release (RELEASE_*,
    NO_ATTEST, SKIP_LIVE, DRY_RUN): make release runs these tests under make attest, and
    RELEASE_ALLOW_OPEN_TODOS=1 from a rehearsal once made the open-to-do tests fail."""
    return {k: v for k, v in os.environ.items()
            if not k.startswith("RELEASE_") and k not in ("NO_ATTEST", "SKIP_LIVE", "DRY_RUN")}


ENV = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
    "RELEASE_TODAY": "2026-11-15", "RELEASE_CHECK_CMD": "true", "RELEASE_LIVE_CMD": "true",
    "RELEASE_POLL": "0", "RELEASE_VERIFY_BINARY": "0", "RELEASE_YES": "1",
    "RELEASE_PROFILE_CMD": "mkdir -p .profiling/{tag}/2026-11-15T000000Z && echo '{\"tag\": \"{tag}\"}' > .profiling/{tag}/2026-11-15T000000Z/summary.json",
}


class Fixture(unittest.TestCase):
    """A bare origin with v4.2.2 released, main with its own files on top of it, cloned into work/."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test-release-")
        self.origin = os.path.join(self.tmp, "origin.git")
        self.work = os.path.join(self.tmp, "work")
        self.gh = os.path.join(self.tmp, "gh")
        self.state = os.path.join(self.tmp, "gh-state.json")
        with open(self.gh, "w") as f:
            f.write(FAKE_GH)
        os.chmod(self.gh, 0o755)
        self.set_gh()
        self.env = dict(outside_env(), **ENV, GH=self.gh, FAKE_GH_STATE=self.state)

        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.origin], check=True)
        self.env["FAKE_ORIGIN"] = self.origin
        seed = os.path.join(self.tmp, "seed")
        os.makedirs(os.path.join(seed, ".github", "scripts"))
        self.put(seed, "main.go", 'package main\n\nvar (\n\tVersion string = "4.2.2"\n)\n')
        self.put(seed, "CHANGELOG.md", "# Changelog\n\nThe intro.\n\n## v4.2.2 - 2026-09-26\n\n- **An old fix.** Text.\n")
        self.put(seed, "readme.md", "# shint\n\nThe README of v4.2.2.\n")
        os.makedirs(os.path.join(seed, "docs"))
        self.put(seed, "docs/old.html", "the line's old copy\n")
        for s in ("release-check.sh",):
            shutil.copy(os.path.join(HERE, s), os.path.join(seed, ".github", "scripts", s))
        self.git(seed, "init", "-q", "-b", "main")
        self.git(seed, "add", "-A")
        self.git(seed, "commit", "-q", "-m", "main")
        self.git(seed, "tag", "-a", "v4.2.2", "-m", "v4.2.2")
        # since then main has had its own: the README and the documentation
        self.put(seed, "readme.md", "# shint\n\nMain's README.\n")
        self.put(seed, "docs/new.html", "published\n")
        self.git(seed, "rm", "-q", "docs/old.html")
        self.git(seed, "add", "-A")
        self.git(seed, "commit", "-q", "-m", "docs: published")
        self.git(seed, "remote", "add", "origin", self.origin)
        self.git(seed, "push", "-q", "origin", "main", "--tags")
        self.seed = seed
        self.git(self.tmp, "clone", "-q", self.origin, self.work)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # --- helpers
    def set_gh(self, **state):
        with open(self.state, "w") as f:
            json.dump(state, f)

    def put(self, where, name, text):
        with open(os.path.join(where, name), "w") as f:
            f.write(text)

    def read(self, name, where=None):
        with open(os.path.join(where or self.work, name)) as f:
            return f.read()

    def git(self, where, *args):
        r = subprocess.run(["git"] + list(args), cwd=where, capture_output=True, text=True, env=dict(outside_env(), **ENV))
        if r.returncode != 0:
            raise AssertionError("git %s: %s" % (" ".join(args), r.stderr))
        return r.stdout.strip()

    def release(self, *args, **env):
        r = subprocess.run([sys.executable, SCRIPT] + list(args), cwd=self.work, capture_output=True, text=True,
                           env=dict(self.env, **env), start_new_session=True)   # no terminal: /dev/tty fails
        return r.returncode, r.stdout + r.stderr

    def origin_ref(self, ref):
        r = subprocess.run(["git", "rev-parse", "-q", "--verify", ref], cwd=self.origin, capture_output=True, text=True)
        return r.stdout.strip() or None

    def ready(self, summary="`tls` checks certificates", includes=""):
        """release/v4.3 started for v4.3.0, with a Summary and a changelog entry, committed."""
        rc, out = self.release("start", "4.3.0")
        self.assertEqual(rc, 0, out)
        page = self.read("branch_readme.md").replace("Summary:\n", "Summary: %s\n" % summary).replace("- [ ] ", "- [x] ")
        if includes:
            page = page.replace("Includes:\n", "Includes: %s\n" % includes)
        self.put(self.work, "branch_readme.md", page)
        cl = self.read("CHANGELOG.md").replace("## v4.3.0 - unreleased\n\n", "## v4.3.0 - unreleased\n\n- **`tls` is new.** It checks certificates.\n\n")
        self.put(self.work, "CHANGELOG.md", cl)
        self.git(self.work, "commit", "-q", "-am", "feat: tls")
        self.main_before = self.origin_ref("refs/heads/main")
        return self.git(self.work, "rev-parse", "HEAD")


    def next_version(self, version):
        """The version opened with release-start, with an entry and its to-dos done, committed."""
        rc, out = self.release("start", version)
        self.assertEqual(rc, 0, out)
        self.put(self.work, "branch_readme.md", self.read("branch_readme.md").replace("Summary:\n", "Summary: a fix\n").replace("- [ ] ", "- [x] "))
        self.put(self.work, "CHANGELOG.md", self.read("CHANGELOG.md").replace("## v%s - unreleased\n\n" % version, "## v%s - unreleased\n\n- **A fix.** Text.\n\n" % version))
        self.git(self.work, "commit", "-q", "-am", "fix: it")

    def fix_on_the_line(self, name="fix.txt"):
        """A fix that came in by pull request: on origin's line, not in this clone."""
        other = os.path.join(self.tmp, "other-" + name)
        self.git(self.tmp, "clone", "-q", "-b", "release/v4.3", self.origin, other)
        self.put(other, name, "fixed\n")
        self.git(other, "add", name)
        self.git(other, "commit", "-q", "-m", "fix: what the rc got wrong")
        self.git(other, "push", "-q", "origin", "release/v4.3")

    def calls(self):
        with open(self.state + ".log") as f:
            return f.read()

    def on_main(self, name):
        r = subprocess.run(["git", "show", "main:" + name], cwd=self.origin, capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else None


class Start(Fixture):
    def test_a_minor_makes_its_line_from_the_last_releases_tag(self):
        main = self.origin_ref("refs/heads/main")
        rc, out = self.release("start", "4.3.0")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.git(self.work, "rev-parse", "--abbrev-ref", "HEAD"), "release/v4.3")
        self.assertEqual(self.origin_ref("refs/heads/release/v4.3"), self.git(self.work, "rev-parse", "HEAD"))
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD~1"), self.origin_ref("refs/tags/v4.2.2^{commit}"))   # not main
        self.assertEqual(self.origin_ref("refs/heads/main"), main)                                                  # which it leaves alone
        self.assertIn("## v4.3.0 - unreleased\n\n## v4.2.2 - 2026-09-26", self.read("CHANGELOG.md"))
        page = self.read("branch_readme.md")
        self.assertTrue(page.startswith("# shint v4.3.0 - work in progress"), page[:60])
        self.assertRegex(page, r"(?m)^Summary:$")
        self.assertRegex(page, r"(?m)^## To do\n\n- \[ \] ")
        self.assertIn("compare/v4.2.2...release/v4.3", page)
        self.assertEqual(self.git(self.work, "log", "-1", "--format=%s"), "release: start v4.3.0")

    def test_a_patch_opens_on_its_line(self):
        self.ready()
        self.assertEqual(self.release()[0], 0)
        self.git(self.work, "switch", "-q", "main")
        rc, out = self.release("start", "4.3.1")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.git(self.work, "rev-parse", "--abbrev-ref", "HEAD"), "release/v4.3")
        self.assertIn("## v4.3.1 - unreleased\n\n## v4.3.0 - 2026-11-15", self.read("CHANGELOG.md"))
        self.assertTrue(self.read("branch_readme.md").startswith("# shint v4.3.1 - work in progress"))
        self.assertIn("is open on release/v4.3, after v4.3.0", out)
        rc, out = self.release("start", "4.3.1")
        self.assertEqual(rc, 1)
        self.assertIn("v4.3.1 is already open", out)

    def test_what_it_refuses(self):
        for version, why in (("v4.3", "VERSION must look like"), ("4.2.2", "the tag v4.2.2 already exists"), ("4.9.1", "there is no release/v4.9")):
            rc, out = self.release("start", version)
            self.assertEqual(rc, 1)
            self.assertIn(why, out)
        self.assertEqual(self.release("start", "4.3.0")[0], 0)
        rc, out = self.release("start", "4.3.0")
        self.assertEqual(rc, 1)
        self.assertIn("release/v4.3 already exists", out)
        rc, out = self.release("start", "4.3.1")
        self.assertEqual(rc, 1)
        self.assertIn("release/v4.3 has no release yet", out)


class Refusals(Fixture):
    def test_a_branch_that_is_not_a_release_branch(self):
        rc, out = self.release()
        self.assertEqual(rc, 1)
        self.assertIn("run this on a release line", out)

    def test_no_summary(self):
        self.ready(summary="")
        self.put(self.work, "branch_readme.md", re.sub(r"(?m)^Summary:.*$", "Summary:", self.read("branch_readme.md")))
        self.git(self.work, "commit", "-q", "-am", "x")
        rc, out = self.release()
        self.assertEqual(rc, 1)
        self.assertIn("no 'Summary:' line", out)

    def test_an_empty_changelog_section(self):
        self.release("start", "4.3.0")
        self.put(self.work, "branch_readme.md", self.read("branch_readme.md").replace("Summary:\n", "Summary: s\n"))
        self.git(self.work, "commit", "-q", "-am", "x")
        rc, out = self.release()
        self.assertEqual(rc, 1)
        self.assertIn("has no entries yet", out)

    def test_a_typed_date(self):
        self.ready()
        self.put(self.work, "CHANGELOG.md", self.read("CHANGELOG.md").replace("## v4.3.0 - unreleased", "## v4.3.0 - 2026-MM-DD"))
        self.git(self.work, "commit", "-q", "-am", "x")
        rc, out = self.release()
        self.assertEqual(rc, 1)
        self.assertIn("never typed", out)

    def test_an_unchecked_to_do(self):
        self.ready()
        self.put(self.work, "branch_readme.md", self.read("branch_readme.md").replace(
            "- [x] the changelog has an entry", "- [ ] the changelog has an entry"))
        self.git(self.work, "commit", "-q", "-am", "x")
        head = self.git(self.work, "rev-parse", "HEAD")
        rc, out = self.release()
        self.assertEqual(rc, 1)
        self.assertIn("1 to-do item(s) in branch_readme.md are still open", out)
        self.assertIn("- [ ] the changelog has an entry", out)
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), head)

    def test_an_uncommitted_change(self):
        self.ready()
        self.put(self.work, "main.go", "changed\n")
        rc, out = self.release()
        self.assertEqual(rc, 1)
        self.assertIn("uncommitted changes", out)


class Release(Fixture):
    def test_end_to_end(self):
        self.ready()
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        head = self.git(self.work, "rev-parse", "HEAD")
        # one commit: the line, the rc and the release are all on it
        for ref in ("refs/heads/release/v4.3", "refs/tags/v4.3.0-rc.1^{commit}", "refs/tags/v4.3.0^{commit}"):
            self.assertEqual(self.origin_ref(ref), head, ref)
        # stamped from the changelog's heading and the clock
        self.assertIn('Version string = "4.3.0"', self.read("main.go"))
        self.assertIn("## v4.3.0 - 2026-11-15", self.read("CHANGELOG.md"))
        self.assertTrue(self.read("releases/v4.3.0.md").startswith("# shint v4.3.0 - released 2026-11-15"))
        self.assertFalse(os.path.exists(os.path.join(self.work, "branch_readme.md")))
        self.assertIn("Main's README.", self.read("readme.md"))
        self.assertEqual(self.git(self.work, "ls-files", ".profiling"), ".profiling/v4.3.0/2026-11-15T000000Z/summary.json")
        # nothing of main came into the line but the README
        self.assertFalse(os.path.exists(os.path.join(self.work, "docs", "new.html")))
        # the messages
        msg = self.git(self.work, "log", "-1", "--format=%B")
        self.assertTrue(msg.startswith("release: `tls` checks certificates (v4.3.0)"), msg[:80])
        self.assertIn("Full changelog for v4.3.0", msg)
        self.assertIn("**`tls` is new.**", msg)
        self.assertNotRegex(msg, r"(?i)co-authored-by|generated with")
        self.assertEqual(self.git(self.work, "tag", "-l", "--format=%(contents:subject)", "v4.3.0-rc.1"), "v4.3.0-rc.1: a release candidate for v4.3.0")
        final = self.git(self.work, "tag", "-l", "--format=%(contents)", "v4.3.0")
        self.assertTrue(final.startswith("v4.3.0, from v4.3.0-rc.1\n\n- **`tls` is new.**"), final[:80])
        self.assertIn("v4.3.0 is released", out)
        self.assertIn("every binary and package has its checksum; SHA256SUMS, shint.intoto.jsonl, shint.sboms.zip and shint.reports.zip are there", out)
        self.assertIn("release https://example/release: 1 binaries, 22 assets", out)
        self.assertRegex(out, r"Build linux/amd64 +success")
        self.assertRegex(out, r"Docker Hub tags +success")
        self.assertIn("its assurance: passed", out)

    def test_main_gets_the_lines_files_and_keeps_its_own(self):
        self.ready()
        # both sides changed the same file on the line and in the docs: neither may conflict
        self.put(self.work, "docs/old.html", "changed on the line\n")
        self.git(self.work, "commit", "-q", "-am", "the line's copy of a page")
        self.assertEqual(self.release()[0], 0)
        head = self.origin_ref("refs/heads/release/v4.3")
        parents = subprocess.run(["git", "log", "-1", "--format=%P", "main"], cwd=self.origin, capture_output=True, text=True).stdout.split()
        self.assertEqual(parents, [self.main_before, head])
        self.assertIn('"4.3.0"', self.on_main("main.go"))
        self.assertIsNotNone(self.on_main("releases/v4.3.0.md"))
        self.assertIn("Main's README.", self.on_main("readme.md"))
        self.assertEqual(self.on_main("docs/new.html"), "published\n")
        self.assertIsNone(self.on_main("docs/old.html"))
        self.assertIsNone(self.on_main("branch_readme.md"))

    def test_a_commit_on_main_itself_is_named(self):
        self.ready()
        self.put(self.seed, "main.go", "package main // changed on main\n")
        self.git(self.seed, "commit", "-q", "-am", "a change made on main")
        self.git(self.seed, "push", "-q", "origin", "main")
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"NOTE a commit made on main itself, which the line's files replace: \w+ a change made on main")
        self.assertNotIn("docs: published", out)                            # main's own files are no surprise
        self.assertIn('"4.3.0"', self.on_main("main.go"))

    def test_an_older_lines_patch_never_goes_to_main(self):
        self.ready()
        self.assertEqual(self.release()[0], 0)
        self.assertEqual(self.release("start", "4.4.0")[0], 0)
        self.git(self.work, "switch", "-q", "release/v4.3")
        self.git(self.work, "push", "-q", "origin", "release/v4.4:refs/heads/x")
        self.git(self.work, "tag", "-a", "v4.4.0", "-m", "v4.4.0", "release/v4.4")
        self.git(self.work, "push", "-q", "origin", "v4.4.0")
        main = self.origin_ref("refs/heads/main")
        self.next_version("4.3.1")
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("v4.4.0 is newer: main stays on it", out)
        self.assertEqual(self.origin_ref("refs/heads/main"), main)
        self.assertIsNotNone(self.origin_ref("refs/tags/v4.3.1"))

    def test_each_run_waits_at_its_gate_and_says_where_to_approve(self):
        self.ready()
        self.set_gh(gate=2)
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("built - waiting at Gate 1 (rc): publish v4.3.0-rc.1 as a pre-release", out)
        self.assertIn("approve it:  https://example/rc-run  >  Review deployments  >  rc  >  Approve and deploy", out)
        self.assertIn("waiting at Gate 2 (final): release v4.3.0", out)
        self.assertIn("approve it:      https://example/final-run  >  Review deployments  >  release  >  Approve and deploy", out)
        self.assertEqual(out.count("waiting at Gate"), 2)                   # each gate said once

    def test_a_rejected_rc_stays_on_the_line_and_the_next_one_follows_a_fix(self):
        self.ready()
        self.set_gh(rc="failure")
        rc, out = self.release()
        self.assertEqual(rc, 1, out)
        self.assertIn("the rc run ended 'failure' and v4.3.0-rc.1 was not published", out)
        first = self.git(self.work, "rev-parse", "HEAD")
        self.assertEqual(self.origin_ref("refs/heads/release/v4.3"), first)
        self.assertIsNone(self.origin_ref("refs/tags/v4.3.0"))
        self.assertEqual(self.origin_ref("refs/heads/main"), self.main_before)
        self.fix_on_the_line()
        self.set_gh()
        rc, out = self.release(RELEASE_TODAY="2026-11-17")
        self.assertEqual(rc, 0, out)
        self.assertIn("v4.3.0-rc.1 was not released, and the line has changed since: this makes the next rc", out)
        head = self.git(self.work, "rev-parse", "HEAD")
        self.assertNotEqual(head, first)
        self.assertEqual(self.origin_ref("refs/tags/v4.3.0-rc.2^{commit}"), head)
        self.assertEqual(self.origin_ref("refs/tags/v4.3.0^{commit}"), head)
        self.assertIn("## v4.3.0 - 2026-11-17", self.read("CHANGELOG.md"))   # dated again
        self.assertTrue(self.read("releases/v4.3.0.md").startswith("# shint v4.3.0 - released 2026-11-17"))
        self.assertTrue(os.path.exists(os.path.join(self.work, "fix.txt")))

    def test_an_older_rcs_waiting_run_is_cancelled(self):
        self.ready()
        run = lambda i, tag, status: {"databaseId": i, "status": status, "headBranch": tag, "headSha": "x", "url": "u"}
        self.set_gh(older=[run(1, "v4.3.0-rc.1", "waiting"), run(2, "v4.3.0-rc.0", "completed"), run(3, "v4.2.3-rc.1", "waiting")])
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertEqual(re.findall(r"run cancel (\d+)", self.calls()), ["1"])   # not a finished one, nor another version's
        self.assertIn("cancelled v4.3.0-rc.1's run", out)

    def test_a_rejected_gate_2_publishes_nothing_and_leaves_main(self):
        self.ready()
        self.set_gh(final="failure")
        rc, out = self.release()
        self.assertEqual(rc, 1, out)
        self.assertIn("the final run ended 'failure' and v4.3.0 is not published", out)
        self.assertEqual(self.origin_ref("refs/heads/main"), self.main_before)
        self.set_gh()                                                       # re-run on GitHub, approved
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("already on origin: following its final run", out)
        self.assertNotEqual(self.origin_ref("refs/heads/main"), self.main_before)

    def test_a_job_that_failed_after_publishing_is_said_and_main_still_moves(self):
        self.ready()
        self.set_gh(final="failure", out={"v4.3.0": True})
        rc, out = self.release()
        self.assertEqual(rc, 1, out)
        self.assertIn("FAIL the final run ended 'failure' after publishing", out)
        self.assertNotIn("v4.3.0 is released", out)
        self.assertNotEqual(self.origin_ref("refs/heads/main"), self.main_before)

    def test_a_failed_assurance_is_said_before_the_second_question(self):
        self.ready()
        self.set_gh(rc="failure", out={"v4.3.0-rc.1": True})
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("NOTE the rc run ended 'failure' after publishing it", out)

    def test_a_release_without_its_files_is_not_released(self):
        self.ready()
        self.set_gh(assets=["shint.linux.amd64", "shint.linux.amd64.sha256", "shint_4.3.0_amd64.deb"])
        rc, out = self.release()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("FAIL missing: shint_4.3.0_amd64.deb.sha256, shint_4.3.0_arm64.deb", out)
        self.assertIn("and 13 more", out)
        self.assertNotIn("v4.3.0 is released", out)

    def test_the_next_rc_reuses_the_profile_when_the_go_code_is_the_same(self):
        self.ready()
        self.set_gh(rc="failure")
        self.assertNotEqual(self.release()[0], 0)
        self.fix_on_the_line("notes.md")                                    # not Go code
        self.set_gh()
        rc, out = self.release(RELEASE_PROFILE_CMD="false")                 # measuring would fail
        self.assertEqual(rc, 0, out)
        self.assertIn("reusing that run, not profiling again", out)
        self.assertEqual(self.git(self.work, "ls-files", ".profiling"), ".profiling/v4.3.0/2026-11-15T000000Z/summary.json")

    def test_changed_go_code_is_profiled_again_and_the_old_profile_goes(self):
        self.ready()
        self.set_gh(rc="failure")
        self.assertNotEqual(self.release()[0], 0)
        self.fix_on_the_line("extra.go")
        self.set_gh()
        rc, out = self.release(RELEASE_PROFILE_CMD=ENV["RELEASE_PROFILE_CMD"].replace("2026-11-15", "2026-11-17"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.git(self.work, "ls-files", ".profiling"), ".profiling/v4.3.0/2026-11-17T000000Z/summary.json")

    def test_a_failing_profile_undoes_the_stamping_and_a_rerun_carries_on(self):
        start = self.ready()
        rc, out = self.release(RELEASE_PROFILE_CMD="mkdir -p .profiling/{tag}/x && false")
        self.assertEqual(rc, 1)
        self.assertIn("The stamping was undone", out)
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), start)
        self.assertEqual(self.git(self.work, "status", "--porcelain", "--untracked-files=all"), "")
        self.assertIn("## v4.3.0 - unreleased", self.read("CHANGELOG.md"))
        self.assertTrue(os.path.exists(os.path.join(self.work, "branch_readme.md")))
        rc, out = self.release(RELEASE_PROFILE_CMD="true")      # it ran, but wrote nothing
        self.assertEqual(rc, 1)
        self.assertIn("wrote no run under .profiling/v4.3.0/", out)
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), start)
        rc, out = self.release()                                # fixed: the same command goes all the way
        self.assertEqual(rc, 0, out)

    def test_failing_checks_take_the_release_commit_back_off(self):
        start = self.ready()
        rc, out = self.release(RELEASE_CHECK_CMD="false")
        self.assertEqual(rc, 1)
        self.assertIn("taken back off", out)
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), start)
        self.assertIn("## v4.3.0 - unreleased", self.read("CHANGELOG.md"))
        self.assertIsNone(self.origin_ref("refs/tags/v4.3.0"))
        rc, out = self.release()               # fixed: the same command goes all the way
        self.assertEqual(rc, 0, out)

    def test_ctrl_c_while_it_waits_and_a_rerun_carries_on(self):
        self.ready()
        for workflow, said in (("release.yaml", "is already on the release commit"), ("final.yaml", "following its final run")):
            self.set_gh(interrupt=workflow)
            rc, out = self.release()
            self.assertNotEqual(rc, 0, out)
            head = self.git(self.work, "rev-parse", "HEAD")
            self.assertEqual(self.origin_ref("refs/tags/v4.3.0-rc.1^{commit}"), head)
        self.set_gh()
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("following its final run", out)
        self.assertIsNone(self.origin_ref("refs/tags/v4.3.0-rc.2"))
        self.assertEqual(self.origin_ref("refs/tags/v4.3.0^{commit}"), head)

    def no_terminal(self):
        env = dict(self.env)
        env.pop("RELEASE_YES")
        r = subprocess.run([sys.executable, SCRIPT], cwd=self.work, capture_output=True, text=True, env=env, start_new_session=True)
        return r.returncode, r.stdout + r.stderr

    def test_without_a_yes_nothing_is_pushed_at_either_question(self):
        self.ready()
        line = self.origin_ref("refs/heads/release/v4.3")
        rc, out = self.no_terminal()
        self.assertEqual(rc, 1, out)
        self.assertIn("no terminal to ask 'Release v4.3.0'", out)
        self.assertEqual(self.origin_ref("refs/heads/release/v4.3"), line)
        self.assertIsNone(self.origin_ref("refs/tags/v4.3.0-rc.1"))
        self.set_gh(interrupt="final.yaml")                                 # yes to both, stopped at Gate 2
        self.release()
        self.git(self.origin, "tag", "-d", "v4.3.0")                        # as if the second answer had been no
        rc, out = self.no_terminal()
        self.assertEqual(rc, 1, out)
        self.assertIn("no terminal to ask 'Release v4.3.0 from v4.3.0-rc.1'", out)
        self.assertIsNone(self.origin_ref("refs/tags/v4.3.0"))

    def test_a_published_release_only_gets_checked_again(self):
        self.ready()
        self.assertEqual(self.release()[0], 0)
        main = self.origin_ref("refs/heads/main")
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("main already has v4.3.0", out)
        self.assertEqual(self.origin_ref("refs/heads/main"), main)

    def test_includes_are_in_the_message(self):
        self.ready(includes="v4.4.0")
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("Includes v4.4.0", self.git(self.work, "log", "-1", "--format=%B"))

    def test_a_rehearsal_reports_open_to_dos_instead_of_stopping(self):
        self.ready()
        self.put(self.work, "branch_readme.md", self.read("branch_readme.md").replace(
            "## To do\n", "## To do\n\n- [ ] a clean rehearsal\n"))
        self.git(self.work, "commit", "-q", "-am", "x")
        rc, out = self.release("--dry-run")
        self.assertEqual(rc, 0, out)
        self.assertIn("OPEN TO-DO (a real make release stops on it): - [ ] a clean rehearsal", out)
        where = re.search(r"release commit is in (\S+)", out).group(1)
        shutil.rmtree(where, ignore_errors=True)
        rc, out = self.release()
        self.assertEqual(rc, 1)
        self.assertIn("still open", out)

    def test_a_dry_run_pushes_nothing_and_leaves_the_branch_alone(self):
        head = self.ready()
        before = self.origin_ref("refs/heads/main")
        rc, out = self.release("--dry-run", RELEASE_YES="")
        self.assertEqual(rc, 0, out)
        self.assertIn("rehearsal done - nothing was pushed", out)
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), head)
        self.assertEqual(self.origin_ref("refs/heads/main"), before)
        self.assertIsNone(self.origin_ref("refs/tags/v4.3.0"))
        where = re.search(r"release commit is in (\S+)", out).group(1)
        self.assertIn("Full changelog for v4.3.0", self.git(where, "log", "-1", "--format=%B"))
        shutil.rmtree(where, ignore_errors=True)


class WithVersion(Fixture):
    """make release VERSION=X.Y.Z from anywhere: it switches to the line first."""

    def pushed_and_back_on_main(self):
        head = self.ready()
        self.git(self.work, "push", "-q", "origin", "release/v4.3")
        self.git(self.work, "switch", "-q", "main")
        return head

    def rehearse(self, version="4.3.0"):
        rc, out = self.release("--dry-run", version, RELEASE_YES="")
        where = re.search(r"release commit is in (\S+)", out)
        if where:
            self.addCleanup(shutil.rmtree, where.group(1), True)
        return rc, out

    def branch(self):
        return self.git(self.work, "rev-parse", "--abbrev-ref", "HEAD")

    def test_from_main_it_switches_to_the_release_branch(self):
        head = self.pushed_and_back_on_main()
        rc, out = self.rehearse("v4.3.0")
        self.assertEqual(rc, 0, out)
        self.assertIn("switched to release/v4.3", out)
        self.assertIn("rehearsal done - nothing was pushed", out)
        self.assertEqual(self.branch(), "release/v4.3")
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), head)

    def test_a_clone_without_the_branch_gets_it_from_origin(self):
        head = self.pushed_and_back_on_main()
        self.git(self.work, "branch", "-q", "-D", "release/v4.3")
        rc, out = self.rehearse()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.branch(), "release/v4.3")
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), head)
        self.assertEqual(self.git(self.work, "rev-parse", "--abbrev-ref", "@{upstream}"), "origin/release/v4.3")

    def test_a_branch_behind_origins_is_brought_up_to_date(self):
        head = self.pushed_and_back_on_main()
        self.git(self.work, "branch", "-q", "-f", "release/v4.3", head + "~1")
        rc, out = self.rehearse()
        self.assertEqual(rc, 0, out)
        self.assertIn("brought up to date with origin's", out)
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), head)

    def test_a_branch_ahead_of_origins_keeps_its_commits(self):
        self.pushed_and_back_on_main()
        self.git(self.work, "switch", "-q", "release/v4.3")
        self.put(self.work, "notes.txt", "local\n")
        self.git(self.work, "add", "notes.txt")
        self.git(self.work, "commit", "-q", "-m", "local only")
        head = self.git(self.work, "rev-parse", "HEAD")
        rc, out = self.rehearse()
        self.assertEqual(rc, 0, out)
        self.assertIn("has commits origin's does not have yet", out)
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), head)

    def test_branches_that_have_diverged_stop_it(self):
        head = self.pushed_and_back_on_main()
        self.git(self.work, "switch", "-q", "-C", "release/v4.3", head + "~1")
        self.put(self.work, "notes.txt", "local\n")
        self.git(self.work, "add", "notes.txt")
        self.git(self.work, "commit", "-q", "-m", "local only")
        mine = self.git(self.work, "rev-parse", "HEAD")
        self.git(self.work, "switch", "-q", "main")
        rc, out = self.rehearse()
        self.assertEqual(rc, 1, out)
        self.assertIn("have diverged", out)
        self.assertEqual(self.git(self.work, "rev-parse", "release/v4.3"), mine)

    def test_a_release_never_started_or_a_bad_version_stops_it(self):
        rc, out = self.rehearse("4.9.0")
        self.assertEqual(rc, 1, out)
        self.assertIn("make release START=4.9.0", out)
        self.pushed_and_back_on_main()
        rc, out = self.rehearse("4.3.5")
        self.assertEqual(rc, 1, out)
        self.assertIn("release/v4.3 is on v4.3.0, not v4.3.5", out)
        self.git(self.work, "switch", "-q", "main")
        rc, out = self.rehearse("4.9")
        self.assertEqual(rc, 1, out)
        self.assertIn("VERSION must look like 4.4.0", out)
        self.assertEqual(self.branch(), "main")

    def test_an_uncommitted_change_stops_it_before_switching(self):
        self.pushed_and_back_on_main()
        self.put(self.work, "main.go", "changed\n")
        rc, out = self.release("4.3.0")
        self.assertEqual(rc, 1, out)
        self.assertIn("uncommitted changes", out)
        self.assertEqual(self.branch(), "main")

class Documentation(Fixture):
    """After the release: a pull request into `docs`, made by that branch's own docs-site.py."""

    def docs_branch(self, script):
        os.makedirs(os.path.join(self.seed, ".github", "scripts"), exist_ok=True)
        self.git(self.seed, "switch", "-q", "-c", "docs")
        self.put(self.seed, ".github/scripts/docs-site.py", script)
        self.git(self.seed, "add", "-A")
        self.git(self.seed, "commit", "-q", "-m", "docs")
        self.git(self.seed, "push", "-q", "origin", "docs")

    def test_a_release_opens_its_pull_request(self):
        self.docs_branch('import sys\nopen("ROADMAP.md", "w").write(" ".join(sys.argv[1:]))\n')
        before = self.origin_ref("refs/heads/docs")
        self.ready()
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("approve and merge https://example/pr/1", out)
        self.assertEqual(self.git(self.origin, "show", "dev/docs/v4.3.0:ROADMAP.md"), "release v4.3.0")
        self.assertEqual(self.origin_ref("refs/heads/docs"), before)      # by pull request only
        self.assertEqual(self.git(self.work, "worktree", "list").count("\n"), 0)
        rc, out = self.release()                                          # again: not twice
        self.assertEqual(rc, 0, out)
        self.assertIn("dev/docs/v4.3.0 is on origin already", out)
        self.assertEqual(self.calls().count('"pr", "create"') + self.calls().count("pr create"), 1)

    def test_a_failure_there_does_not_fail_the_release(self):
        self.docs_branch('import sys\nsys.exit("the coverage failed")\n')
        self.ready()
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("NOTE the documentation was not updated: the coverage failed", out)
        self.assertIn("docs-site.py release v4.3.0", out)
        self.assertIsNone(self.origin_ref("refs/heads/dev/docs/v4.3.0"))


class Assurance(unittest.TestCase):
    """What make release says before the second question about the rc's assurance report."""

    def test_assurance_of(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("release_script", SCRIPT)
        rel = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rel)
        rc = "v4.6.0-rc.5"
        job = lambda c: [{"name": "Gate 1 (rc): publish v4.6.0-rc.5 as a pre-release", "conclusion": "success"},
                         {"name": "Assurance (rc): check v4.6.0-rc.5", "conclusion": c}]
        self.assertIn("passed", rel.assurance_of(rc, job("success")))
        self.assertIn("shint-v4.6.0-rc.5-assurance.md on the pre-release", rel.assurance_of(rc, job("success")))
        self.assertTrue(rel.assurance_of(rc, job("failure")).startswith("FAILED"))
        self.assertEqual(rel.assurance_of(rc, job("success")[:1]), "no assurance job ran")


def run_in_parallel():
    """Every test in a process of its own, side by side: each builds its own throw-away
    repositories, so they share nothing, and the suite takes about a sixth of the time
    (44 s for Release alone, one after another). Output like unittest's: a line per
    test, then each failure's own output, then the totals."""
    import time
    from concurrent.futures import ThreadPoolExecutor
    ids = []
    def walk(suite):
        for t in suite:
            walk(t) if isinstance(t, unittest.TestSuite) else ids.append(t.id().split(".", 1)[1])
    walk(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    start = time.time()
    def one(tid):
        p = subprocess.run([sys.executable, os.path.abspath(__file__), tid], capture_output=True, text=True)
        return tid, p.returncode, p.stdout + p.stderr
    jobs = int(os.environ.get("PARALLEL_JOBS") or os.cpu_count() or 1)
    failed = []
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for tid, rc, out in ex.map(one, ids):
            print("%s ... %s" % (tid, "ok" if rc == 0 else "FAIL"), flush=True)
            if rc != 0:
                failed.append((tid, out))
    for tid, out in failed:
        print("\n" + "=" * 70 + "\nFAIL: %s\n" % tid + "-" * 70 + "\n" + out.rstrip())
    print("-" * 70 + "\nRan %d tests in %.3fs\n" % (len(ids), time.time() - start))
    print("FAILED (failures=%d)" % len(failed) if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) == 1 and os.environ.get("PARALLEL_JOBS") != "1":
        sys.exit(run_in_parallel())
    unittest.main(verbosity=2)
