#!/usr/bin/env python3
"""main's README row for a release line, replaced in place by the line's final run (#171).

main's README has one row per live line, each marked at its end with an HTML comment,
which GitHub does not show:

    | **4.6** | [v4.6.1](https://github.com/dmartsapp/shint/releases/tag/v4.6.1) | 2027-01-02 | ... | <!-- line v4.6 -->

A release of the line changes that one row and nothing else: every vX.Y.Z of the line in it
becomes the new tag, and its date (YYYY-MM-DD) the day of the release. Through GitHub's API,
so the commit on main is GitHub's own, signed. If it cannot - no such row, no access - it
says so as a warning and exits 0: the release is out, and the row is edited by hand.

    python3 .github/scripts/readme-row.py      TAG, REPO, GH_TOKEN from the workflow
                                               (TODAY=YYYY-MM-DD for the tests)

Standard library only.
"""
import base64
import datetime
import json
import os
import re
import subprocess
import sys


def gh_cli(args, stdin=None):
    r = subprocess.run(["gh"] + args, input=stdin, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])
    return r.stdout


def new_row(text, tag, day):
    """(README text with the line's row replaced, the old row, the new row) - or (None, ...)
    when the README has no row for the line."""
    x, y = tag[1:].split(".")[:2]
    mark = "<!-- line v%s.%s -->" % (x, y)
    lines = text.split("\n")
    at = [i for i, l in enumerate(lines) if mark in l]
    if len(at) != 1:
        return None, len(at), mark
    old = lines[at[0]]
    new = re.sub(r"\bv%s\.%s\.\d+\b" % (x, y), tag, old)
    new = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", day, new)
    lines[at[0]] = new
    return "\n".join(lines), old, new


def main(env, gh=gh_cli):
    tag, repo = env.get("TAG", ""), env.get("REPO", "")
    day = env.get("TODAY") or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    if not re.match(r"^v\d+\.\d+\.\d+$", tag):
        print("::warning title=README row::%r is not vX.Y.Z: main's README was left alone" % tag)
        return 0
    try:
        got = json.loads(gh(["api", "repos/%s/contents/README.md?ref=main" % repo]))
        text = base64.b64decode(got["content"]).decode("utf-8")
        changed, old, new = new_row(text, tag, day)
        if changed is None:
            print("::warning title=README row::main's README has %d rows marked `%s`, not one: the row for %s was not "
                  "changed - edit it by hand" % (old, new, tag))
            return 0
        if changed == text:
            print("main's README already says %s for its line: %s" % (tag, new))
            return 0
        body = json.dumps({"message": "README: the %s row - %s, released %s" % (tag.rsplit(".", 1)[0], tag, day),
                           "content": base64.b64encode(changed.encode("utf-8")).decode(), "sha": got["sha"], "branch": "main"})
        gh(["api", "-X", "PUT", "repos/%s/contents/README.md" % repo, "--input", "-"], stdin=body)
    except (RuntimeError, ValueError, KeyError) as err:
        print("::warning title=README row::main's README row for %s was not changed (%s): the release is out - edit "
              "the row by hand" % (tag, err))
        return 0
    print("main's README: %s\n          now: %s" % (old, new))
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("main's README row for the line now says **%s**.\n" % tag)
    return 0


if __name__ == "__main__":
    sys.exit(main(os.environ))
