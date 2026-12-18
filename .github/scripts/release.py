#!/usr/bin/env python3
"""Start and publish a shint release, each with one command.

    make release-start VERSION=4.4.0    python3 .github/scripts/release.py start 4.4.0
    make release VERSION=4.4.0          python3 .github/scripts/release.py 4.4.0
    make release                        python3 .github/scripts/release.py      (on release/v4.4.0)
    make release DRY_RUN=1              python3 .github/scripts/release.py --dry-run [4.4.0]

`start` (on a clean checkout): points main's roadmap row (ROADMAP.md) for the release at the
branch's working page (adding an "In progress" row if it has none) and pushes main; then
creates release/vX.Y.Z from it with "## vX.Y.Z - unreleased" in CHANGELOG.md and the working
page branch_readme.md, commits and pushes. The working page is where the release's scope,
bugs, changes and to-dos are kept; its "Summary:" line is what main's roadmap will say about
the release.

Without a subcommand, on release day: with a version (VERSION=X.Y.Z, or vX.Y.Z), from any
branch of a clean checkout - it switches to release/vX.Y.Z (made from origin's if this clone
has none) and brings it up to date with origin's, stopping if the two have diverged; without
one, on release/vX.Y.Z. Then:

  prepare - local, nothing pushed
    1. preflight: a clean tree, the tag free, the changelog section has entries,
       branch_readme.md has a Summary and nothing unchecked under "To do"; the
       milestone's open issues are listed
    2. origin/main merged in if it moved (a conflict stops here)
    3. stamped: branch_readme.md moved to releases/vX.Y.Z.md (the record on main); the
       version from the branch name and today's date from the clock - never typed - into
       main.go, the changelog heading and the page's title; main's roadmap row (ROADMAP.md) from
       the Summary (readme-reconcile.py --summary), linking to the record; then the generated
       parts of LIMITATIONS.md, ROADMAP.md and the Limitations page (readme-generate.py: the
       platform grid and "Last run" from test/platforms/results/, the open bugs, the planned rows)
    4. make profile TAG=vX.Y.Z on the stamped tree: the release's runtime stats and profiles,
       and the machine they were measured on, in .profiling/vX.Y.Z/<time>/ (test/profile); then
       the site rebuilt, its Performance page drawing .profiling/ with this release in it
    5. the release commit, its message generated from the changelog, the profile in it
    6. make attest (make check, signed, on this exact commit), make test-live, and
       release-check; a failure undoes the release commit and stops
  "Release vX.Y.Z? [y/N]"
  publish
    7. the release candidate: the annotated tag vX.Y.Z-rc.N (the next N) made on the
       release commit and pushed - it starts the Release workflow, whose guard checks the
       commit is stamped, attested and on top of main. The run builds everything -
       binaries, packages, images pushed by digest - and drafts the rc's release,
       publishing nothing; it waits at Gate 1 (environment rc), and this prints the draft
       and where to approve it; approved, the draft becomes the pre-release vX.Y.Z-rc.N.
       Then it waits at Gate 2 (environment release); approved, the run makes the
       annotated tag vX.Y.Z (its message from the changelog) on the rc's commit, creates
       the release from the rc's files and names the images. A rejected gate or a failed
       build takes the release commit off: the next make release pushes the next rc
    8. once vX.Y.Z exists: release/vX.Y.Z and main pushed to the release commit (main
       fast-forwarded)
    9. every job's result shown, the binaries counted - each with its checksum and SBOMs - this machine's binary downloaded
       and its checksum, attestation and --version checked, the milestone closed

Every step recognises work already done, so after a failure (or a "no" at the prompt) the
same command continues where it stopped. --dry-run runs the prepare stage in a throw-away
clone with pushing disabled, and leaves the clone for you to look at.

Environment, all optional: NO_ATTEST=1 (make check instead of make attest: the run's guard
then refuses the rc - for a rehearsal), SKIP_LIVE=1 (no make test-live), RELEASE_YES=1 (answer
the prompt yes), RELEASE_ALLOW_OPEN_TODOS=1 (open to-dos allowed: a rehearsal, rejected at Gate 1). For the tests only: RELEASE_TODAY, RELEASE_CHECK_CMD, RELEASE_LIVE_CMD,
RELEASE_DOCS_CMD, RELEASE_README_CMD, RELEASE_PROFILE_CMD ({tag} is replaced), RELEASE_POLL, RELEASE_VERIFY_BINARY=0, GH.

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

# Importing readme-reconcile.py (for its Roadmap table) must not leave a __pycache__ in the
# working tree: a Python without a cache prefix (Linux, Homebrew) writes one next to the
# source, and an untracked file makes the tree "dirty" for the next step.
sys.dont_write_bytecode = True

REPO = os.environ.get("GH_REPO", "dmartsapp/shint")
# The files a release offers for download (.github/scripts/downloads.py).
_spec = importlib.util.spec_from_file_location("downloads", os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads.py"))
downloads = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(downloads)
TAG_RE = re.compile(r"^v\d+\.\d+\.\d+$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
MARKER = "Full changelog for v%s"          # release-check.sh and the GitHub release look for it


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


def branch_version():
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    m = re.match(r"^release/v(\d+\.\d+\.\d+)$", branch)
    if not m:
        raise Stop("run this on a release branch (release/vX.Y.Z); this is '%s'" % branch)
    return m.group(1)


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
        raise Stop("branch_readme.md is missing: it is the branch's working page, and its Summary line is main's "
                   "roadmap row in ROADMAP.md (make release-start creates it)")
    text = read(path)
    m = re.search(r"^Summary:[ \t]*(.*)$", text, re.M)
    summary = m.group(1).strip() if m else ""
    if not summary:
        raise Stop("%s has no 'Summary:' line - one plain-language sentence for main's "
                   "roadmap (ROADMAP.md), like: Summary: `tls` checks certificates, and `nmap` takes port lists" % path)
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

> The working page for `release/{tag}`: what the release is meant to deliver, the bugs it fixes, what changed, and what is left to do - kept up to date as the branch moves. **`Summary:`** is the one plain-language line main's roadmap (`ROADMAP.md`) will show for this release; **`Includes:`** names releases folded into this one (like `v4.4.0`), if any. `make release` reads both, refuses to publish while anything under **To do** is unchecked, and moves this file to `releases/{tag}.md` in the release commit, where it stays on `main` as the release's record. Main's roadmap row links here in the meantime.

| | |
|---|---|
| Milestone | {milestone} |
| Built on | `main`, after the {previous} tag |
| Everything that differs from main | [main...release/{tag}](https://github.com/{repo}/compare/main...release/{tag}) |

## To do

- [ ] every target and bug below is done, or moved to a later milestone
- [ ] the changelog has an entry for every change a user would notice
- [ ] `Summary:` above says what this release is, in plain language
- [ ] every platform test run for this release has its results file committed in `test/platforms/results/` (`.root.txt` for a run as root), and `make readme` has written `LIMITATIONS.md` and the Limitations page from them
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
ROADMAP = "ROADMAP.md"   # main's roadmap; until v4.6.0 a section of readme.md


def reconcile_module():
    """readme-reconcile.py, imported: its Roadmap table reader."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("readme_reconcile", ".github/scripts/readme-reconcile.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def link_row(tag, target, new_text=None):
    """Point main's roadmap row for tag at target: [**vX.Y.Z**](target). With new_text, a
    release that has no row gets one ('In progress'), in version order. Returns True if
    ROADMAP.md changed."""
    rr = reconcile_module()
    text = read(ROADMAP)
    lines = text.split("\n")
    table = rr.Table(lines, rr.ROADMAP_HEADINGS)
    version = tuple(int(x) for x in tag[1:].split("."))
    cell = "[**%s**](%s)" % (tag, target)
    row = next((r for r in table.rows if rr.version_of(r[0]) == version), None)
    if row is None:
        if new_text is None:
            return False
        key = lambda v: rr.LATER if v is None else v
        pos = next((i for i, r in enumerate(table.rows) if key(rr.version_of(r[0])) > version), len(table.rows))
        table.rows.insert(pos, [cell, "In progress", new_text])
    elif row[0] == cell:
        return False
    else:
        row[0] = cell
    write(ROADMAP, "\n".join(table.render(lines)))
    return True


def start(version):
    if not VERSION_RE.match(version):
        raise Stop("VERSION must look like 4.4.0, got %r" % version)
    tag, branch = "v" + version, "release/v" + version
    dirty = git("status", "--porcelain")
    if dirty:
        raise Stop("the working tree has uncommitted changes:\n%s" % "\n".join("    " + l for l in dirty.splitlines()[:10]))
    step("start %s" % branch)
    git("fetch", "-q", "origin", "--tags")
    if ok("git", "rev-parse", "-q", "--verify", "refs/heads/" + branch) or git("ls-remote", "--heads", "origin", branch):
        raise Stop("%s already exists" % branch)
    if local_tag(tag) or remote_tag(tag):
        raise Stop("the tag %s already exists" % tag)

    # main's roadmap: the release's row links to the branch's working page
    git("switch", "-q", "--detach", "origin/main")
    page_url = "https://github.com/%s/blob/%s/%s" % (REPO, branch, BRANCH_PAGE)
    if link_row(tag, page_url, new_text="In progress - see its working page."):
        git("add", ROADMAP)
        git("commit", "-q", "-m", "docs: roadmap - %s's row links to its working page" % tag)
        git("push", "-q", "origin", "HEAD:refs/heads/main")
        if ok("git", "merge-base", "--is-ancestor", "refs/heads/main", "HEAD"):
            git("update-ref", "refs/heads/main", git("rev-parse", "HEAD"))
        say("main's %s: the %s row links to %s" % (ROADMAP, tag, page_url))
    git("switch", "-q", "-c", branch)

    text = read("CHANGELOG.md")
    if changelog_section(version, text)[0] is None:
        m = re.search(r"^## v", text, re.M)
        at = m.start() if m else len(text)
        write("CHANGELOG.md", text[:at] + "## %s - unreleased\n\n" % tag + text[at:])
    tags = sorted((t for t in git("tag", "--list", "v*").split() if TAG_RE.match(t)),
                  key=lambda t: tuple(int(x) for x in t[1:].split(".")))
    previous = tags[-1] if tags else "last"
    ms = next((m for m in gh_json("api", "repos/%s/milestones?state=open&per_page=100" % REPO, default=[]) or []
               if m.get("title") == tag), None)
    if ms:
        due = (" - due %s" % ms["due_on"][:10]) if ms.get("due_on") else " - no due date"
        milestone = "[%s](https://github.com/%s/milestone/%s)%s" % (tag, REPO, ms["number"], due)
    else:
        milestone = "%s (no milestone found - create it: gh api repos/%s/milestones -f title=%s)" % (tag, REPO, tag)
    if not os.path.exists(BRANCH_PAGE):
        write(BRANCH_PAGE, PAGE.format(tag=tag, milestone=milestone, previous=previous, repo=REPO))
    git("add", "CHANGELOG.md", BRANCH_PAGE)
    git("commit", "-q", "-m", "release: start %s" % tag)
    git("push", "-q", "-u", "origin", branch)
    say("created and pushed %s: keep %s (Summary, To do, targets, bugs) up to date as the sprint goes," % (branch, BRANCH_PAGE))
    say("and the '## %s - unreleased' section of CHANGELOG.md; on release day, run: make release" % tag)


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


def tags_with_dates(tag, day):
    """The lines readme-reconcile.py --tags-file reads: every tag's date, plus this one's."""
    out = git("for-each-ref", "--format=%(refname:short) %(taggerdate:short) %(creatordate:short)", "refs/tags")
    lines = []
    for line in out.splitlines():
        parts = line.split()
        if parts and TAG_RE.match(parts[0]) and parts[0] != tag:
            dates = [p for p in parts[1:] if re.match(r"\d{4}-\d{2}-\d{2}$", p)]
            if dates:
                lines.append("%s %s" % (parts[0], dates[0]))
    lines.append("%s %s" % (tag, day))
    return "\n".join(lines) + "\n"


def prepare(version, summary, includes, page, day):
    tag = "v" + version
    step("main")
    if is_ancestor("origin/main", "HEAD"):
        say("the branch is on top of origin/main")
    else:
        r = subprocess.run(["git", "merge", "--no-edit", "origin/main"], capture_output=True, text=True)
        if r.returncode != 0:
            conflicts = git("diff", "--name-only", "--diff-filter=U", check=False)
            subprocess.run(["git", "merge", "--abort"], capture_output=True)
            raise Stop("origin/main has moved and does not merge cleanly (%s). Merge it by hand - git merge "
                       "origin/main, resolve, commit - then run make release again."
                       % (", ".join(conflicts.split()) or r.stderr.strip()[:200]))
        say("origin/main had moved: merged it in (%s)" % git("rev-parse", "--short", "HEAD"))
    base = git("rev-parse", "HEAD")

    step("stamp %s, dated %s" % (tag, day))
    stamp("main.go", r'^(\s*Version\s+string\s*=\s*")[^"]*(")', r"\g<1>%s\g<2>" % version, "the Version")
    say("main.go: Version = \"%s\"" % version)
    stamp("CHANGELOG.md", r"^## %s - unreleased$" % re.escape(tag), "## %s - %s" % (tag, day), "the '%s - unreleased' heading" % tag)
    say("CHANGELOG.md: ## %s - %s" % (tag, day))
    record = "releases/%s.md" % tag
    if page != record:
        os.makedirs("releases", exist_ok=True)
        git("mv", page, record)
        say("%s -> %s (the release's record on main)" % (page, record))
        page = record
    stamp(page, r"^# .*$", "# shint %s - released %s" % (tag, day), "the title")
    say("%s: released %s" % (page, day))

    work = tempfile.mkdtemp(prefix="shint-release-")
    try:
        tags_file = os.path.join(work, "tags.txt")
        write(tags_file, tags_with_dates(tag, day))
        args = ["python3", ".github/scripts/readme-reconcile.py", "--tags-file", tags_file,
                "--tag", tag, "--summary", summary, "--report", os.path.join(work, "report.md")]
        if includes:
            args += ["--folded", ",".join(includes)]
        milestones = gh_json("api", "repos/%s/milestones?state=all&per_page=100" % REPO)
        if milestones is not None:
            write(os.path.join(work, "milestones.json"), json.dumps(milestones))
            args += ["--milestones", os.path.join(work, "milestones.json")]
        report = run(*args)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    for line in report.splitlines():
        if line.startswith("- "):
            say("README/%s " % ROADMAP + line)
    if link_row(tag, "releases/%s.md" % tag):
        say("%s: the %s row links to releases/%s.md" % (ROADMAP, tag, tag))
    # the generated parts of LIMITATIONS.md, ROADMAP.md and the Limitations page (#134): the
    # platform grid and "Last run" from the committed platform results, the open bugs, the planned rows
    generate = os.environ.get("RELEASE_README_CMD", "python3 .github/scripts/readme-generate.py")
    # The tag is made by the release run after the approval: tell the Roadmap this one is coming,
    # or it warns that a row marked Released has no tag.
    os.environ["SHINT_RELEASING"] = "%s %s" % (tag, day)
    try:
        generated = shell(generate)
    finally:
        os.environ.pop("SHINT_RELEASING", None)
    if not generated:
        raise Stop("writing the generated parts of LIMITATIONS.md, ROADMAP.md and the Limitations page failed (%s) - it says why above; "
                   "make readme runs it on its own. Fix it, then run make release again." % generate)

    profile(tag, base)                         # before the site: its Performance page draws .profiling/

    coverage = os.environ.get("RELEASE_COVERAGE_CMD", "python3 .github/scripts/coverage.py --version %s" % tag)
    if not shell(coverage):                    # before the site too: the Test coverage page
        raise Stop("measuring the test coverage failed (%s) - it says why above; make coverage runs it on its own. "
                   "Fix it, then run make release again." % coverage)

    docs = os.environ.get("RELEASE_DOCS_CMD", "python3 docs/build.py")
    if not shell(docs):
        raise Stop("rebuilding the site failed (%s)" % docs)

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
    # The other platforms' runs were filed earlier with make profile-import (#132): name every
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
    r = subprocess.run(["git", "commit", "-q", "-F", "-"], input=message, text=True, capture_output=True)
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
        check = "make check" if dry_run or os.environ.get("NO_ATTEST") == "1" else "make attest"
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

def ask(tag):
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
            print("\nRelease %s? This pushes the next release-candidate tag (%s-rc.N), which starts the release run: it "
                  "builds everything, then waits at Gate 1 (the rc pre-release) and Gate 2 (the final release) for your "
                  "approval on GitHub. Nothing is published before Gate 1; main is pushed only once %s is out. [y/N] "
                  % (tag, tag, tag), end="", flush=True)
            answer = tty.readline().strip()
            if answer.lower() in ("y", "yes"):
                return True
            say("the answer was %r, not y" % answer)
            return False
    except OSError:
        raise Stop("no terminal to ask 'Release %s?' on - run make release in a terminal (or RELEASE_YES=1)" % tag)


def summary_card(version, summary, includes, issues):
    tag = "v" + version
    day, body = changelog_section(version)
    step("ready to publish %s" % tag)
    say("commit    %s %s" % (git("rev-parse", "--short", "HEAD"), git("log", "-1", "--format=%s")))
    say("date      %s" % day)
    say("summary   %s" % summary)
    if includes:
        say("includes  %s (their roadmap rows say 'Shipped in %s')" % (", ".join(includes), tag))
    row = next((l for l in read(ROADMAP).splitlines()
                if re.match(r"^\| \[?\*\*%s\*\*(\]\([^)]*\))? \|" % re.escape(tag), l)), "(none)")
    say("roadmap   %s" % row)
    say("changes   %s" % git("diff", "--shortstat", "origin/main", "HEAD"))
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


RUNNING = ("queued", "in_progress", "waiting", "requested", "pending")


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


def release_run(rc, sha):
    """The Release workflow's run for the tag rc, followed to the end, with its jobs. At each
    gate it says what to look at and where to approve, and waits."""
    def fetch():
        runs = gh_json("run", "list", "--repo", REPO, "--workflow", "release.yaml", "--commit", sha, "--limit", "20",
                       "--json", "databaseId,status,conclusion,url,headBranch", default=[]) or []
        return [r for r in runs if r.get("headBranch") == rc][:1]

    def jobs(run_):
        view = gh_json("run", "view", str(run_.get("databaseId", "")), "--repo", REPO, "--json", "jobs", default={}) or {}
        return view.get("jobs", [])

    def waiting_gate(run_):
        for j in jobs(run_):
            name = j.get("name", "")
            if name.startswith("Gate ") and j.get("status") == "waiting":
                return name
        return None

    runs = wait_for("the Release run for %s to start" % rc, fetch, lambda r: bool(r), 600)
    say("Release run for %s: %s" % (rc, runs[0].get("url", "")))
    told = set()
    while True:
        runs = wait_for("the run", fetch, lambda r: r and r[0].get("status") in ("waiting", "completed"), 7 * 24 * 3600)
        run_ = runs[0]
        if run_.get("status") == "completed":
            break
        gate = waiting_gate(run_)
        if gate and gate not in told:
            told.add(gate)
            if gate.startswith("Gate 1"):
                draft = gh_json("release", "view", rc, "--repo", REPO, "--json", "url", default={}) or {}
                step("built - waiting at %s" % gate)
                say("the draft:   %s" % (draft.get("url") or "(on the releases page, as a draft)"))
                say("approve it:  %s  >  Review deployments  >  rc  >  Approve and deploy" % run_.get("url", ""))
                say("(approved, the draft becomes the pre-release %s; rejected, nothing is published)" % rc)
            else:
                pre = gh_json("release", "view", rc, "--repo", REPO, "--json", "url", default={}) or {}
                step("%s is a pre-release - waiting at %s" % (rc, gate))
                say("the pre-release: %s" % (pre.get("url") or rc))
                say("its assurance:   %s" % assurance_of(rc, jobs(run_)))
                say("approve it:      %s  >  Review deployments  >  release  >  Approve and deploy" % run_.get("url", ""))
                say("(test the pre-release first: the run can wait up to 30 days. Ctrl+C here is safe - make release "
                    "picks this run up again)")
        time.sleep(poll_seconds())
    run_["jobs"] = jobs(run_)
    return run_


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


def push_rc(version):
    """The next release candidate's tag, on the release commit, pushed - which starts the Release
    run. A tag already on this commit is used again (make release run a second time)."""
    tag, sha = "v" + version, git("rev-parse", "HEAD")
    existing = rc_tags(tag)
    for n, at in sorted(existing.items()):
        if at == sha:
            say("%s-rc.%d is already on the release commit" % (tag, n))
            return "%s-rc.%d" % (tag, n)
    rc = "%s-rc.%d" % (tag, max(existing, default=0) + 1)
    git("tag", "-a", rc, "-m", "%s: a release candidate for %s" % (rc, tag), sha)
    git("push", "-q", "origin", "refs/tags/%s" % rc)
    say("pushed %s on %s: the Release run starts" % (rc, sha[:10]))
    return rc


def publish(version, summary, includes):
    tag, branch = "v" + version, "release/v" + version
    sha = git("rev-parse", "HEAD")

    if remote_tag(tag):
        say("the tag %s is already on origin: the release was published" % tag)
        rcs = [("%s-rc.%d" % (tag, n)) for n, at in sorted(rc_tags(tag).items()) if at == sha]
        rr = release_run(rcs[-1], sha) if rcs else {"jobs": [], "conclusion": "success", "url": ""}
    else:
        step("the release candidate")
        rc = push_rc(version)
        rr = release_run(rc, sha)
    git("fetch", "-q", "origin", "--tags")

    for j in rr["jobs"]:
        say("%-62s %s" % (j.get("name", "?"), j.get("conclusion")))
    if not remote_tag(tag):
        # no tag vX.Y.Z: a gate was rejected, or the build failed - nothing was released. The release
        # commit comes off, so the next make release stamps again and pushes the next rc.
        if is_release_commit(version):
            git("reset", "-q", "--hard", "HEAD~1")
        raise Stop("the Release run ended '%s' and %s was not released: %s - a gate rejected, or a failed build (the "
                   "announce job lists every part). The release commit was taken back off the branch (it is now at %s); "
                   "fix what needs fixing and run make release again: it stamps again and pushes the next rc."
                   % (rr.get("conclusion"), tag, rr.get("url", ""), git("rev-parse", "--short", "HEAD")))

    step("main")
    git("fetch", "-q", "origin")
    if is_ancestor(sha, "origin/main"):
        say("origin/main already has the release commit")
    else:
        if not is_ancestor("origin/main", sha):
            raise Stop("%s is released, but origin/main has commits the release commit does not, so main cannot be "
                       "fast-forwarded: merge the release branch into main by hand" % tag)
        git("push", "-q", "origin", "%s:refs/heads/%s" % (sha, branch), "%s:refs/heads/main" % sha)
        say("pushed %s and main at %s" % (branch, sha[:10]))
    if ok("git", "merge-base", "--is-ancestor", "refs/heads/main", sha):
        git("update-ref", "refs/heads/main", sha)   # the local main follows (a fast-forward)

    failed = rr.get("conclusion") != "success"
    if failed:
        say("FAIL the Release run ended '%s' after publishing: %s - re-run its failed jobs on GitHub (Re-run failed "
            "jobs); nothing is built again" % (rr.get("conclusion"), rr.get("url", "")))
    rel = gh_json("release", "view", tag, "--repo", REPO, "--json", "assets,url,isDraft") or {"assets": []}
    if rel.get("isDraft"):
        say("FAIL %s is tagged but its release is still a draft - re-run the run's Publish job" % tag)
        failed = True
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
    if not good:
        raise Stop("%s is published, but something above failed - look at it; re-run the failed jobs of the run, or fix forward" % tag)
    step("%s is released" % tag)
    say("main has it, with its README; releases/%s.md is on main as its record." % tag)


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


def switch_to_release_branch(version):
    """make release VERSION=X.Y.Z from anywhere: release/vX.Y.Z checked out and up to date with
    origin's. Commits only this clone has (not pushed yet) are kept; a branch that has diverged
    from origin's stops here, as does a dirty tree."""
    version = version[1:] if version.startswith("v") else version
    if not VERSION_RE.match(version):
        raise Stop("VERSION must look like 4.4.0, got %r" % version)
    branch = "release/v" + version
    dirty = git("status", "--porcelain")
    if dirty:
        raise Stop("the working tree has uncommitted changes:\n%s" % "\n".join("    " + l for l in dirty.splitlines()[:10]))
    git("fetch", "-q", "origin", "--tags")
    local = ok("git", "rev-parse", "-q", "--verify", "refs/heads/" + branch)
    remote = ok("git", "rev-parse", "-q", "--verify", "refs/remotes/origin/" + branch)
    if not local and not remote:
        raise Stop("there is no %s, here or on origin - start it with: make release-start VERSION=%s" % (branch, version))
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
    return version


def release(dry_run, version=None):
    if version:
        switch_to_release_branch(version)
    if dry_run:
        where = rehearsal_clone()
        step("rehearsal in %s - nothing will be pushed" % where)
    version = branch_version()
    tag = "v" + version
    dirty = git("status", "--porcelain")
    if dirty:
        raise Stop("the working tree has uncommitted changes:\n%s" % "\n".join("    " + l for l in dirty.splitlines()[:10]))
    if not dry_run:
        git("fetch", "-q", "origin", "--tags")
        run(os.environ.get("GH", "gh"), "auth", "status")
    page, summary, includes, unchecked = working_page(version)

    if remote_tag(tag):                       # published: only the pipeline and the checks are left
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
        if not dry_run and not is_ancestor("HEAD", "origin/main"):
            verify_locally(version, None, dry_run)
    else:
        day, body = changelog_section(version)
        if day is None:
            raise Stop("CHANGELOG.md has no '## %s' section" % tag)
        if day != "unreleased":
            raise Stop("CHANGELOG.md's '## %s' heading says '%s', not 'unreleased' - the date is stamped by "
                       "make release, never typed" % (tag, day))
        if not bullets(body):
            raise Stop("CHANGELOG.md's '## %s - unreleased' section has no entries yet" % tag)
        if unchecked and not dry_run and os.environ.get("RELEASE_ALLOW_OPEN_TODOS") == "1":
            say("RELEASE_ALLOW_OPEN_TODOS=1: %d to-do item(s) are open - a rehearsal: reject its rc at Gate 1" % len(unchecked))
        elif unchecked and not dry_run:
            raise Stop("%d to-do item(s) in %s are still open:\n%s\nCheck them off (- [x]) when they are done, or move "
                       "them to an issue, commit, and run make release again" % (len(unchecked), page, "\n".join("    - [ ] " + u for u in unchecked)))
        if local_tag(tag) or remote_tag(tag):
            raise Stop("the tag %s already exists" % tag)
        base = prepare(version, summary, includes, page, today())
        verify_locally(version, base, dry_run)

    summary_card(version, summary, includes, issues)
    if dry_run:
        for u in unchecked:
            say("OPEN TO-DO (a real make release stops on it): - [ ] " + u)
        step("rehearsal done - nothing was pushed")
        say("the release commit is in %s (rm -rf it when you are done looking)" % os.getcwd())
        return
    if not ask(tag):
        sha = git("rev-parse", "--short", "HEAD")
        say("no rc pushed; nothing was pushed. The release commit %s stays on your branch: run make release "
            "again to push its rc, or take it off with: git reset --hard %s~1" % (sha, sha))
        return
    publish(version, summary, includes)


def main(argv):
    try:
        if argv[:1] == ["start"]:
            if len(argv) != 2:
                raise Stop("usage: release.py start X.Y.Z  (make release-start VERSION=X.Y.Z)")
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
