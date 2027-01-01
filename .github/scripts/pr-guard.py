#!/usr/bin/env python3
"""The first check of a pull request (pull-request.yaml): is it a pull request this
release line takes? Nothing else in the run starts unless it is (#171).

  * Into a release line, `release/vX.Y`, and nothing else.
  * From `dev/vX.Y.Z/<topic>`: the same X.Y as the line, and Z its open version - the
    newest heading in the line's CHANGELOG.md, `## vX.Y.Z - unreleased`, or dated but with
    no tag vX.Y.Z yet: an rc was made and not released, and its fix comes in like any other
    (#171). So work for v4.7.0 cannot be merged into release/v4.6, and work for a patch that
    is not open yet waits.
    Or Dependabot's own pull request (author dependabot[bot], branch dependabot/...).
  * Not touching readme.md, however its case is written: it is edited on main (#171).
  * Not touching the documentation - docs/, drafts/, ROADMAP.md, LIMITATIONS.md - which is
    on the branch docs. Deleting it is allowed.

    python3 .github/scripts/pr-guard.py          in the workflow: BASE, HEAD, AUTHOR from
                                                 the event; the merge commit checked out
                                                 (HEAD^1 is the line, HEAD the merge)

Standard library only. The branch names come from whoever opened the pull request, so
they arrive as environment variables, are only compared, and are printed escaped.
"""
import os
import re
import subprocess
import sys

LINE = re.compile(r"^release/v(\d+)\.(\d+)$")
DEV = re.compile(r"^dev/v(\d+)\.(\d+)\.(\d+)/([a-z0-9][a-z0-9._-]*)$")
NEWEST = re.compile(r"^## v(\d+)\.(\d+)\.(\d+) - (unreleased|\d{4}-\d{2}-\d{2})\s*$", re.M)
DEPENDABOT = "dependabot[bot]"
MAIN_ONLY = {"readme.md"}   # compared without regard to case
DOCS_ONLY = re.compile(r"^(docs/|drafts/|wiki/|roadmap\.md$|limitations\.md$)", re.I)


def shown(text):
    """A branch name as it may be printed: anything but a plain character escaped."""
    return "".join(c if c.isprintable() and c not in "`\\" else "\\x%02x" % ord(c) for c in text)[:200]


def open_version(changelog, is_out=lambda tag: True):
    """The line's open version from its CHANGELOG.md, as (X, Y, Z) - or None. make release dates
    the heading for its rc, so a dated version is open until is_out says its tag exists."""
    m = NEWEST.search(changelog or "")
    if not m or (m.group(4) != "unreleased" and is_out("v%s.%s.%s" % m.groups()[:3])):
        return None
    return tuple(int(n) for n in m.groups()[:3])


def problems(base, head, author, files, changelog, is_out=lambda tag: True):
    """Why this pull request is not one the line takes; empty when it is."""
    found = []
    line = LINE.match(base or "")
    if not line:
        return ["the pull request is into `%s`: pull requests go into a release line, `release/vX.Y`" % shown(base or "")]
    x, y = int(line.group(1)), int(line.group(2))
    if head.startswith("dependabot/"):
        if author != DEPENDABOT:
            found.append("`%s` is a Dependabot branch name, but the pull request is by `%s`: use `dev/v%d.%d.Z/<topic>`" % (shown(head), shown(author), x, y))
    else:
        dev = DEV.match(head or "")
        version = open_version(changelog, is_out)
        if not dev:
            found.append("the branch `%s` is not `dev/vX.Y.Z/<topic>` (a topic in lower case: letters, digits, `.`, `_`, `-`)" % shown(head or ""))
        elif (int(dev.group(1)), int(dev.group(2))) != (x, y):
            found.append("the branch is for v%s.%s.%s, but `%s` is the v%d.%d line: open it against `release/v%s.%s`" % (
                dev.group(1), dev.group(2), dev.group(3), base, x, y, dev.group(1), dev.group(2)))
        elif version is None:
            found.append("`%s` has no open version (the newest in its CHANGELOG.md is released): open the next one first" % base)
        elif version[:2] != (x, y):
            found.append("`%s`'s open version is v%d.%d.%d, not on its own line: fix its CHANGELOG.md" % ((base,) + version))
        elif int(dev.group(3)) != version[2]:
            found.append("the branch is for v%d.%d.%s, but `%s`'s open version is v%d.%d.%d: rename the branch `dev/v%d.%d.%d/%s`" % (
                x, y, dev.group(3), base, version[0], version[1], version[2], version[0], version[1], version[2], dev.group(4)))
    for name in sorted(f for f in set(files) if f.lower() in MAIN_ONLY):
        found.append("it changes %s, which is edited on main only, not in a release line: take it out of this pull request" % name)
    docs = sorted(f for f in set(files) if DOCS_ONLY.match(f))
    if docs:
        found.append("it changes documentation (%s), which is on the branch docs: open that part as `dev/docs/<topic>` into docs"
                     % ", ".join(shown(f) for f in docs[:5]) + (" and %d more" % (len(docs) - 5) if len(docs) > 5 else ""))
    return found


def git(*args):
    return subprocess.run(["git"] + list(args), check=True, capture_output=True, text=True).stdout


def tag_on_origin(tag):
    """Whether the release tag exists on origin. The checkout has no tags; asking needs no login."""
    return git("ls-remote", "--tags", "origin", "refs/tags/" + tag).strip() != ""


def main(env):
    base, head, author = env.get("BASE", ""), env.get("HEAD", ""), env.get("AUTHOR", "")
    try:
        files = [f for f in git("diff", "--name-only", "--no-renames", "HEAD^1", "HEAD").splitlines() if f]
        # taking documentation out of a line is what it is for: only adding or changing it is refused
        gone = {f for f in git("diff", "--name-only", "--no-renames", "--diff-filter=D", "HEAD^1", "HEAD").splitlines() if DOCS_ONLY.match(f)}
        files = [f for f in files if f not in gone]
        changelog = git("show", "HEAD^1:CHANGELOG.md")
        found = problems(base, head, author, files, changelog, tag_on_origin)
    except (subprocess.CalledProcessError, OSError) as err:
        print("::error title=Pull request::cannot read the pull request's changes: %s" % err)
        return 1
    prefix = "::error title=Pull request::" if env.get("GITHUB_ACTIONS") == "true" else "error: "
    for p in found:
        print(prefix + p)
    summary = env.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("## Pull request: `%s` into `%s`\n\n" % (shown(head), shown(base)))
            f.write("".join("- :x: %s\n" % p for p in found) if found else "The line takes it: the checks run.\n")
    if not found:
        print("`%s` into `%s`: the line takes it (%d files changed)." % (shown(head), shown(base), len(files)))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(os.environ))
