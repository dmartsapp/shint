#!/usr/bin/env python3
"""Start and publish a shint release, each with one command (#171).

    make release START=4.6.2            python3 .github/scripts/release.py start 4.6.2
    make release VERSION=4.6.1          python3 .github/scripts/release.py 4.6.1
    make release                        python3 .github/scripts/release.py      (on release/v4.6)
    make release DRY_RUN=1              python3 .github/scripts/release.py --dry-run [4.6.1]

A minor has one branch, its line release/vX.Y, for x.y.0 and every patch. The version is the
newest heading of the line's CHANGELOG.md. A line takes nothing from main.

`start` opens a version: a new minor (X.Y.0) makes release/vX.Y from the last release's tag; a
patch opens on its line. Both add "## vX.Y.Z - unreleased" to CHANGELOG.md and the working page
branch_readme.md - the scope, bugs, changes and to-dos - commit and push.

Without a subcommand, on release day: with a version, from any branch of a clean checkout (it
switches to the line and brings it up to date); without one, on the line. Then:

  prepare - local, nothing pushed
    1. preflight: a clean tree, the tag free, the changelog section has entries,
       branch_readme.md has a Summary and nothing unchecked under "To do"
    2. stamped: branch_readme.md moved to releases/vX.Y.Z.md; the version and today's date -
       never typed - into main.go, the changelog heading and the page's title; main's README, ROADMAP.md and LIMITATIONS.md
    3. make profile TAG=vX.Y.Z on the stamped tree, into .profiling/vX.Y.Z/<time>/
    4. the release commit, its message generated from the changelog
    5. attest.sh (make check, signed, on this exact commit), make test-live, and
       release-check; a failure undoes the release commit and stops
  "Release vX.Y.Z?"
    6. an older rc's run still waiting is cancelled; the release commit goes to the line,
       together with the tag vX.Y.Z-rc.N. The rc run (release.yaml) builds everything and
       waits at Gate 1; approved, the draft becomes the pre-release
  "Release vX.Y.Z from vX.Y.Z-rc.N?" - test the pre-release first
    7. the tag vX.Y.Z on the same commit. The final run (final.yaml) waits at Gate 2;
       approved, it publishes the rc's own files. Nothing is built again
    8. for the newest released line, main gets the line's files and keeps its own (MAIN_OWNS),
       in a merge commit. An older line's patch never goes to main
    9. every job's result shown, the binaries counted, this machine's binary downloaded and its
       checksum, attestation and --version checked, the milestone closed
   10. a pull request into `docs`, dev/docs/vX.Y.Z, with what the release changes there: the
       roadmap, coverage, platform results and changelog page. It is merged and published by hand

Every step recognises work already done, so after a failure, a "no" or Ctrl+C the same command
continues where it stopped. A rejected rc stays on the line: fix it by pull request, and the
next make release stamps again and pushes the next rc. --dry-run runs the prepare stage in a
throw-away clone with pushing disabled, and leaves the clone for you to look at.

Environment, all optional: NO_ATTEST=1 (make check without the signed report: the run's guard
then refuses the rc - for a rehearsal), SKIP_LIVE=1 (no make test-live), RELEASE_YES=1 (answer
both questions yes), RELEASE_ALLOW_OPEN_TODOS=1 (open to-dos allowed: a rehearsal, rejected at
Gate 1). For the tests only: RELEASE_TODAY, RELEASE_CHECK_CMD, RELEASE_LIVE_CMD,
RELEASE_PROFILE_CMD ({tag} is replaced), RELEASE_POLL, RELEASE_VERIFY_BINARY=0, GH.

Standard library only, like docs/build.py.
"""
import datetime
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

# Importing downloads.py must not leave a __pycache__ in the working tree: an untracked file
# makes the tree "dirty" for the next step.
sys.dont_write_bytecode = True

REPO = os.environ.get("GH_REPO", "dmartsapp/shint")
# The files a release offers for download (.github/scripts/downloads.py).
_spec = importlib.util.spec_from_file_location("downloads", os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads.py"))
downloads = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(downloads)
TAG_RE = re.compile(r"^v\d+\.\d+\.\d+$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
LINE_RE = re.compile(r"^release/v(\d+\.\d+)$")
MARKER = "Full changelog for v%s"          # release-check.sh and the GitHub release look for it
# What main keeps as its own when a line is merged into it: the documentation (branch `docs`),
# the README, and what GitHub reads or runs from the default branch only. Everything else on
# main is the newest released line's, file for file.
MAIN_OWNS = ["docs", "drafts", "wiki", "ROADMAP.md", "LIMITATIONS.md", "readme.md", "CNAME", "index.html", ".nojekyll", ".github/dependabot.yml",
             ".github/workflows/docs.yaml", ".github/workflows/scorecard.yaml", ".github/workflows/vulncheck-daily.yaml",
             ".github/scripts/docs-site.py", ".github/scripts/test_docs_site.py", ".github/scripts/vulncheck-daily.py",
             ".github/scripts/test_vulncheck_daily.py", ".github/scripts/waiting.py"]


class Stop(Exception):
    """A reason to stop, written for the person running the release."""


# --- running things -------------------------------------------------------------------

def run(*args, check=True, quiet=True, env=None):
    """Run a command; return its stdout. quiet=False streams the output instead."""
    full_env = dict(os.environ, **(env or {}))
    if quiet:
        r = subprocess.run(args, capture_output=True, text=True, env=full_env)
    else:
        r = subprocess.run(args, text=True, env=full_env)
    if check and r.returncode != 0:
        detail = ((r.stderr or "") + (r.stdout or "")).strip() if quiet else ""
        raise Stop("`%s` failed (exit %d)%s" % (" ".join(args), r.returncode, (": " + detail[:400]) if detail else ""))
    return (r.stdout or "").strip() if quiet else ""


def ok(*args):
    return subprocess.run(args, capture_output=True, text=True).returncode == 0


def git(*args, **kw):
    return run("git", *args, **kw)


def gh(*args, **kw):
    return run(os.environ.get("GH", "gh"), *args, **kw)


def gh_json(*args, default=None):
    try:
        return json.loads(gh(*args) or "null")
    except (Stop, ValueError):
        return default


def shell(cmd):
    """A make target or a test hook; its output goes straight to the terminal."""
    print("  $ " + cmd, flush=True)
    return subprocess.run(cmd, shell=True).returncode == 0


def step(text):
    print("\n==> " + text, flush=True)


def say(text):
    print("  " + text, flush=True)


def poll_seconds():
    return float(os.environ.get("RELEASE_POLL", "10"))


# --- what the repository says ------------------------------------------------------------

def read(path):
    with open(path) as f:
        return f.read()


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def key(version):
    return tuple(int(x) for x in version.lstrip("v").split("."))


def line_of(version):
    return "release/v" + version.rsplit(".", 1)[0]


def current_line():
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    if not LINE_RE.match(branch):
        raise Stop("run this on a release line (release/vX.Y), or name the version: make release VERSION=X.Y.Z; this is '%s'" % branch)
    return branch


def branch_version():
    """The version the line is on: its changelog's newest heading."""
    branch = current_line()
    m = re.search(r"^## v(\d+\.\d+\.\d+) - ", read("CHANGELOG.md"), re.M)
    if not m or line_of(m.group(1)) != branch:
        raise Stop("CHANGELOG.md's newest section is %s, not a version of %s - open one: make release START=X.Y.Z"
                   % ("v" + m.group(1) if m else "missing", branch))
    return m.group(1)


def released():
    """Every released version's tag, oldest first."""
    return sorted((t for t in git("tag", "--list", "v*").split() if TAG_RE.match(t)), key=key)


def changelog_section(version, text=None):
    """(the heading's date or 'unreleased', the section's body) - or (None, None)."""
    text = read("CHANGELOG.md") if text is None else text
    m = re.search(r"^## v%s - (.+)$" % re.escape(version), text, re.M)
    if not m:
        return None, None
    rest = text[m.end():]
    nxt = re.search(r"^## ", rest, re.M)
    return m.group(1).strip(), (rest[:nxt.start()] if nxt else rest).strip("\n")


def bullets(body):
    """The first bold phrase of every entry, or its first 90 characters."""
    out = []
    for line in body.splitlines():
        if line.startswith("- "):
            m = re.search(r"\*\*(.+?)\*\*", line)
            out.append((m.group(1) if m else line[2:])[:90])
    return out


def working_page(version):
    """(path, summary, includes, unchecked to-dos). The page is branch_readme.md while the
    release is in flight; the release commit moves it to releases/vX.Y.Z.md (which is also
    where a branch started before branch_readme.md keeps it)."""
    path = "branch_readme.md"
    if not os.path.exists(path):
        path = "releases/v%s.md" % version
    if not os.path.exists(path):
        raise Stop("branch_readme.md is missing: it is the line's working page, and its Summary line is the "
                   "release's one-line description (make release START=X.Y.Z creates it)")
    text = read(path)
    m = re.search(r"^Summary:[ \t]*(.*)$", text, re.M)
    summary = m.group(1).strip() if m else ""
    if not summary:
        raise Stop("%s has no 'Summary:' line - one plain-language sentence for the "
                   "roadmap and the release commit, like: Summary: `tls` checks certificates, and `nmap` takes port lists" % path)
    m = re.search(r"^Includes:[ \t]*(.*)$", text, re.M)
    includes = [t for t in re.split(r"[,\s]+", m.group(1).strip()) if t] if m else []
    for t in includes:
        if not TAG_RE.match(t) or t == "v" + version:
            raise Stop("%s: 'Includes:' lists other releases folded into this one, like v4.4.0; got %r" % (path, t))
    todo = re.search(r"^## To do[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    unchecked = re.findall(r"^\s*[-*] \[ \] (.+)$", todo.group(1), re.M) if todo else []
    return path, summary, includes, unchecked


def is_release_commit(version, ref="HEAD"):
    return MARKER % version in git("log", "-1", "--format=%B", ref)


def is_ancestor(a, b):
    return ok("git", "merge-base", "--is-ancestor", a, b)


def remote_tag(tag):
    return git("ls-remote", "--tags", "origin", "refs/tags/" + tag) != ""


def local_tag(tag):
    return ok("git", "rev-parse", "-q", "--verify", "refs/tags/" + tag)


def open_issues(milestones):
    found = []
    for title in milestones:
        for i in gh_json("issue", "list", "--repo", REPO, "--milestone", title, "--state", "open",
                         "--json", "number,title", default=[]) or []:
            found.append("#%s %s (%s)" % (i["number"], i["title"], title))
    return found


# --- start --------------------------------------------------------------------------------

PAGE = """# shint {tag} - work in progress

Summary:
Includes:

> The working page for {tag}, on `{branch}`: what the release is meant to deliver, the bugs it fixes, what changed, and what is left to do - kept up to date as the line moves. **`Summary:`** is the one plain-language line the roadmap will show for this release; **`Includes:`** names releases folded into this one (like `v4.4.0`), if any. `make release` reads both, refuses to publish while anything under **To do** is unchecked, and moves this file to `releases/{tag}.md` in the release commit, as the release's record.

| | |
|---|---|
| Milestone | {milestone} |
| Built on | {previous} |
| Everything since then | [{previous}...{branch}](https://github.com/{repo}/compare/{previous}...{branch}) |

## To do

- [ ] every target and bug below is done, or moved to a later milestone
- [ ] the changelog has an entry for every change a user would notice
- [ ] `Summary:` above says what this release is, in plain language
- [ ] every platform test run for this release has its results file committed in `test/platforms/results/` (`.root.txt` for a run as root)
- [ ] the release pipeline is unchanged since {previous}, or changed only as [the freeze](https://shint.dmarts.app/docs/tech-release.html#the-release-pipeline-is-frozen) allows - a fix, a change GitHub forced, an update of a pinned action or tool, or an exception with its issue, listed here (`git diff --stat {previous} -- .github Makefile Dockerfile` shows what changed)

## Targets

| Target | Issue | State |
|---|---|---|

## Bugs

| Issue | State |
|---|---|

## Other changes
"""


BRANCH_PAGE = "branch_readme.md"


def start(version):
    """Open a version: a new minor's line from the last release's tag, or a patch on its line."""
    if not VERSION_RE.match(version):
        raise Stop("VERSION must look like 4.4.0, got %r" % version)
    tag, branch = "v" + version, line_of(version)
    clean_tree()
    step("start %s" % tag)
    git("fetch", "-q", "origin", "--tags")
    if local_tag(tag) or remote_tag(tag):
        raise Stop("the tag %s already exists" % tag)
    exists = ok("git", "rev-parse", "-q", "--verify", "refs/heads/" + branch) or git("ls-remote", "--heads", "origin", branch) != ""
    before = [t for t in released() if key(t) < key(tag)]
    if version.endswith(".0"):
        if exists:
            raise Stop("%s already exists" % branch)
        if not before:
            raise Stop("there is no release to start %s from" % branch)
        previous = before[-1]
        git("switch", "-q", "--no-track", "-c", branch, previous)
    else:
        if not exists:
            raise Stop("there is no %s, so %s has no line to go on" % (branch, tag))
        mine = [t for t in before if line_of(t[1:]) == branch]
        if not mine:
            raise Stop("%s has no release yet: a patch comes after it" % branch)
        previous = mine[-1]
        to_line(branch)
        if changelog_section(version)[0] is not None:
            raise Stop("%s is already open on %s" % (tag, branch))

    text = read("CHANGELOG.md")
    m = re.search(r"^## v", text, re.M)
    at = m.start() if m else len(text)
    write("CHANGELOG.md", text[:at] + "## %s - unreleased\n\n" % tag + text[at:])
    ms = next((m for m in gh_json("api", "repos/%s/milestones?state=open&per_page=100" % REPO, default=[]) or []
               if m.get("title") == tag), None)
    if ms:
        due = (" - due %s" % ms["due_on"][:10]) if ms.get("due_on") else " - no due date"
        milestone = "[%s](https://github.com/%s/milestone/%s)%s" % (tag, REPO, ms["number"], due)
    else:
        milestone = "%s (no milestone found - create it: gh api repos/%s/milestones -f title=%s)" % (tag, REPO, tag)
    write(BRANCH_PAGE, PAGE.format(tag=tag, branch=branch, milestone=milestone, previous=previous, repo=REPO))
    git("add", "CHANGELOG.md", BRANCH_PAGE)
    git("commit", "-q", "-m", "release: start %s" % tag)
    git("push", "-q", "-u", "origin", branch)
    say("%s is open on %s, after %s: keep %s (Summary, To do, targets, bugs) and the" % (tag, branch, previous, BRANCH_PAGE))
    say("'## %s - unreleased' section of CHANGELOG.md up to date; on release day, run: make release" % tag)


# --- prepare ------------------------------------------------------------------------------

def today():
    fixed = os.environ.get("RELEASE_TODAY")
    if fixed:
        return datetime.date.fromisoformat(fixed).isoformat()
    return datetime.date.today().isoformat()


def stamp(path, pattern, replacement, what):
    text = read(path)
    new, n = re.subn(pattern, replacement, text, count=1, flags=re.M)
    if n != 1:
        raise Stop("could not stamp %s in %s" % (what, path))
    write(path, new)


def prepare(version, summary, includes, page, day):
    tag = "v" + version
    base = git("rev-parse", "HEAD")

    step("stamp %s, dated %s" % (tag, day))
    stamp("main.go", r'^(\s*Version\s+string\s*=\s*")[^"]*(")', r"\g<1>%s\g<2>" % version, "the Version")
    say("main.go: Version = \"%s\"" % version)
    # A date is there already when an earlier rc of this version was rejected: dated again.
    stamp("CHANGELOG.md", r"^## %s - .+$" % re.escape(tag), "## %s - %s" % (tag, day), "the '%s' heading" % tag)
    say("CHANGELOG.md: ## %s - %s" % (tag, day))
    record = "releases/%s.md" % tag
    if page != record:
        os.makedirs("releases", exist_ok=True)
        git("mv", "-f", page, record)
        say("%s -> %s (the release's record)" % (page, record))
        page = record
    stamp(page, r"^# .*$", "# shint %s - released %s" % (tag, day), "the title")
    say("%s: released %s" % (page, day))
    for name in ("readme.md", "ROADMAP.md", "LIMITATIONS.md"):     # published on main; the release carries them as they are
        if ok("git", "cat-file", "-e", "origin/main:" + name):
            git("checkout", "-q", "origin/main", "--", name)
            say("%s: main's" % name)

    profile(tag, base)

    step("the release commit")
    _, body = changelog_section(version)
    git("add", "-A")
    message = "release: %s (%s)\n\n%s\n%s\n%s\n%s\n\n%s\n" % (
        summary, tag, summary,
        ("\nIncludes %s, folded into this release.\n" % ", ".join(includes)) if includes else "",
        MARKER % version, "=" * len(MARKER % version), body)
    commit(message)
    say("%s %s" % (git("rev-parse", "--short", "HEAD"), git("log", "-1", "--format=%s")))
    return base


# What a profile measures: the binary and the Go tests, so the Go code - the same files
# test/profile/profile.py compares when it imports a run made elsewhere.
PROFILE_CODE = ["*.go", "go.mod", "go.sum"]


def profile_key(tag):
    """A hash of the tag and of the Go code as it is on disk (stamped). The same key means the
    same build and the same tests, so a profile made with it measured this release."""
    files = sorted(f for f in git("ls-files", "-co", "--exclude-standard", "--", *PROFILE_CODE).split("\n")
                   if f and os.path.isfile(f))
    h = hashlib.sha256(tag.encode() + b"\0")
    for f in files:
        with open(f, "rb") as fh:
            h.update(f.encode() + b"\0" + hashlib.sha256(fh.read()).digest())
    return h.hexdigest()[:16]


def profile_cache():
    return os.path.join(git("rev-parse", "--git-dir"), "profile-cache")


def runs_in(where):
    return sorted(d for d in (os.listdir(where) if os.path.isdir(where) else []) if os.path.isfile(os.path.join(where, d, "summary.json")))


def profile(tag, base):
    """make profile TAG=vX.Y.Z on the stamped tree, so the release commit carries its runtime stats.
    The profile measures the tree it is about to be committed from: a profile cannot be part of
    the commit it measured, so it runs just before. A failure undoes the stamping.
    A rejected rc takes the release commit off, and its profile with it. The next rc with the
    same Go code gets that profile back from .git/profile-cache instead of measuring again
    (about 5 minutes); RELEASE_PROFILE_AGAIN=1 measures anyway."""
    step("profile %s" % tag)
    where = os.path.join(".profiling", tag)
    existed = os.path.isdir(where)
    cmd = os.environ.get("RELEASE_PROFILE_CMD", "make profile TAG={tag}").replace("{tag}", tag)
    key = profile_key(tag)
    cached = os.path.join(profile_cache(), key)
    kept = runs_in(cached)

    def undo(why):
        git("reset", "-q", "--hard", base)
        if not existed:
            shutil.rmtree(where, ignore_errors=True)
        raise Stop("%s. The stamping was undone (the branch is at %s, as before); fix it and run make release "
                   "again." % (why, base[:10]))

    if kept and os.environ.get("RELEASE_PROFILE_AGAIN") != "1":
        run_name = kept[-1]
        if not os.path.isdir(os.path.join(where, run_name)):
            shutil.copytree(os.path.join(cached, run_name), os.path.join(where, run_name))
        say("the Go code (%s) is the same as when %s/%s was measured: reusing that run, not profiling again "
            "(RELEASE_PROFILE_AGAIN=1 measures anyway)" % (", ".join(PROFILE_CODE), where, run_name))
    else:
        # A rejected rc's commit stays on the line, with a profile of code that has changed since.
        for d in runs_in(where) if rc_tags(tag) else []:
            with open(os.path.join(where, d, "summary.json")) as f:
                if not json.load(f).get("imported"):
                    shutil.rmtree(os.path.join(where, d))
        before = set(runs_in(where))
        if not shell(cmd):
            undo("`%s` failed" % cmd)
        made = [d for d in runs_in(where) if d not in before]
        if not made:
            undo("`%s` wrote no run under %s/" % (cmd, where))
        # keep it for the next rc: one entry, the latest profile
        shutil.rmtree(profile_cache(), ignore_errors=True)
        shutil.copytree(os.path.join(where, made[-1]), os.path.join(cached, made[-1]))
        run_name = made[-1]
    runs = runs_in(where)
    say("%s/%s: this release's runtime stats, going into the release commit" % (where, run_name))
    # The other platforms' runs were filed earlier with make profile IMPORT= (#132): name every
    # machine the release was measured on, so a missing one is seen before the release goes out.
    for d in runs:
        try:
            with open(os.path.join(where, d, "summary.json")) as f:
                s = json.load(f)
        except (OSError, ValueError):
            continue
        m = s.get("machine", {})
        say("  profiled on %s %s (machine %s)%s" % (m.get("os_version") or m.get("os", "?"), m.get("arch", ""), m.get("id", "?"),
                                                   ", imported" if s.get("imported") else ""))


def commit(message):
    r = subprocess.run(["git", "commit", "-q", "--allow-empty", "-F", "-"], input=message, text=True, capture_output=True)
    if r.returncode != 0:
        raise Stop("git commit failed: " + (r.stderr or r.stdout).strip()[:300])


def verify_locally(version, base, dry_run):
    """The checks, on the release commit. A failure takes the release commit back off."""
    def undo(why):
        if base:
            git("reset", "-q", "--hard", base)
            raise Stop("%s. The release commit was taken back off the branch (it is now at %s, as before "
                       "the stamping); fix it on the branch, commit, and run make release again." % (why, base[:10]))
        raise Stop(why + ". Fix it on the branch, commit, and run make release again.")

    step("checks on the release commit")
    if "RELEASE_CHECK_CMD" in os.environ:
        check = os.environ["RELEASE_CHECK_CMD"]
    else:
        check = "make check" if dry_run or os.environ.get("NO_ATTEST") == "1" else "bash .github/scripts/attest.sh"
    if not shell(check):
        undo("`%s` failed" % check)
    if os.environ.get("SKIP_LIVE") != "1":
        live = os.environ.get("RELEASE_LIVE_CMD", "make test-live")
        if not shell(live):
            undo("`%s` failed" % live)
    env = {"NO_FETCH": "1"} if dry_run else {}
    r = subprocess.run(["bash", ".github/scripts/release-check.sh"], env=dict(os.environ, **env))
    if r.returncode != 0:
        undo("release-check failed")


# --- publish ------------------------------------------------------------------------------

def ask(question):
    """One yes-or-no question, on the terminal. Only y is a yes."""
    if os.environ.get("RELEASE_YES") == "1":
        return True
    try:
        with open("/dev/tty") as tty:
            # Throw away whatever was typed while the checks ran: an Enter pressed during the
            # profile once answered this question "no" before it was asked (v4.6.0).
            try:
                import termios
                termios.tcflush(tty.fileno(), termios.TCIFLUSH)
            except (ImportError, OSError):
                pass
            print("\n%s [y/N] " % question, end="", flush=True)
            answer = tty.readline().strip()
            if answer.lower() in ("y", "yes"):
                return True
            say("the answer was %r, not y" % answer)
            return False
    except OSError:
        raise Stop("no terminal to ask '%s' on - run make release in a terminal (or RELEASE_YES=1)" % question.split("?")[0])


def last_release(tag):
    """The release before tag on its line, or before it at all for a new minor."""
    before = [t for t in released() if key(t) < key(tag)]
    if not before:
        raise Stop("there is no release before %s" % tag)
    return before[-1]


def summary_card(version, summary, includes, issues):
    tag = "v" + version
    day, body = changelog_section(version)
    step("ready to publish %s" % tag)
    say("commit    %s %s" % (git("rev-parse", "--short", "HEAD"), git("log", "-1", "--format=%s")))
    say("date      %s" % day)
    say("summary   %s" % summary)
    if includes:
        say("includes  %s" % ", ".join(includes))
    say("changes   %s since %s" % (git("diff", "--shortstat", last_release(tag), "HEAD"), last_release(tag)))
    for b in bullets(body):
        say("  - " + b)
    for i in issues:
        say("OPEN ISSUE on the milestone: " + i)


def wait_for(what, fetch, done, timeout):
    """Poll fetch() until done(result) or the timeout; returns the last result."""
    deadline = time.time() + timeout
    result = fetch()
    while not done(result):
        if time.time() > deadline:
            raise Stop("gave up waiting for %s after %d minutes - look at GitHub Actions, then run make release again"
                       % (what, timeout // 60))
        time.sleep(poll_seconds())
        result = fetch()
    return result


def rc_tags(tag):
    """{N: commit} for every vX.Y.Z-rc.N tag on origin."""
    found = {}
    for line in git("ls-remote", "--tags", "origin", "refs/tags/%s-rc.*" % tag).splitlines():
        sha, ref = line.split()
        m = re.match(r"^refs/tags/%s-rc\.(\d+)(\^\{\})?$" % re.escape(tag), ref)
        if m:
            n = int(m.group(1))
            if m.group(2) or n not in found:   # an annotated tag's peeled line names the commit
                found[n] = sha
    return found


def assurance_of(rc, jobs):
    """What the rc's assurance job found, for Gate 2: its report is on the pre-release."""
    job = next((j for j in jobs if j.get("name", "").startswith("Assurance (rc)")), None)
    report = "shint-%s-assurance.md on the pre-release" % rc
    if job is None:
        return "no assurance job ran"
    return {"success": "passed (PASS, or INCOMPLETE: a check could not be run) - read %s" % report,
            "failure": "FAILED - read %s before approving" % report}.get(job.get("conclusion"), "%s - %s" % (job.get("conclusion"), report))


def follow(workflow, ref, sha, at_gate):
    """The run of `workflow` that the tag `ref` started, followed to the end, with its jobs. When
    it waits at its gate, at_gate(run, gate, jobs) says what to look at and where to approve."""
    def fetch():
        runs = gh_json("run", "list", "--repo", REPO, "--workflow", workflow, "--commit", sha, "--limit", "20",
                       "--json", "databaseId,status,conclusion,url,headBranch", default=[]) or []
        return [r for r in runs if r.get("headBranch") == ref][:1]

    def jobs(run_):
        view = gh_json("run", "view", str(run_.get("databaseId", "")), "--repo", REPO, "--json", "jobs", default={}) or {}
        return view.get("jobs", [])

    runs = wait_for("the run for %s to start" % ref, fetch, lambda r: bool(r), 600)
    say("the run for %s: %s" % (ref, runs[0].get("url", "")))
    told = False
    while True:
        runs = wait_for("the run", fetch, lambda r: r and r[0].get("status") in ("waiting", "completed"), 7 * 24 * 3600)
        run_ = runs[0]
        if run_.get("status") == "completed":
            break
        if not told:
            now = jobs(run_)
            gate = next((j["name"] for j in now if j.get("name", "").startswith("Gate ") and j.get("status") == "waiting"), None)
            if gate:
                told = True
                at_gate(run_, gate, now)
        time.sleep(poll_seconds())
    run_["jobs"] = jobs(run_)
    for j in run_["jobs"]:
        say("%-62s %s" % (j.get("name", "?"), j.get("conclusion")))
    return run_


def view(tag, fields="url,isDraft,isPrerelease"):
    return gh_json("release", "view", tag, "--repo", REPO, "--json", fields, default={}) or {}


def is_out(rel):
    return bool(rel) and rel.get("isDraft") is False


def rc_run(rc, sha):
    def at_gate(run_, gate, _):
        step("built - waiting at %s" % gate)
        say("the draft:   %s" % (view(rc).get("url") or "(on the releases page, as a draft)"))
        say("approve it:  %s  >  Review deployments  >  rc  >  Approve and deploy" % run_.get("url", ""))
        say("(approved, the draft becomes the pre-release %s; rejected, nothing is published)" % rc)
    return follow("release.yaml", rc, sha, at_gate)


def final_run(tag, rc, sha):
    def at_gate(run_, gate, _):
        step("waiting at %s" % gate)
        say("the pre-release: %s" % (view(rc).get("url") or rc))
        say("approve it:      %s  >  Review deployments  >  release  >  Approve and deploy" % run_.get("url", ""))
        say("(approved, %s's own files are published as %s; it can wait up to 30 days. Ctrl+C here is safe - make release "
            "picks this run up again)" % (rc, tag))
    return follow("final.yaml", tag, sha, at_gate)


def verify_binary(tag, assets):
    osname = platform.system().lower()
    arch = {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64", "aarch64": "arm64"}.get(platform.machine().lower())
    name = "shint.%s.%s" % (osname, arch)
    if name not in assets or name + ".sha256" not in assets:
        say("no %s asset for this machine; skipped the binary check" % name)
        return True
    work = tempfile.mkdtemp(prefix="shint-verify-")
    try:
        gh("release", "download", tag, "--repo", REPO, "--dir", work, "--pattern", name, "--pattern", name + ".sha256",
           "--pattern", "SHA256SUMS", "--pattern", "shint.intoto.jsonl")
        binary = os.path.join(work, name)
        want = read(binary + ".sha256").split()[0]
        listed = [line.split()[0] for line in read(os.path.join(work, "SHA256SUMS")).splitlines() if line.split()[1:] == [name]]
        with open(binary, "rb") as f:
            got = hashlib.sha256(f.read()).hexdigest()
        if got != want or listed != [want]:
            say("FAIL %s: sha256 %s, published %s, in SHA256SUMS %s" % (name, got, want, ", ".join(listed) or "nothing"))
            return False
        say("%s: sha256 matches, beside it and in SHA256SUMS" % name)
        if not ok(os.environ.get("GH", "gh"), "attestation", "verify", binary, "--repo", REPO):
            say("FAIL %s: gh attestation verify" % name)
            return False
        if not ok(os.environ.get("GH", "gh"), "attestation", "verify", binary, "--repo", REPO, "--bundle", os.path.join(work, "shint.intoto.jsonl")):
            say("FAIL %s: gh attestation verify --bundle shint.intoto.jsonl" % name)
            return False
        say("%s: attestation verified, from GitHub and from shint.intoto.jsonl" % name)
        os.chmod(binary, 0o755)
        version = run(binary, "--version", check=False)
        if not version.startswith(tag + "/"):
            say("FAIL %s --version says %r" % (name, version))
            return False
        say("%s --version: %s" % (name, version))
        return True
    finally:
        shutil.rmtree(work, ignore_errors=True)


# Each binary and Linux package of a release has its checksum beside it; since v4.6.0 everything else is
# in four files (release-files.py): SHA256SUMS, every attestation (shint.intoto.jsonl), every binary's and
# image's SBOM (shint.sboms.zip), and the reports and logs (shint.reports.zip). The release run checks
# what is inside them before the draft can be approved.
WITH_EACH_BINARY = (".sha256",)
BINARY_RE = re.compile(r"^shint\.[a-z0-9]+\.[a-z0-9]+(\.exe)?$")
RELEASE_FILES = [name for name, _ in downloads.EXTRAS]


def binaries(assets):
    return sorted(a for a in assets if BINARY_RE.match(a) and a not in RELEASE_FILES)


def missing_files(assets, version):
    """What the release lacks: a binary's checksum, a package or its checksum, or one of the four files
    with the rest."""
    have = set(assets)
    return ([b + s for b in binaries(assets) for s in WITH_EACH_BINARY if b + s not in have] +
            [f for p in downloads.packages(version) for f in (p, p + ".sha256") if f not in have] +
            [r for r in RELEASE_FILES if r not in have])


def previous_binary_count(tag):
    """How many binaries the release before tag has - releases before v4.3.0 had their SBOMs added later,
    so binaries are what is counted."""
    tags = sorted((t for t in git("tag", "--list", "v*").split() if TAG_RE.match(t) and t != tag),
                  key=lambda t: tuple(int(x) for x in t[1:].split(".")))
    if not tags:
        return None
    tags = [t for t in tags if key(t) < key(tag)]
    if not tags:
        return None
    rel = gh_json("release", "view", tags[-1], "--repo", REPO, "--json", "assets")
    return len(binaries([a["name"] for a in rel["assets"]])) if rel else None


def close_milestones(titles):
    ms = gh_json("api", "repos/%s/milestones?state=open&per_page=100" % REPO, default=[]) or []
    for title in titles:
        m = next((x for x in ms if x.get("title") == title), None)
        if not m:
            continue
        if m.get("open_issues", 0):
            say("milestone %s left open: %d open issue(s)" % (title, m["open_issues"]))
            continue
        gh("api", "-X", "PATCH", "repos/%s/milestones/%s" % (REPO, m["number"]), "-f", "state=closed")
        say("milestone %s closed" % title)


def documentation(version):
    """The release's documentation, as a pull request into `docs`. The release is out by now, so
    nothing here stops it: what goes wrong is said, with the command that does it by hand."""
    tag, branch = "v" + version, "dev/docs/v" + version
    step("the documentation")
    git("fetch", "-q", "origin")
    if not ok("git", "rev-parse", "-q", "--verify", "refs/remotes/origin/docs"):
        say("NOTE there is no branch docs on origin: nothing to do")
        return
    if git("ls-remote", "--heads", "origin", branch):
        say("%s is on origin already" % branch)
        return
    work = tempfile.mkdtemp(prefix="shint-docs-")
    tree = os.path.join(work, "docs")
    try:
        git("worktree", "add", "-q", "--detach", tree, "origin/docs")
        r = subprocess.run([sys.executable, ".github/scripts/docs-site.py", "release", tag], cwd=tree, capture_output=True, text=True)
        if r.returncode != 0:
            raise Stop((r.stdout + r.stderr).strip()[-1200:])
        run("git", "-C", tree, "add", "-A")
        if ok("git", "-C", tree, "diff", "--cached", "--quiet"):
            say("nothing in it changes with %s" % tag)
            return
        run("git", "-C", tree, "commit", "-q", "-m", "Docs: %s is released" % tag)
        run("git", "-C", tree, "push", "-q", "origin", "HEAD:refs/heads/" + branch)
        url = gh("pr", "create", "--repo", REPO, "--base", "docs", "--head", branch, "--title", "Docs: %s is released" % tag,
                 "--body", "What the release of %s changes in the documentation: the roadmap, the coverage, the platform "
                           "results, the open bugs and the changelog page. Written by make release." % tag)
        say("waiting for you: approve and merge %s, then publish docs to main" % url)
    except Stop as e:
        say("NOTE the documentation was not updated: %s" % e)
        say("     by hand, on a branch %s from docs: python3 .github/scripts/docs-site.py release %s" % (branch, tag))
    finally:
        run("git", "worktree", "remove", "--force", tree, check=False)
        shutil.rmtree(work, ignore_errors=True)


def cancel_older(tag, sha):
    """An older rc's run that still waits at Gate 1 could be approved by mistake: cancel it."""
    runs = gh_json("run", "list", "--repo", REPO, "--workflow", "release.yaml", "--limit", "50",
                   "--json", "databaseId,status,url,headBranch,headSha", default=[]) or []
    for r in runs:
        if r.get("status") != "completed" and r.get("headBranch", "").startswith(tag + "-rc.") and r.get("headSha") != sha:
            gh("run", "cancel", str(r["databaseId"]), "--repo", REPO)
            say("cancelled %s's run, which this rc replaces: %s" % (r["headBranch"], r.get("url", "")))


def push_rc(version):
    """The next release candidate's tag, on the release commit, pushed together with the line - which
    starts the rc run. A tag already on this commit is used again (make release run a second time)."""
    tag, sha = "v" + version, git("rev-parse", "HEAD")
    existing = rc_tags(tag)
    for n, at in sorted(existing.items(), reverse=True):
        if at == sha:
            say("%s-rc.%d is already on the release commit" % (tag, n))
            return "%s-rc.%d" % (tag, n)
    cancel_older(tag, sha)
    rc = "%s-rc.%d" % (tag, max(existing, default=0) + 1)
    if local_tag(rc):
        git("tag", "-d", rc)                   # an earlier push that did not get through
    git("tag", "-a", rc, "-m", "%s: a release candidate for %s" % (rc, tag), sha)
    git("push", "-q", "--atomic", "origin", "%s:refs/heads/%s" % (sha, line_of(version)), "refs/tags/%s" % rc)
    say("pushed %s, with %s on it: the rc run starts" % (line_of(version), rc))
    return rc


def push_final(version, rc, sha):
    """The tag vX.Y.Z on the rc's commit, its message from the changelog - which starts the final run."""
    tag = "v" + version
    if local_tag(tag):
        git("tag", "-d", tag)                  # not on origin: an earlier push that did not get through
    _, body = changelog_section(version)
    r = subprocess.run(["git", "tag", "-a", "--cleanup=whitespace", "-F", "-", tag, sha], text=True, capture_output=True,
                       input="%s, from %s\n\n%s\n" % (tag, rc, body))
    if r.returncode != 0:
        raise Stop("could not make the tag %s: %s" % (tag, r.stderr.strip()[:300]))
    git("push", "-q", "origin", "refs/tags/%s" % tag)
    say("pushed %s on %s: the final run starts" % (tag, sha[:10]))


def merge_into_main(version, sha):
    """The newest released line's files on main, with what main owns kept - as a merge commit, so
    main's history has both. It never conflicts: no file is part one and part the other."""
    tag = "v" + version
    git("fetch", "-q", "origin", "--tags")
    if is_ancestor(sha, "origin/main"):
        say("main already has %s" % tag)
        return
    newest = released()[-1]
    if key(newest) > key(tag):
        say("%s is newer: main stays on it, and %s is on its line only" % (newest, tag))
        return
    main_ = git("rev-parse", "origin/main")
    owned = [":(exclude)" + p for p in MAIN_OWNS]
    for line in git("log", "--first-parent", "--no-merges", "--format=%h %s", "%s..%s" % (sha, main_), "--", ".", *owned).splitlines():
        say("NOTE a commit made on main itself, which the line's files replace: " + line)
    work = tempfile.mkdtemp(prefix="shint-main-")
    try:
        env = {"GIT_INDEX_FILE": os.path.join(work, "index")}
        git("read-tree", sha, env=env)
        git("rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", *MAIN_OWNS, env=env)
        kept = git("ls-tree", "-r", main_, "--", *MAIN_OWNS)
        r = subprocess.run(["git", "update-index", "--index-info"], input=kept + "\n", text=True, capture_output=True,
                           env=dict(os.environ, **env))
        if r.returncode != 0:
            raise Stop("could not put main's own files together: " + r.stderr.strip()[:300])
        tree = git("write-tree", env=env)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    merged = git("commit-tree", tree, "-p", main_, "-p", sha, "-m", "Merge %s into main: %s" % (line_of(version), tag))
    git("push", "-q", "origin", "%s:refs/heads/main" % merged)
    say("main is at %s: %s's files, with main's own documentation, README and default-branch workflows" % (merged[:10], tag))


def publish(version, summary, includes):
    tag, sha = "v" + version, git("rev-parse", "HEAD")
    if not remote_tag(tag):
        step("the release candidate")
        rc = push_rc(version)
        rr = rc_run(rc, sha)
        pre = view(rc)
        if not is_out(pre):
            raise Stop("the rc run ended '%s' and %s was not published: %s - Gate 1 was rejected, or the build failed. A job that "
                       "failed for a passing reason can be re-run there; then run make release again. For anything else, fix it "
                       "by pull request into %s and run make release again: it stamps again and pushes the next rc."
                       % (rr.get("conclusion"), rc, rr.get("url", ""), line_of(version)))
        step("%s is a pre-release" % rc)
        say("test it:       %s" % (pre.get("url") or rc))
        say("its assurance: %s" % assurance_of(rc, rr["jobs"]))
        if rr.get("conclusion") != "success":
            say("NOTE the rc run ended '%s' after publishing it: %s" % (rr.get("conclusion"), rr.get("url", "")))
        if not ask("Release %s from %s? This pushes the tag %s on the same commit, which starts the final run. It waits at Gate 2 "
                   "for your approval on GitHub, and nothing is built again." % (tag, rc, tag)):
            say("%s was not pushed. Run make release again once you have tested the pre-release, or fix what is wrong by "
                "pull request into %s: the next make release then makes the next rc" % (tag, line_of(version)))
            return
        step("the release")
        push_final(version, rc, sha)
    else:
        say("the tag %s is already on origin: following its final run" % tag)
        git("fetch", "-q", "origin", "--tags")
        sha = git("rev-parse", "refs/tags/%s^{commit}" % tag)
        mine = [n for n, at in rc_tags(tag).items() if at == sha]
        if not mine:
            raise Stop("%s is not on the commit of any of its rcs - look at it (git show %s)" % (tag, tag))
        rc = "%s-rc.%d" % (tag, max(mine))
    fr = final_run(tag, rc, sha)
    rel = view(tag, "assets,url,isDraft")
    if not is_out(rel):
        raise Stop("the final run ended '%s' and %s is not published: %s - Gate 2 was rejected, or publishing failed. To release it "
                   "after all, re-run the run's failed jobs there, approve, and run make release again. To change anything, "
                   "it takes the next patch version: a release tag is never moved."
                   % (fr.get("conclusion"), tag, fr.get("url", "")))

    step("main")
    merge_into_main(version, sha)

    failed = fr.get("conclusion") != "success"
    if failed:
        say("FAIL the final run ended '%s' after publishing: %s - re-run its failed jobs on GitHub; nothing is built again"
            % (fr.get("conclusion"), fr.get("url", "")))
    assets = [a["name"] for a in rel.get("assets", [])]
    bins, missing, want = binaries(assets), missing_files(assets, version), previous_binary_count(tag)
    say("release %s: %d binaries, %d assets%s" % (rel.get("url", tag), len(bins), len(assets),
                                                 "" if want is None else " (the previous release had %d binaries)" % want))
    if missing:
        say("FAIL missing: %s%s" % (", ".join(missing[:6]), " and %d more" % (len(missing) - 6) if len(missing) > 6 else ""))
    else:
        say("every binary and package has its checksum; SHA256SUMS, shint.intoto.jsonl, shint.sboms.zip and "
            "shint.reports.zip are there")
    good = not failed and bins and not missing and (want is None or len(bins) == want)
    if os.environ.get("RELEASE_VERIFY_BINARY", "1") != "0" and assets:
        good = verify_binary(tag, assets) and good
    close_milestones([tag] + includes)
    documentation(version)
    if not good:
        raise Stop("%s is published, but something above failed - look at it; re-run the failed jobs of the run, or fix forward" % tag)
    step("%s is released" % tag)


# --- the whole thing ----------------------------------------------------------------------

def rehearsal_clone():
    """A throw-away clone at this branch, with origin's refs and pushing disabled."""
    top = git("rev-parse", "--show-toplevel")
    head = git("rev-parse", "HEAD")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    git("fetch", "-q", "origin", "--tags")
    where = tempfile.mkdtemp(prefix="shint-release-rehearsal-")
    git("clone", "-q", "--no-checkout", top, where)
    os.chdir(where)
    git("fetch", "-q", top, "+refs/remotes/origin/*:refs/remotes/origin/*", "+refs/tags/*:refs/tags/*")
    git("remote", "set-url", "--push", "origin", "/dev/null/pushing-is-disabled-in-a-rehearsal")
    git("checkout", "-q", "-B", branch, head)
    return where


def clean_tree():
    dirty = git("status", "--porcelain")
    if dirty:
        raise Stop("the working tree has uncommitted changes:\n%s" % "\n".join("    " + l for l in dirty.splitlines()[:10]))


def to_line(branch):
    """The line checked out and up to date with origin's (fetched already). Commits only this clone
    has are kept; a line that has diverged from origin's stops here."""
    local = ok("git", "rev-parse", "-q", "--verify", "refs/heads/" + branch)
    remote = ok("git", "rev-parse", "-q", "--verify", "refs/remotes/origin/" + branch)
    if not local and not remote:
        raise Stop("there is no %s, here or on origin - a new minor starts with: make release START=%s.0" % (branch, branch[len("release/v"):]))
    if git("rev-parse", "--abbrev-ref", "HEAD") != branch:
        if local:
            git("switch", "-q", branch)
        else:
            git("switch", "-q", "-c", branch, "--track", "origin/" + branch)
        say("switched to %s" % branch)
    if remote:
        theirs = "origin/" + branch
        if is_ancestor("HEAD", theirs):
            if git("rev-parse", "HEAD") != git("rev-parse", theirs):
                git("merge", "-q", "--ff-only", theirs)
                say("%s brought up to date with origin's (%s)" % (branch, git("rev-parse", "--short", "HEAD")))
        elif is_ancestor(theirs, "HEAD"):
            say("%s has commits origin's does not have yet; releasing them too" % branch)
        else:
            raise Stop("%s and origin's have diverged - look at them (git log --oneline --left-right %s...%s) and "
                       "bring them together, then run make release again" % (branch, branch, theirs))


def release(dry_run, version=None):
    if version:
        version = version[1:] if version.startswith("v") else version
        if not VERSION_RE.match(version):
            raise Stop("VERSION must look like 4.4.0, got %r" % version)
    branch = line_of(version) if version else current_line()
    clean_tree()
    git("fetch", "-q", "origin", "--tags")
    to_line(branch)
    if version and branch_version() != version:
        raise Stop("%s is on v%s, not v%s: a version opens with make release START=%s" % (branch, branch_version(), version, version))
    if dry_run:
        where = rehearsal_clone()
        step("rehearsal in %s - nothing will be pushed" % where)
    version = branch_version()
    tag = "v" + version
    if not dry_run:
        run(os.environ.get("GH", "gh"), "auth", "status")
        if os.path.isdir(".githooks") and git("config", "core.hooksPath", check=False) != ".githooks":
            git("config", "core.hooksPath", ".githooks")
            say("installed this repository's pre-push hook, which checks every tag against the tag rules (git config core.hooksPath)")
    page, summary, includes, unchecked = working_page(version)

    if remote_tag(tag):                       # tagged: only its final run, main and the checks are left
        publish(version, summary, includes)
        return
    if local_tag(tag) and not is_release_commit(version):
        raise Stop("a local tag %s exists but the branch tip is not its release commit - look at it (git show %s)" % (tag, tag))

    issues = [] if dry_run else open_issues([tag] + includes)
    if is_release_commit(version):
        say("the branch tip is already the release commit (%s); carrying on from there" % git("rev-parse", "--short", "HEAD"))
        if not dry_run and git("rev-parse", "HEAD") in rc_tags(tag).values():
            publish(version, summary, includes)   # its rc is pushed: follow its run
            return
        if not dry_run:
            verify_locally(version, None, dry_run)
    else:
        day, body = changelog_section(version)
        if day is None:
            raise Stop("CHANGELOG.md has no '## %s' section" % tag)
        again = max(rc_tags(tag), default=0)
        if again:
            say("%s-rc.%d was not released, and the line has changed since: this makes the next rc" % (tag, again))
        elif day != "unreleased":
            raise Stop("CHANGELOG.md's '## %s' heading says '%s', not 'unreleased' - the date is stamped by "
                       "make release, never typed" % (tag, day))
        if not bullets(body):
            raise Stop("CHANGELOG.md's '## %s - unreleased' section has no entries yet" % tag)
        if unchecked and not dry_run and os.environ.get("RELEASE_ALLOW_OPEN_TODOS") == "1":
            say("RELEASE_ALLOW_OPEN_TODOS=1: %d to-do item(s) are open - a rehearsal: reject its rc at Gate 1" % len(unchecked))
        elif unchecked and not dry_run:
            raise Stop("%d to-do item(s) in %s are still open:\n%s\nCheck them off (- [x]) when they are done, or move "
                       "them to an issue, commit, and run make release again" % (len(unchecked), page, "\n".join("    - [ ] " + u for u in unchecked)))
        base = prepare(version, summary, includes, page, today())
        verify_locally(version, base, dry_run)

    summary_card(version, summary, includes, issues)
    if dry_run:
        for u in unchecked:
            say("OPEN TO-DO (a real make release stops on it): - [ ] " + u)
        step("rehearsal done - nothing was pushed")
        say("the release commit is in %s (rm -rf it when you are done looking)" % os.getcwd())
        return
    if not ask("Release %s? This pushes the release commit to %s with the next release-candidate tag (%s-rc.N), which starts "
               "the rc run: it builds everything, then waits at Gate 1 for your approval on GitHub. Nothing is published before that."
               % (tag, line_of(version), tag)):
        sha = git("rev-parse", "--short", "HEAD")
        say("no rc pushed; nothing was pushed. The release commit %s stays on your clone's line: run make release "
            "again to push its rc, or take it off with: git reset --hard %s~1" % (sha, sha))
        return
    publish(version, summary, includes)


def main(argv):
    try:
        if argv[:1] == ["start"]:
            if len(argv) != 2:
                raise Stop("usage: release.py start X.Y.Z  (make release START=X.Y.Z)")
            start(argv[1])
        else:
            dry_run = argv[:1] == ["--dry-run"]
            rest = argv[1:] if dry_run else argv
            if len(rest) > 1 or (rest and rest[0].startswith("-")):
                raise Stop("usage: release.py [--dry-run] [X.Y.Z] | release.py start X.Y.Z")
            release(dry_run, rest[0] if rest else None)
    except Stop as e:
        print("\nrelease: STOPPED - %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
