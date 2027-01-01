#!/usr/bin/env python3
"""Write the parts of the README, LIMITATIONS.md, ROADMAP.md and the Limitations page that have a source of truth (#134).

    python3 .github/scripts/readme-generate.py                     # readme-generate.py: all of it
    python3 .github/scripts/readme-generate.py --offline           # only what needs no network
    python3 .github/scripts/readme-generate.py --check --offline   # make check: exit 1 on drift

After v4.5.0 none of the per-release README updates were made by hand - the platform
table still said v4.4.0, the planned rows described old plans, the Limitations page
listed bugs v4.5.0 had fixed. So these parts are written from where the facts live,
and `make check` fails when the offline ones drift:

  LIMITATIONS.md, region "platforms" the platform grid, and how many builds have been run:
                                     from test/platforms/results/ (a run as a normal user,
                                     <os>-<arch>.txt, and as root, <os>-<arch>.root.txt)
  limitations.md, region "tested"    the "Last run" column of the table - each row's
                                     platforms named by the binaries in its "Binaries"
                                     column; the other columns are written by hand
  limitations.md, region "bugs"      the open issues labelled `bug` (network)
  ROADMAP.md                         the planned rows, from the open milestones: the
                                     working page's Summary: while the release branch
                                     exists, else a `Summary:` line in the milestone's
                                     description (network; readme-reconcile.py writes them)
  readme.md, region "downloads"      the table of every binary of the latest release, with
                                     each system's icon: from .github/scripts/downloads.py
  readme.md, "## How is shint?"     checked: every channel the release workflow publishes
                                     must be in the README's install lines

(Until v4.6.0 the platform grid and the Roadmap were sections of readme.md; the README is
now short and links to LIMITATIONS.md and ROADMAP.md.)

A region is the text between `<!-- generated: NAME ... -->` and `<!-- end generated: NAME -->`;
nothing outside the regions and the Roadmap rows is touched. Exit status: 0 done (with
--check: nothing drifted); 1 --check found drift, or an install channel is missing;
2 an input is not in a shape this understands.

Standard library only, like docs/build.py.
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))
REPO = "dmartsapp/shint"
RESULTS_URL = "https://github.com/%s/blob/main/test/platforms/" % REPO

sys.path.insert(0, os.path.join(TOP, "test", "platforms"))
import platforms as P  # noqa: E402

# What a release offers for download (the release page's table is made from it too).
_spec = importlib.util.spec_from_file_location("downloads", os.path.join(HERE, "downloads.py"))
downloads = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(downloads)

# Run on every change, not by a platform test: the maintainer's Mac runs `make check`,
# and Check runs it on GitHub's Ubuntu runners after every merge to main.
CONTINUOUS = {"darwin/arm64": ("every change", "**Every change**: `make check` on the maintainer's Mac"),
              "linux/amd64": ("every change", "**Every merge**: `make check` on GitHub's Ubuntu runners")}

# The README's grid: one row per system, in this order.
SYSTEMS = [("darwin", "macOS"), ("linux", "Linux"), ("windows", "Windows"), ("freebsd", "FreeBSD"),
           ("netbsd", "NetBSD"), ("openbsd", "OpenBSD"), ("solaris", "Solaris"), ("illumos", "illumos"),
           ("android", "Android"), ("aix", "AIX")]

# The README's section that says how to install shint. The wording is on purpose - Drax's
# way of asking: "What is shint?", "Why is shint?", "How is shint?".
INSTALL_HEADING = "## How is shint?"

# What a user types for each channel the release workflow publishes: (its job in
# release.yaml, what the README's install section must show, the channel's name).
CHANNELS = [("homebrew", "brew install dmartsapp/tap/shint", "Homebrew"),
            ("package-repo", "apt install shint", "apt"),
            ("package-repo", "dnf install shint", "dnf"),
            ("docker-hub", "docker run --rm farhansabbir/shint", "Docker"),
            ("winget", "winget install dmartsapp.shint", "winget")]
# winget lists a package only once Microsoft has merged its first pull request: until then the
# README must not tell anyone to install from it. Listed since 2026-12-31 (#123).
WINGET_LISTED = True

NO_RUN = "**No run committed.**"

REGION = re.compile(r"(<!-- generated: (\w+)\b[^\n]*-->\n)(.*?)(<!-- end generated: \2 -->)", re.S)


class Unreadable(Exception):
    pass


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def regions(text):
    return {m.group(2): m.group(3) for m in REGION.finditer(text)}


def replace_region(text, name, body):
    found = [m for m in REGION.finditer(text) if m.group(2) == name]
    if len(found) != 1:
        raise Unreadable("expected one region '%s', found %d" % (name, len(found)))
    m = found[0]
    return text[:m.start(3)] + body + text[m.end(3):]


# --- the platform runs -----------------------------------------------------------------

def latest(runs):
    return max(runs, key=lambda r: r.get("tested_at", "")) if runs else None


def release_word(run):
    release = run.get("release", "")
    if re.match(r"^v\d+\.\d+\.\d+$", release):
        return release
    return "a dev build of %s" % run.get("tested_at", "")[:10]


def mark(run):
    return "✅" if run["result"] == "pass" else "❌"


def grid_cell(name, runs):
    if name in CONTINUOUS:
        return "✅ " + CONTINUOUS[name][0]
    run = latest(runs.get(name))
    return "%s %s" % (mark(run), release_word(run)) if run else "⬜"


def counts(run):
    out = ["%s passed" % run["passed"]]
    if run.get("failed") not in ("", "0", None):
        out.append("%s failed" % run["failed"])
    if run.get("skipped") not in ("", "0", None):
        out.append("%s skipped" % run["skipped"])
    return ", ".join(out)


def run_text(run):
    who = {"administrator": "as an administrator", "root": "as root"}.get(run["privileges"], "as a normal user")
    return "%s [%s](%s%s), %s, %s: %s" % (mark(run), release_word(run), RESULTS_URL, run["file"],
                                          run.get("os") or "system not given", who, counts(run))


def platforms_region(runs):
    """LIMITATIONS.md's region "platforms": the grid, and the line above and the key below it."""
    by_os = {}
    for p in P.platforms():
        by_os.setdefault(p.goos, []).append(p)
    unknown = sorted(set(by_os) - {s for s, _ in SYSTEMS})
    if unknown:
        raise Unreadable("no row in SYSTEMS for %s" % ", ".join(unknown))
    rows = []
    for goos, label in SYSTEMS:
        archs = {p.arch: p for p in by_os.get(goos, [])}
        cells = [grid_cell(archs[a].name, runs) if a in archs else "-" for a in ("amd64", "arm64")]
        others = [p for a, p in sorted(archs.items()) if a not in ("amd64", "arm64")]
        other = []
        for p in others:
            cell = grid_cell(p.name, runs)
            other.append("⬜ %s" % p.arch if cell == "⬜" else "%s (%s)" % (cell, p.arch))
        cells.append(" &nbsp; ".join(other) if other else "-")
        rows.append("| %s | %s |" % (label, " | ".join(cells)))
    every = P.platforms()
    run_by_us = [p for p in every if p.name in CONTINUOUS or runs.get(p.name)]
    return "\n".join([
        "- **Not every build has been run.** Every release ships %d binaries; the project has results for %d of them:" % (
            len(every), len(run_by_us)),
        "",
        "| Platform | amd64 | arm64 | Other |",
        "|---|:-:|:-:|:-:|",
    ] + rows + [
        "",
        "✅ **every change**: the whole test suite runs on it. ✅ **vX.Y.Z**: its [platform test](test/platforms/) "
        "passed with that release's binary, as a normal user or as root - the [results](test/platforms/results/) are "
        "committed. ❌: its last run failed. ⬜ built for every release, with no run committed yet: if you use one, a run "
        "of its platform test is the most useful thing you can send ([Testers wanted](https://shint.dmarts.app/docs/limitations.html#testers-wanted)). "
        "A dash: there is no such build.",
        "",
    ])


def split_row(line):
    cells = re.split(r"(?<!\\)\|", line.strip())
    return [c.strip() for c in cells[1:-1]]


def tested_region(body, runs):
    """The Limitations page's region "tested": its table with the "Last run" column written."""
    lines = body.split("\n")
    table = [i for i, l in enumerate(lines) if l.startswith("|")]
    if len(table) < 3:
        raise Unreadable("the region 'tested' has no table")
    header = split_row(lines[table[0]])
    try:
        col_bin, col_run = header.index("Binaries"), header.index("Last run")
    except ValueError:
        raise Unreadable("the 'tested' table needs a 'Binaries' and a 'Last run' column, has %s" % header)
    by_asset = {p.asset: p for p in P.platforms()}
    seen = {}
    for i in table[2:]:
        cells = split_row(lines[i])
        if len(cells) != len(header):
            raise Unreadable("a row of the 'tested' table has %d cells, not %d: %s" % (len(cells), len(header), lines[i][:60]))
        assets = re.findall(r"`(shint\.[a-z0-9]+\.[a-z0-9]+(?:\.exe)?)`", cells[col_bin])
        if not assets:
            raise Unreadable("a row of the 'tested' table names no binary: %s" % lines[i][:60])
        names = []
        for a in assets:
            if a not in by_asset:
                raise Unreadable("the 'tested' table names %s, which is not built" % a)
            if a in seen:
                raise Unreadable("the 'tested' table names %s twice" % a)
            seen[a] = True
            names.append(by_asset[a].name)
        cells[col_run] = last_run(names, runs)
        lines[i] = "| %s |" % " | ".join(cells)
    missing = sorted(set(by_asset) - set(seen))
    if missing:
        raise Unreadable("the 'tested' table has no row for %s" % ", ".join(missing))
    return "\n".join(lines)


def last_run(names, runs):
    def one(name):
        parts = []
        if name in CONTINUOUS:
            parts.append(CONTINUOUS[name][1])
        parts += [run_text(r) for r in runs.get(name, [])]
        return "; ".join(parts)

    if len(names) == 1:
        return one(names[0]) or NO_RUN
    run = [n for n in names if one(n)]
    if not run:
        return NO_RUN
    text = "; ".join("`%s`: %s" % (n, one(n)) for n in run)
    rest = [n for n in names if n not in run]
    return text + ("; the others: no run committed." if rest else "")


# --- the open bugs and the plans (network) ------------------------------------------------

def gh_json(*args):
    out = subprocess.run(["gh"] + list(args), capture_output=True, text=True)
    if out.returncode != 0:
        raise Unreadable("gh %s: %s" % (" ".join(args[:3]), out.stderr.strip()[:200]))
    return json.loads(out.stdout or "null")


def bugs_region(issues):
    if not issues:
        return "None known.\n"
    clean = lambda s: re.sub(r"\s+", " ", s).replace("<", "&lt;").strip()
    return "\n".join("- [#%d](%s): %s" % (i["number"], i["url"], clean(i["title"]))
                     for i in sorted(issues, key=lambda i: i["number"])) + "\n"


def line_of(version):
    return "release/" + version.rsplit(".", 1)[0]


def working_page_summary(version):
    """The Summary: of vX.Y.Z's working page, if its line has it open: the line's page is its open version's."""
    for ref in ("origin/" + line_of(version), line_of(version)):
        out = subprocess.run(["git", "show", "%s:branch_readme.md" % ref], capture_output=True, text=True, cwd=TOP)
        if out.returncode == 0 and re.match(r"^# shint %s\b" % re.escape(version), out.stdout):
            m = re.search(r"^Summary:[ \t]*(.+?)\s*$", out.stdout, re.M)
            return (m.group(1) if m else None), True
    return None, False


def plans(milestones):
    out = []
    for m in milestones:
        title = m.get("title", "")
        if not re.match(r"^v\d+\.\d+\.\d+$", title):
            continue
        summary, branch = working_page_summary(title)
        if not branch:
            found = re.search(r"^Summary:[ \t]*(.+?)\s*$", m.get("description") or "", re.M)
            summary = found.group(1) if found else None
        out.append({"title": title, "summary": summary, "due_on": m.get("due_on"), "url": m.get("html_url"),
                    "link": "https://github.com/%s/blob/%s/branch_readme.md" % (REPO, line_of(title)) if branch else None})
    return out


# --- install channels ---------------------------------------------------------------------

def install_problems(readme, workflow):
    install = re.search(r"^%s\n(.*?)^## " % re.escape(INSTALL_HEADING), readme, re.S | re.M)
    if not install:
        return ["the README has no '%s' section, where it says how to install shint" % INSTALL_HEADING]
    jobs = set(re.findall(r"^  ([a-z0-9-]+):\s*$", workflow, re.M))
    problems = []
    for job, shown, name in CHANNELS:
        if job == "winget" and not WINGET_LISTED:
            if shown in install.group(1):
                problems.append("the README tells people to `%s`, but winget has not listed shint yet (WINGET_LISTED)" % shown)
            continue
        if job in jobs and shown not in install.group(1):
            problems.append("the release publishes to %s (job `%s`), but the README's install section lacks `%s`" % (name, job, shown))
    return problems


# --- the whole thing ----------------------------------------------------------------------

def generate(readme, limits, limitations, runs, issues=None, workflow=""):
    """(new README, new LIMITATIONS.md, new Limitations page, problems): the regions written, and
    the README's install lines checked; issues None leaves "bugs" as it is. A README without a
    "downloads" region keeps its text. No Limitations page (None) on a release line: the
    documentation is on the branch `docs`."""
    if "downloads" in regions(readme):
        readme = replace_region(readme, "downloads", downloads.readme())
    limits = replace_region(limits, "platforms", platforms_region(runs))
    if limitations is not None:
        limitations = replace_region(limitations, "tested", tested_region(regions(limitations).get("tested", ""), runs))
        if issues is not None:
            limitations = replace_region(limitations, "bugs", bugs_region(issues))
    return readme, limits, limitations, install_problems(readme, workflow)


LIMITATIONS_PAGE = os.path.join(TOP, "docs", "src", "limitations.md")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--readme", default=os.path.join(TOP, "readme.md"), help="its download table; checked for the install channels")
    ap.add_argument("--limitations-md", default=os.path.join(TOP, "LIMITATIONS.md"), help="its platform grid")
    ap.add_argument("--roadmap", default=os.path.join(TOP, "ROADMAP.md"), help="its planned rows")
    ap.add_argument("--limitations", help="the Limitations page (default: docs/src/limitations.md, where there is one)")
    ap.add_argument("--workflow", default=os.path.join(TOP, ".github", "workflows", "release.yaml"))
    ap.add_argument("--results", default=P.HERE, help="the test/platforms directory")
    ap.add_argument("--offline", action="store_true", help="no GitHub: leave the bugs and the roadmap's plans alone")
    ap.add_argument("--check", action="store_true", help="change nothing; exit 1 if anything would change")
    a = ap.parse_args(argv)
    try:
        readme, limits, limitations, workflow = read(a.readme), read(a.limitations_md), None, read(a.workflow)
        if a.limitations or os.path.exists(LIMITATIONS_PAGE):
            limitations = read(a.limitations or LIMITATIONS_PAGE)
        road = new_road = read(a.roadmap) if not a.offline else None
        issues = None
        if not a.offline:
            issues = gh_json("issue", "list", "--repo", REPO, "--label", "bug", "--state", "open",
                             "--limit", "200", "--json", "number,title,url")
        new_readme, new_limits, new_limitations, problems = generate(readme, limits, limitations, P.runs(a.results), issues, workflow)
        if not a.offline:
            milestones = gh_json("api", "repos/%s/milestones?state=open&per_page=100" % REPO)
            new_road = roadmap(road, milestones)
    except (Unreadable, OSError, ValueError) as e:
        print("readme-generate: %s" % e, file=sys.stderr)
        return 2
    for p in problems:
        print("readme-generate: %s" % p, file=sys.stderr)
    files = [(a.readme, readme, new_readme), (a.limitations_md, limits, new_limits), (a.limitations or LIMITATIONS_PAGE, limitations, new_limitations), (a.roadmap, road, new_road)]
    drift = [(path, new) for path, old, new in files if old is not None and old != new]
    if a.check:
        for path, _ in drift:
            print("readme-generate: %s is not what readme-generate.py writes - run readme-generate.py" % os.path.relpath(path, TOP), file=sys.stderr)
        if not drift and not problems:
            print("readme-generate: the generated parts of the README, LIMITATIONS.md, ROADMAP.md and the Limitations page are current")
        return 1 if drift or problems else 0
    for path, new in drift:
        write(path, new)
        print("wrote %s" % os.path.relpath(path, TOP))
    return 1 if problems else 0


def roadmap(text, milestones):
    """ROADMAP.md's planned rows, through readme-reconcile.py with the open milestones' plans."""
    spec = importlib.util.spec_from_file_location("readme_reconcile", os.path.join(HERE, "readme-reconcile.py"))
    rr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rr)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(plans(milestones), f)
    try:
        cwd = os.getcwd()
        os.chdir(TOP)
        try:
            tags = rr.read_git_tags()
            releasing = os.environ.get("SHINT_RELEASING", "").split()  # "vX.Y.Z YYYY-MM-DD" from make release
            if len(releasing) == 2 and rr.TAG.match(releasing[0]):
                tags.setdefault(releasing[0], rr.parse_day(releasing[1]))
            new, changes, warnings = rr.reconcile(text, tags, rr.read_changelog("CHANGELOG.md"),
                                                  rr.read_milestones_data(milestones), None, None, None, (), rr.read_plans(f.name),
                                                  parts=("roadmap",))
        finally:
            os.chdir(cwd)
    except rr.Unreadable as e:
        raise Unreadable(str(e))
    finally:
        os.unlink(f.name)
    for c in changes:
        print("roadmap: " + c)
    for w in warnings:
        print("roadmap: WARNING " + w, file=sys.stderr)
    return new


if __name__ == "__main__":
    sys.exit(main())
