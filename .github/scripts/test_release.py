#!/usr/bin/env python3
"""Tests for release.py, end to end, in throw-away repositories: a bare "origin", a clone
of it, the real readme-reconcile.py and release-check.sh, main's real README and roadmap, and a fake gh.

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
TOP = os.path.dirname(os.path.dirname(HERE))
SCRIPT = os.path.join(HERE, "release.py")

FAKE_GH = r'''#!/usr/bin/env python3
# The fake GitHub. A pushed tag vX.Y.Z-rc.N on origin is a Release run (headBranch the rc);
# each `run list` polls it once: "waiting" (at Gate 1, then Gate 2) state["gate"] times, then
# completed with state["release"] (default success) - and a successful run makes the
# annotated tag vX.Y.Z on the rc's commit, as the workflow's publish job does.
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
origin = os.environ["FAKE_ORIGIN"]
def rcs():
    refs = subprocess.run(["git", "--git-dir", origin, "for-each-ref", "refs/tags", "--format", "%(refname:short) %(*objectname) %(objectname)"],
                          capture_output=True, text=True).stdout.split("\n")
    found = []
    for line in refs:
        parts = line.split()
        if parts and "-rc." in parts[0]:
            found.append((int(parts[0].rsplit(".", 1)[1]), parts[0], parts[1] if len(parts) > 2 else parts[-1]))
    return sorted(found)
def gate_of(rc):
    return "Gate 1 (rc): publish %s as a pre-release" % rc if state["polls"][rc] <= (state.get("gate", 0) + 1) // 2 \
        else "Gate 2 (final): release %s from %s" % (rc.split("-rc.")[0], rc)
if a[:2] == ["auth", "status"]: sys.exit(0)
if a[:1] == ["api"]:
    if "-X" in a: sys.exit(0)
    out(state.get("milestones", []))
if a[:2] == ["issue", "list"]: out(state.get("issues", []))
if a[:2] == ["run", "list"] and "release.yaml" in a:
    if state.get("interrupt"):                 # Ctrl+C in make release while it waits
        state["interrupt"] = False
        save()
        import signal
        os.kill(os.getppid(), signal.SIGINT)
        sys.exit(1)
    commit = a[a.index("--commit") + 1]
    mine = [(n, rc, c) for n, rc, c in rcs() if c == commit]
    if not mine:
        out([])
    _, rc, c = mine[-1]
    state.setdefault("polls", {})
    state.setdefault("runs", {})
    if rc not in state["runs"]:
        state["runs"][rc] = 8 + len(state["runs"])
    state["polls"][rc] = state["polls"].get(rc, 0) + 1
    waiting = state["polls"][rc] <= state.get("gate", 0)
    tag = rc.split("-rc.")[0]
    if not waiting and state.get("release", "success") == "success" and state.get("publishes", True):
        if not subprocess.run(["git", "--git-dir", origin, "rev-parse", "-q", "--verify", "refs/tags/" + tag], capture_output=True).stdout:
            subprocess.run(["git", "--git-dir", origin, "tag", "-a", tag, "-m", tag + ": made by the run", c], check=True)
    save()
    out([{"databaseId": state["runs"][rc], "status": "waiting" if waiting else "completed", "headBranch": rc,
          "conclusion": "" if waiting else state.get("release", "success"), "url": "https://example/release-run"}])
if a[:2] == ["run", "view"]:
    rc = next((r for r, i in state.get("runs", {}).items() if str(i) == a[2]), "v4.3.0-rc.1")
    if state["polls"][rc] <= state.get("gate", 0):
        out({"jobs": [{"name": gate_of(rc), "status": "waiting", "conclusion": ""}]})
    out({"jobs": [{"name": n, "status": "completed", "conclusion": "success"} for n in ["Verify %s (stamped, attested, on top of main, tag free)" % rc,
                  "golangci-lint", "govulncheck", "Build linux/amd64", "Draft %s" % rc, "Docker Hub image", "GHCR image",
                  "Gate 1 (rc): publish %s as a pre-release" % rc, "Gate 2 (final)", "Publish", "Announce the result"]]})
if a[:2] == ["release", "view"]:
    if "-rc." in a[2]:
        out({"url": "https://example/rc", "isDraft": False, "assets": []})
    packages = ["shint_4.3.0_%s.deb" % d for d in ("amd64", "arm64", "armhf", "ppc64el")] + ["shint-4.3.0-1.%s.rpm" % r for r in ("x86_64", "aarch64", "armv7hl", "ppc64le")]
    names = state.get("assets", ["shint.linux.amd64", "shint.linux.amd64.sha256", "SHA256SUMS", "shint.intoto.jsonl", "shint.sboms.zip",
                                 "shint.reports.zip"] + [f for p in packages for f in (p, p + ".sha256")])
    out({"assets": [{"name": n} for n in names], "url": "https://example/release", "isDraft": state.get("draft", False)})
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
    "RELEASE_DOCS_CMD": "true", "RELEASE_COVERAGE_CMD": "true", "RELEASE_README_CMD": "true", "RELEASE_POLL": "0", "RELEASE_VERIFY_BINARY": "0", "RELEASE_YES": "1",
    "RELEASE_PROFILE_CMD": "mkdir -p .profiling/{tag}/2026-11-15T000000Z && echo '{\"tag\": \"{tag}\"}' > .profiling/{tag}/2026-11-15T000000Z/summary.json",
}


# The Roadmap rows the tests start from. The README - tagline, badges, support line, which
# readme-reconcile.py puts back if they are missing - is main's real one, and so is the rest of
# ROADMAP.md, but the table is fixed, so the tests do not depend on how far the real roadmap has got.
ROADMAP = """| Release | Sprint | What it brings |
|---|---|---|
| **v4.2.1** | Released Sep 23 | Fixes |
| [**v4.2.2**](releases/v4.2.2.md) | Released Sep 26 | `dns` reads the hosts file |
| **v4.3.0** | Nov 2 - Nov 15 | `tls` (certificate chain and expiry checks) |
| **v4.4.0** | Nov 16 - Nov 29 | `ip route` |
| **v4.5.x** | After Dec 13 | Patch releases only |
| **v5.0.0** | Not scheduled | The next major release |"""


def fixture_roadmap():
    with open(os.path.join(TOP, "ROADMAP.md")) as f:
        lines = f.read().split("\n")
    h = lines.index("# Roadmap")
    start = next(i for i in range(h, len(lines)) if lines[i].startswith("|"))
    end = next(i for i in range(start, len(lines)) if not lines[i].startswith("|"))
    return "\n".join(lines[:start] + ROADMAP.split("\n") + lines[end:])


class Fixture(unittest.TestCase):
    """A bare origin with main (and a v4.2.2 tag), cloned into work/."""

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
        with open(os.path.join(TOP, "readme.md")) as f:
            self.put(seed, "readme.md", f.read())
        self.put(seed, "ROADMAP.md", fixture_roadmap())
        for s in ("readme-reconcile.py", "release-check.sh"):
            shutil.copy(os.path.join(HERE, s), os.path.join(seed, ".github", "scripts", s))
        self.git(seed, "init", "-q", "-b", "main")
        self.git(seed, "add", "-A")
        self.git(seed, "commit", "-q", "-m", "main")
        self.git(seed, "tag", "-a", "v4.2.2", "-m", "v4.2.2")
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
        """release/v4.3.0 started, with a Summary and a changelog entry, committed."""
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


class Start(Fixture):
    def test_it_creates_and_pushes_the_branch_the_heading_and_the_page(self):
        rc, out = self.release("start", "4.3.0")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.git(self.work, "rev-parse", "--abbrev-ref", "HEAD"), "release/v4.3.0")
        self.assertIsNotNone(self.origin_ref("refs/heads/release/v4.3.0"))
        self.assertIn("## v4.3.0 - unreleased\n\n## v4.2.2 - 2026-09-26", self.read("CHANGELOG.md"))
        page = self.read("branch_readme.md")
        self.assertTrue(page.startswith("# shint v4.3.0 - work in progress"), page[:60])
        self.assertRegex(page, r"(?m)^Summary:$")
        self.assertRegex(page, r"(?m)^## To do\n\n- \[ \] ")
        self.assertIn("after the v4.2.2 tag", page)
        self.assertFalse(os.path.exists(os.path.join(self.work, "releases", "v4.3.0.md")))
        self.assertEqual(self.git(self.work, "log", "-1", "--format=%s"), "release: start v4.3.0")
        # main's roadmap on origin: the row links to the branch's page, and the branch has it too
        link = "| [**v4.3.0**](https://github.com/dmartsapp/shint/blob/release/v4.3.0/branch_readme.md) | Nov 2 - Nov 15 |"
        main_roadmap = subprocess.run(["git", "show", "main:ROADMAP.md"], cwd=self.origin, capture_output=True, text=True).stdout
        self.assertIn(link, main_roadmap)
        self.assertIn(link, self.read("ROADMAP.md"))
        self.assertEqual(self.git(self.work, "log", "-1", "--format=%s", "HEAD~1"), "docs: roadmap - v4.3.0's row links to its working page")
        self.assertEqual(self.origin_ref("refs/heads/main"), self.git(self.work, "rev-parse", "HEAD~1"))

    def test_a_release_with_no_roadmap_row_gets_an_in_progress_one(self):
        rc, out = self.release("start", "4.2.3")
        self.assertEqual(rc, 0, out)
        self.assertIn("| [**v4.2.3**](https://github.com/dmartsapp/shint/blob/release/v4.2.3/branch_readme.md) | In progress | In progress - see its working page. |",
                      self.read("ROADMAP.md"))
        lines = self.read("ROADMAP.md").split("\n")
        at = lambda v: next(i for i, l in enumerate(lines) if "**%s**" % v in l)
        self.assertLess(at("v4.2.2"), at("v4.2.3"))
        self.assertLess(at("v4.2.3"), at("v4.3.0"))

    def test_it_refuses_an_existing_branch_and_a_bad_version(self):
        self.assertEqual(self.release("start", "4.3.0")[0], 0)
        self.git(self.work, "switch", "-q", "main")
        rc, out = self.release("start", "4.3.0")
        self.assertEqual(rc, 1)
        self.assertIn("already exists", out)
        rc, out = self.release("start", "v4.3")
        self.assertEqual(rc, 1)
        self.assertIn("VERSION must look like", out)


class Refusals(Fixture):
    def test_a_branch_that_is_not_a_release_branch(self):
        rc, out = self.release()
        self.assertEqual(rc, 1)
        self.assertIn("run this on a release branch", out)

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
        before_main = self.origin_ref("refs/heads/main")
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        head = self.git(self.work, "rev-parse", "HEAD")
        self.assertEqual(self.origin_ref("refs/heads/main"), head)
        self.assertEqual(self.origin_ref("refs/tags/v4.3.0^{commit}"), head)
        self.assertNotEqual(before_main, head)
        # stamped from the branch name and the clock
        self.assertIn('Version string = "4.3.0"', self.read("main.go"))
        self.assertIn("## v4.3.0 - 2026-11-15", self.read("CHANGELOG.md"))
        self.assertTrue(self.read("releases/v4.3.0.md").startswith("# shint v4.3.0 - released 2026-11-15"))
        self.assertFalse(os.path.exists(os.path.join(self.work, "branch_readme.md")))
        self.assertIn("- [x] every target and bug below is done", self.read("releases/v4.3.0.md"))
        # the profile of the stamped tree is in the release commit
        self.assertEqual(self.git(self.work, "ls-files", ".profiling"), ".profiling/v4.3.0/2026-11-15T000000Z/summary.json")
        # main's roadmap: only the row, from the Summary, linking to the record; the README untouched
        self.assertIn("| [**v4.3.0**](releases/v4.3.0.md) | Released Nov 15 | `tls` checks certificates |", self.read("ROADMAP.md"))
        self.assertEqual(self.git(self.work, "diff", before_main, "HEAD", "--", "readme.md"), "")
        diff = self.git(self.work, "diff", "-U0", before_main, "HEAD", "--", "ROADMAP.md")
        changed = [l for l in diff.splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        self.assertTrue(changed and all(re.match(r"^[-+]\| \[?\*\*v\d+\.\d+\.(\d+|x)\*\*(\]\([^)]*\))? \|", l) for l in changed), changed)
        # the messages
        msg = self.git(self.work, "log", "-1", "--format=%B")
        self.assertTrue(msg.startswith("release: `tls` checks certificates (v4.3.0)"), msg[:80])
        self.assertIn("Full changelog for v4.3.0", msg)
        self.assertIn("**`tls` is new.**", msg)
        self.assertNotRegex(msg, r"(?i)co-authored-by|generated with")
        # release.py never makes vX.Y.Z: it pushes the rc tag, which starts the run, and the run (here
        # the fake) makes the tag after the approvals - its message is release-tag.sh's (test-release-tag.sh)
        self.assertEqual(self.origin_ref("refs/tags/v4.3.0-rc.1^{commit}"), head)
        self.assertEqual(self.git(self.work, "tag", "-l", "--format=%(contents:subject)", "v4.3.0-rc.1"), "v4.3.0-rc.1: a release candidate for v4.3.0")
        with open(self.state + ".log") as f:
            calls = f.read()
        self.assertNotIn("workflow run", calls)
        self.assertNotRegex(calls, r"(?m)^push|tag -a")
        self.assertEqual(self.git(self.work, "tag", "-l", "--format=%(contents:subject)", "v4.3.0"), "v4.3.0: made by the run")
        self.assertIn("v4.3.0 is released", out)
        self.assertIn("roadmap   | [**v4.3.0**](releases/v4.3.0.md) | Released Nov 15 |", out)   # the summary card shows the row
        self.assertIn("every binary and package has its checksum; SHA256SUMS, shint.intoto.jsonl, shint.sboms.zip and shint.reports.zip are there", out)
        self.assertIn("release https://example/release: 1 binaries, 22 assets", out)
        self.assertRegex(out, r"Docker Hub image +success")                 # the Release run's jobs, one line each

    def test_a_release_without_its_files_is_not_released(self):
        self.ready()
        self.set_gh(assets=["shint.linux.amd64", "shint.linux.amd64.sha256", "shint_4.3.0_amd64.deb"])
        rc, out = self.release()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("FAIL missing: shint_4.3.0_amd64.deb.sha256, shint_4.3.0_arm64.deb, shint_4.3.0_arm64.deb.sha256, "
                      "shint_4.3.0_armhf.deb, shint_4.3.0_armhf.deb.sha256, shint_4.3.0_ppc64el.deb", out)
        self.assertIn("and 13 more", out)
        self.assertNotIn("v4.3.0 is released", out)
        self.assertEqual(self.origin_ref("refs/tags/v4.3.0^{commit}"), self.git(self.work, "rev-parse", "HEAD"))  # published all the same

    def test_a_failed_release_run_is_not_released(self):
        self.ready()
        self.set_gh(release="failure")
        rc, out = self.release()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("the Release run ended 'failure' and v4.3.0 was not released: https://example/release-run", out)
        self.assertIn("taken back off", out)
        self.assertIn("Draft v4.3.0-rc.1", out)                             # each job's result is shown
        self.assertNotIn("v4.3.0 is released", out)
        self.assertIsNone(self.origin_ref("refs/tags/v4.3.0"))              # a failed build makes no tag
        self.assertEqual(self.origin_ref("refs/heads/main"), self.main_before)   # and main does not move
        self.assertIn("## v4.3.0 - unreleased", self.read("CHANGELOG.md"))  # the release commit came off
        # fixed: the same command stamps again and pushes the next rc
        self.set_gh(release="success")
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("pushed v4.3.0-rc.2", out)
        head = self.git(self.work, "rev-parse", "HEAD")
        self.assertEqual(self.origin_ref("refs/tags/v4.3.0^{commit}"), head)
        self.assertEqual(self.origin_ref("refs/tags/v4.3.0-rc.2^{commit}"), head)
        self.assertEqual(self.origin_ref("refs/heads/main"), head)

    def test_the_next_rc_reuses_the_profile_when_the_go_code_is_the_same(self):
        self.ready()
        self.set_gh(release="failure")
        self.assertNotEqual(self.release()[0], 0)
        self.assertFalse(os.path.exists(os.path.join(self.work, ".profiling", "v4.3.0")))   # it came off with the commit
        self.set_gh(release="success")
        self.put(self.work, "notes.md", "docs only\n")                                      # not Go code
        self.git(self.work, "add", "notes.md")
        self.git(self.work, "commit", "-q", "-m", "docs: a note")
        rc, out = self.release(RELEASE_PROFILE_CMD="false")                                  # measuring would fail
        self.assertEqual(rc, 0, out)
        self.assertIn("reusing that run, not profiling again", out)
        self.assertNotIn("$ false", out)
        self.assertEqual(self.git(self.work, "ls-files", ".profiling"), ".profiling/v4.3.0/2026-11-15T000000Z/summary.json")

    def test_changed_go_code_is_profiled_again(self):
        self.ready()
        self.set_gh(release="failure")
        self.assertNotEqual(self.release()[0], 0)
        self.set_gh(release="success")
        self.put(self.work, "extra.go", "package main\n")
        self.git(self.work, "add", "extra.go")
        self.git(self.work, "commit", "-q", "-m", "a fix")
        rc, out = self.release(RELEASE_PROFILE_CMD="false")
        self.assertEqual(rc, 1, out)
        self.assertIn("`false` failed", out)
        self.assertNotIn("reusing that run", out)

    def test_profile_again_measures_even_when_the_code_is_the_same(self):
        self.ready()
        self.set_gh(release="failure")
        self.assertNotEqual(self.release()[0], 0)
        self.set_gh(release="success")
        rc, out = self.release(RELEASE_PROFILE_CMD="false", RELEASE_PROFILE_AGAIN="1")
        self.assertEqual(rc, 1, out)
        self.assertIn("`false` failed", out)

    def test_the_run_waits_at_the_gate_and_says_where_to_approve(self):
        self.ready()
        self.set_gh(gate=4)          # polls: twice at Gate 1, twice at Gate 2, then done
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("built - waiting at Gate 1 (rc): publish v4.3.0-rc.1 as a pre-release", out)
        self.assertIn("the draft:   https://example/rc", out)
        self.assertIn("approve it:  https://example/release-run  >  Review deployments  >  rc  >  Approve and deploy", out)
        self.assertIn("v4.3.0-rc.1 is a pre-release - waiting at Gate 2 (final): release v4.3.0 from v4.3.0-rc.1", out)
        self.assertIn("approve it:      https://example/release-run  >  Review deployments  >  release  >  Approve and deploy", out)
        self.assertEqual(out.count("waiting at Gate"), 2)                   # each gate said once
        self.assertIn("v4.3.0 is released", out)

    def test_an_unapproved_run_publishes_nothing(self):
        self.ready()
        self.set_gh(gate=3, release="failure")                              # rejected at a gate
        rc, out = self.release()
        self.assertEqual(rc, 1, out)
        self.assertIn("built - waiting at Gate 1", out)
        self.assertIn("was not released", out)
        self.assertIsNone(self.origin_ref("refs/tags/v4.3.0"))
        self.assertEqual(self.origin_ref("refs/heads/main"), self.main_before)

    def test_a_green_run_that_made_no_tag_published_nothing(self):
        # the 2026-12-12 rehearsal: approved, the run green, the publish job skipped - no tag
        self.ready()
        self.set_gh(gate=3, publishes=False)
        rc, out = self.release()
        self.assertEqual(rc, 1, out)
        self.assertIn("ended 'success' and v4.3.0 was not released", out)
        self.assertNotIn("v4.3.0 is released", out)

    def test_a_release_left_as_a_draft_is_not_released(self):
        self.ready()
        self.set_gh(draft=True)
        rc, out = self.release()
        self.assertEqual(rc, 1, out)
        self.assertIn("is tagged but its release is still a draft", out)
        self.assertNotIn("v4.3.0 is released", out)

    def test_main_that_moved_is_merged_in(self):
        self.ready()
        self.git(self.seed, "pull", "-q", "--ff-only", "origin", "main")   # release-start pushed the roadmap link
        self.put(self.seed, "other.txt", "main moved\n")
        self.git(self.seed, "add", "other.txt")
        self.git(self.seed, "commit", "-q", "-m", "docs: something on main")
        self.git(self.seed, "push", "-q", "origin", "main")
        moved = self.git(self.seed, "rev-parse", "HEAD")
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("merged it in", out)
        main = self.origin_ref("refs/heads/main")
        self.assertEqual(subprocess.run(["git", "merge-base", "--is-ancestor", moved, main], cwd=self.origin).returncode, 0)

    def test_a_conflict_with_main_stops_and_changes_nothing(self):
        start = self.ready()
        self.git(self.seed, "pull", "-q", "--ff-only", "origin", "main")
        self.put(self.seed, "main.go", 'package main\n\nvar (\n\tVersion string = "4.2.9"\n)\n')
        self.git(self.seed, "commit", "-q", "-am", "main: a clashing change")
        self.git(self.seed, "push", "-q", "origin", "main")
        self.put(self.work, "main.go", 'package main\n\n// a comment\nvar (\n\tVersion string = "4.2.3"\n)\n')
        self.git(self.work, "commit", "-q", "-am", "branch: a clashing change")
        head = self.git(self.work, "rev-parse", "HEAD")
        before = self.origin_ref("refs/heads/main")
        rc, out = self.release()
        self.assertEqual(rc, 1)
        self.assertIn("does not merge cleanly", out)
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), head)
        self.assertEqual(self.git(self.work, "status", "--porcelain"), "")
        self.assertEqual(self.origin_ref("refs/heads/main"), before)
        self.assertNotEqual(start, None)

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

    def test_a_rerun_follows_the_pushed_rc_instead_of_pushing_another(self):
        self.ready()
        self.set_gh(interrupt=True)               # Ctrl+C while it waits for the run
        rc, out = self.release()
        self.assertNotEqual(rc, 0, out)
        head = self.git(self.work, "rev-parse", "HEAD")
        self.assertEqual(self.origin_ref("refs/tags/v4.3.0-rc.1^{commit}"), head)
        self.set_gh(gate=0)
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("carrying on", out)
        self.assertNotIn("rc.2", out)
        self.assertEqual(self.origin_ref("refs/tags/v4.3.0^{commit}"), head)
        self.assertEqual(self.origin_ref("refs/heads/main"), head)

    def test_without_a_terminal_or_a_yes_nothing_is_pushed(self):
        self.ready()
        before = self.origin_ref("refs/heads/main")
        env = dict(self.env)
        env.pop("RELEASE_YES")
        r = subprocess.run([sys.executable, SCRIPT], cwd=self.work, capture_output=True, text=True, env=env,
                           start_new_session=True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("no terminal", r.stderr)
        self.assertEqual(self.origin_ref("refs/heads/main"), before)
        self.assertIsNone(self.origin_ref("refs/tags/v4.3.0"))

    def test_a_published_release_only_gets_checked_again(self):
        self.ready()
        self.assertEqual(self.release()[0], 0)
        head = self.origin_ref("refs/heads/main")
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("already on origin: the release was published", out)
        self.assertEqual(self.origin_ref("refs/heads/main"), head)

    def test_includes_marks_folded_releases_shipped_in_this_one(self):
        self.ready(includes="v4.4.0")
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertRegex(self.read("ROADMAP.md"), r"(?m)^\| \*\*v4\.4\.0\*\* \| Shipped in v4\.3\.0 \|")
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

    def test_a_branch_started_before_branch_readme_still_releases(self):
        self.ready()
        os.makedirs(os.path.join(self.work, "releases"), exist_ok=True)
        self.git(self.work, "mv", "branch_readme.md", "releases/v4.3.0.md")
        self.git(self.work, "commit", "-q", "-m", "the old layout")
        rc, out = self.release()
        self.assertEqual(rc, 0, out)
        self.assertIn("| [**v4.3.0**](releases/v4.3.0.md) | Released Nov 15 |", self.read("ROADMAP.md"))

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
    """make release VERSION=X.Y.Z from anywhere: it switches to release/vX.Y.Z first."""

    def pushed_and_back_on_main(self):
        head = self.ready()
        self.git(self.work, "push", "-q", "origin", "release/v4.3.0")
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
        self.assertIn("switched to release/v4.3.0", out)
        self.assertIn("rehearsal done - nothing was pushed", out)
        self.assertEqual(self.branch(), "release/v4.3.0")
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), head)

    def test_a_clone_without_the_branch_gets_it_from_origin(self):
        head = self.pushed_and_back_on_main()
        self.git(self.work, "branch", "-q", "-D", "release/v4.3.0")
        rc, out = self.rehearse()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.branch(), "release/v4.3.0")
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), head)
        self.assertEqual(self.git(self.work, "rev-parse", "--abbrev-ref", "@{upstream}"), "origin/release/v4.3.0")

    def test_a_branch_behind_origins_is_brought_up_to_date(self):
        head = self.pushed_and_back_on_main()
        self.git(self.work, "branch", "-q", "-f", "release/v4.3.0", head + "~1")
        rc, out = self.rehearse()
        self.assertEqual(rc, 0, out)
        self.assertIn("brought up to date with origin's", out)
        self.assertEqual(self.git(self.work, "rev-parse", "HEAD"), head)

    def test_a_branch_ahead_of_origins_keeps_its_commits(self):
        self.pushed_and_back_on_main()
        self.git(self.work, "switch", "-q", "release/v4.3.0")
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
        self.git(self.work, "switch", "-q", "-C", "release/v4.3.0", head + "~1")
        self.put(self.work, "notes.txt", "local\n")
        self.git(self.work, "add", "notes.txt")
        self.git(self.work, "commit", "-q", "-m", "local only")
        mine = self.git(self.work, "rev-parse", "HEAD")
        self.git(self.work, "switch", "-q", "main")
        rc, out = self.rehearse()
        self.assertEqual(rc, 1, out)
        self.assertIn("have diverged", out)
        self.assertEqual(self.git(self.work, "rev-parse", "release/v4.3.0"), mine)

    def test_a_release_never_started_or_a_bad_version_stops_it(self):
        rc, out = self.rehearse("4.9.0")
        self.assertEqual(rc, 1, out)
        self.assertIn("make release-start VERSION=4.9.0", out)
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

class Gate2(unittest.TestCase):
    """What make release says at Gate 2 about the rc's assurance report."""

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
