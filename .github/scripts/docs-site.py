#!/usr/bin/env python3
"""The documentation branch's own tool (#171): build and check every folder of the site against
the app it documents, and guard the pull requests into `docs` and `main`.

    python3 .github/scripts/docs-site.py check    build each folder in a scratch copy of its app and
                                                 compare with what is committed; links, anchors,
                                                 the generator's tests, every flag documented.
                                                 A draft's changelog page is built, not compared
    python3 .github/scripts/docs-site.py build    the same, and write the pages back
    python3 .github/scripts/docs-site.py guard    for a pull request (env BASE, HEAD; run on the
                                                 merge commit, so HEAD^1..HEAD is what it changes)

    python3 .github/scripts/docs-site.py release vX.Y.Z
                                                 once vX.Y.Z is out: its coverage, platform
                                                 results, open bugs and roadmap row, then `build`.
                                                 Changes files, commits nothing (make release
                                                 commits it and opens the pull request)

The folders, and the app each is built against:

    docs/           the newest released line: its newest release tag (v4.6.0, ...)
    docs/vX.Y/      the line before, once a newer one is released: its newest release tag
    drafts/vX.Y/    a line not released yet: origin's release/vX.Y

The Project pages (section: Project in docs/src) belong to the site, not to a line: a build of
any other folder gets them too, so its links to them resolve. Needs git, python3 and go; reads
the tags and origin's branches, so a workflow fetches them first. Standard library only.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FINAL = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
DOCS_PATHS = re.compile(r"^(docs/|drafts/|wiki/|ROADMAP\.md$|LIMITATIONS\.md$|\.github/workflows/docs\.yaml$|\.github/scripts/(docs-site|test_docs_site)\.py$)")
APP_DOCS = ["docs", "ROADMAP.md", "LIMITATIONS.md"]


def git(*args, cwd=ROOT):
    return subprocess.run(["git"] + list(args), cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def releases():
    """{(x, y): newest vX.Y.Z tag} for every line with a release."""
    newest = {}
    for tag in git("tag", "-l", "v*").split():
        m = FINAL.match(tag)
        if m:
            key, ver = (int(m.group(1)), int(m.group(2))), tuple(int(g) for g in m.groups())
            if key not in newest or ver > newest[key][0]:
                newest[key] = (ver, tag)
    return {k: v[1] for k, v in newest.items()}


def folders():
    """[(folder, app ref, label)] for every folder of the site on this branch."""
    rel = releases()
    if not rel:
        sys.exit("docs-site: no release tags here - fetch them (git fetch --tags)")
    newest = max(rel)
    out = [("docs", rel[newest], "the newest released line, %d.%d" % newest)]
    for d in sorted((ROOT / "docs").glob("v*.*")):
        m = re.match(r"^v(\d+)\.(\d+)$", d.name)
        if m and (int(m.group(1)), int(m.group(2))) in rel:
            out.append(("docs/" + d.name, rel[(int(m.group(1)), int(m.group(2)))], "the line before"))
    for d in sorted((ROOT / "drafts").glob("v*.*")):
        out.append(("drafts/" + d.name + "/docs", "origin/release/" + d.name, "a line not released yet"))
    return out


def project_pages():
    pages = []
    for f in sorted((ROOT / "docs/src").glob("*.md")):
        if re.search(r"^section:\s*Project\s*$", f.read_text().split("\n---", 1)[0], re.M):
            pages.append(f)
    return pages


def app_with(src, home, ref, tree):
    """The app at ref in the empty folder tree, with the documentation in src as its docs/ and
    home's ROADMAP.md and LIMITATIONS.md."""
    archive = subprocess.run(["git", "archive", ref], cwd=ROOT, check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(tree)], input=archive, check=True)
    for name in APP_DOCS:
        p = tree / name
        shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
    shutil.copytree(src, tree / "docs", ignore=shutil.ignore_patterns("v[0-9]*"))
    for name in ("ROADMAP.md", "LIMITATIONS.md"):
        if (home / name).exists():
            shutil.copy2(home / name, tree / name)


def release_facts(page):
    """(summary, [folded releases]) from a release's page, releases/vX.Y.Z.md."""
    summary = re.search(r"^Summary:[ \t]*(.+)$", page, re.M)
    folded = re.search(r"^Includes:[ \t]*(.*)$", page, re.M)
    return (summary.group(1).strip() if summary else ""), (folded.group(1).replace(",", " ").split() if folded else [])


def link_release(roadmap, tag):
    """The roadmap's row of tag, linked to the release's page."""
    return re.sub(r"^\| (?:\[)?\*\*%s\*\*(?:\]\([^)]*\))? \|" % re.escape(tag),
                  "| [**%s**](releases/%s.md) |" % (tag, tag), roadmap, flags=re.M)


def after_release(tag):
    """What a release changes in its documentation. Returns the problems found.

    The roadmap and LIMITATIONS.md are the newest line's: a release of the
    line before changes its own folder only."""
    m = FINAL.match(tag)
    if not m:
        return ["%s is not a release tag, vX.Y.Z" % tag]
    key = (int(m.group(1)), int(m.group(2)))
    rel, line = releases(), "v%d.%d" % key
    if rel.get(key) != tag:
        return ["%s is not the newest release of its line here (git fetch --tags)" % tag]
    if (ROOT / "drafts" / line).exists():
        return ["%s's documentation is still in drafts/%s: move docs/ to docs/vX.Y and drafts/%s/docs to docs/ first, "
                "then run this again" % (tag, line, line)]
    newest = key == max(rel)
    folder = "docs" if newest else "docs/" + line
    if not (ROOT / folder / "src").exists():
        return ["%s is not here: the %s line has no documentation on this branch" % (folder, line)]
    problems = []
    with tempfile.TemporaryDirectory(prefix="docs-release-") as tmp:
        tree = Path(tmp)
        app_with(ROOT / folder, ROOT, tag, tree)
        subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
        subprocess.run(["git", "fetch", "-q", str(ROOT), "refs/tags/*:refs/tags/*"], cwd=tmp, check=True)
        steps = [["coverage.py", "--version", tag]]
        if newest:
            page = tree / "releases" / (tag + ".md")
            summary, folded = release_facts(page.read_text()) if page.exists() else ("", [])
            reconcile = ["readme-reconcile.py", "--tag", tag]
            if summary:
                reconcile += ["--summary", summary]
            if folded:
                reconcile += ["--folded", ",".join(folded)]
            steps += [reconcile, ["readme-generate.py"]]
        for step in steps:
            r = subprocess.run([sys.executable, ".github/scripts/" + step[0]] + step[1:], cwd=tmp, capture_output=True, text=True)
            for text in (r.stdout + r.stderr).splitlines():
                print("    " + text)
            if r.returncode:
                problems.append("%s failed (exit %d)" % (step[0], r.returncode))
        if problems:
            return problems
        back = ["docs/coverage.json", "docs/src/tech-coverage.md"]
        if newest:
            road = tree / "ROADMAP.md"
            road.write_text(link_release(road.read_text(), tag))
            back += ["docs/src/limitations.md", "ROADMAP.md", "LIMITATIONS.md"]
        for name in back:
            to = ROOT / (folder + name[len("docs"):] if name.startswith("docs/") else name)
            shutil.copy2(tree / name, to)
    return problems


def build(folder, ref, write):
    """Build one folder in a scratch copy of the app at ref. Returns the problems found."""
    src = ROOT / folder
    home = src.parent if folder.startswith("drafts/") else ROOT   # where its ROADMAP.md is
    problems = []
    with tempfile.TemporaryDirectory(prefix="docs-site-") as tmp:
        tree = Path(tmp)
        app_with(src, home, ref, tree)
        if folder != "docs":
            for page in project_pages():
                shutil.copy2(page, tree / "docs/src" / page.name)
            if (ROOT / "docs/assets/project").exists():
                shutil.copytree(ROOT / "docs/assets/project", tree / "docs/assets/project", dirs_exist_ok=True)
        if (ROOT / "docs/book").exists():
            shutil.copytree(ROOT / "docs/book", tree / "docs/book", dirs_exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)

        r = subprocess.run([sys.executable, "docs/build.py"], cwd=tmp, capture_output=True, text=True)
        problems += [l for l in (r.stdout + r.stderr).splitlines() if l.startswith("PROBLEM")]
        if r.returncode and not problems:
            problems.append("docs/build.py failed: " + (r.stderr or r.stdout).strip()[-400:])

        own = {p.name for p in (src.glob("*.html"))} | {"%s.html" % p.stem for p in (src / "src").glob("*.md")} | {"changelog.html"}
        if folder != "docs":
            own -= {"%s.html" % p.stem for p in project_pages()}
        draft = re.match(r"^drafts/v(\d+\.\d+)/docs$", folder)
        for name in sorted(own):
            built, committed = tree / "docs" / name, src / name
            if not built.exists():
                continue
            if draft:
                built.write_text(mark_draft(built.read_text(), draft.group(1)))
            if write:
                shutil.copy2(built, committed)
            elif draft and name == "changelog.html":
                continue    # the line's CHANGELOG.md moves with every change merged there: `build` refreshes it
            elif not committed.exists() or committed.read_bytes() != built.read_bytes():
                problems.append("%s/%s is not what its sources build - run: python3 .github/scripts/docs-site.py build" % (folder, name))
        for name in sorted(own):
            if not (tree / "docs" / name).exists() and (src / name).exists():
                problems.append("%s/%s has no source any more - delete it" % (folder, name))

        # The flags test is in the command line's package: cmd/ from v4.7 (#148), the
        # root before. A run that finds no such test is a failure, never a pass.
        flags_pkg = "./cmd" if (tree / "cmd" / "docs_flags_test.go").exists() else "."
        for cmd in ([sys.executable, "docs/test_build.py"],
                    [sys.executable, ".github/scripts/test_downloads.py"],   # the icons and install links are here
                    ["go", "test", "-count=1", "-v", "-run", "^TestEveryFlagIsDocumented$", flags_pkg]):
            r = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True)
            ran = cmd[0] != "go" or "--- PASS: TestEveryFlagIsDocumented" in r.stdout
            if r.returncode or not ran:
                problems.append("%s: %s failed:\n%s" % (folder, " ".join(cmd[-2:] if cmd[0] == "go" else cmd[1:]), (r.stdout + r.stderr).strip()[-1500:] or "no test ran"))
    return problems


def mark_draft(html, line):
    """A page of a line not released yet, as the site serves it: noindex, and a banner
    that says so and points to the released pages. main serves the whole tree, drafts/
    too, so this is what keeps a draft from passing for the documentation."""
    if 'name="robots"' not in html:
        html = html.replace("</head>", '<meta name="robots" content="noindex">\n</head>', 1)
    banner = ('<div class="draft-banner" role="note" style="background:#fff4d6;color:#3d2e00;'
              'border-bottom:1px solid #e0c56e;padding:.6em 1em;text-align:center">'
              '<strong>Draft:</strong> shint %s is not released yet, and these pages may still change. '
              'The documentation of the released shint is at <a href="/docs/" style="color:inherit">'
              'shint.dmarts.app/docs</a>.</div>' % line)
    if "draft-banner" not in html:
        html = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + "\n" + banner, html, count=1)
    return html


def guard(base, head, changed):
    """Why this pull request may not go in, or [] if it may."""
    problems = []
    if base == "docs":
        if not re.match(r"^dev/docs/[a-z0-9][a-z0-9._-]*$", head):
            problems.append("a pull request into docs comes from dev/docs/<topic> (lower case, digits, . _ -), not %s" % head)
    elif base == "main":
        if head != "docs":
            problems.append("a pull request into main comes only from docs, not %s: work for the app goes into its line, release/vX.Y" % head)
    else:
        problems.append("this check is for pull requests into docs or main, not %s" % base)
    outside = [f for f in changed if not DOCS_PATHS.match(f)]
    if outside:
        problems.append("it changes files outside the documentation: %s" % ", ".join(outside[:10]) + (" ..." if len(outside) > 10 else ""))
    return problems


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "guard":
        changed = git("diff", "--name-only", "--no-renames", "HEAD^1", "HEAD").splitlines()   # a rename: both names
        problems = guard(os.environ.get("BASE", ""), os.environ.get("HEAD", ""), changed)
        for p in problems:
            print("::error::%s" % p if os.environ.get("GITHUB_ACTIONS") else "docs-site: " + p)
        return 1 if problems else 0
    if cmd == "release" and len(argv) == 3:
        print("==> %s: what the release changes" % argv[2], flush=True)
        problems = after_release(argv[2])
        if problems:
            print("\n".join("docs-site: " + p for p in problems))
            return 1
        cmd = "build"
    if cmd not in ("check", "build"):
        print(__doc__)
        return 2
    problems = []
    for folder, ref, label in folders():
        print("==> %s, against %s (%s)" % (folder, ref, label), flush=True)
        found = build(folder, ref, cmd == "build")
        problems += found
        print("    %s" % ("ok" if not found else "%d problem(s)" % len(found)), flush=True)
    for p in problems:
        print("::error::%s" % p.splitlines()[0] if os.environ.get("GITHUB_ACTIONS") else p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
