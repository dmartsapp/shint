#!/usr/bin/env python3
"""Is every flag of this line documented? The pages are on the branch docs, so this reads them
from there and runs TestEveryFlagIsDocumented on them (part of make check).

    python3 .github/scripts/docs-flags.py

The line X.Y is CHANGELOG.md's newest version. Its pages are drafts/vX.Y/docs/src until it is
released, then docs/src, and docs/vX.Y/src once a newer line is out. origin's docs is fetched; without a
network the copy fetched last is used, and without any copy this fails. A new flag's page is
merged into docs first, then the flag into the line. Standard library only.
"""
import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile

TEST = "TestEveryFlagIsDocumented"
REF = "refs/remotes/origin/docs"


def git(*args):
    return subprocess.run(["git"] + list(args), capture_output=True)


def folder(line, tree):
    """Where the line's pages are, given every folder that has a src on docs - or None."""
    for f in ("drafts/v%s/docs/src" % line, "docs/v%s/src" % line, "docs/src"):
        if f in tree:
            return f
    return None


def main():
    with open("CHANGELOG.md", encoding="utf-8") as f:
        m = re.search(r"^## v(\d+\.\d+)\.\d+ - ", f.read(), re.M)
    if not m:
        print("docs-flags: CHANGELOG.md has no version", file=sys.stderr)
        return 1
    # One commit is enough on a runner, whose clone is shallow already; in a whole clone,
    # --depth would cut the history of docs off there.
    shallow = git("rev-parse", "--is-shallow-repository").stdout.strip() == b"true"
    r = git("fetch", "-q", *(["--depth=1"] if shallow else []), "--no-tags", "origin", "+refs/heads/docs:" + REF)
    if git("rev-parse", "-q", "--verify", REF).returncode != 0:
        print("docs-flags: the branch docs is not here and could not be fetched: %s" % r.stderr.decode().strip()[-200:], file=sys.stderr)
        return 1
    if r.returncode != 0:
        print("could not fetch docs: checking against the copy fetched last")
    tree = set(git("ls-tree", "-r", "-d", "--name-only", REF).stdout.decode().split("\n"))
    src = folder(m.group(1), tree)
    if not src:
        print("docs-flags: no pages for v%s on docs" % m.group(1), file=sys.stderr)
        return 1
    print("every flag of v%s, against %s on docs (%s)" % (m.group(1), src, git("rev-parse", "--short", REF).stdout.decode().strip()))
    with tempfile.TemporaryDirectory(prefix="docs-flags-") as tmp:
        with tarfile.open(fileobj=io.BytesIO(git("archive", REF, src).stdout)) as t:
            t.extractall(tmp, filter="data") if hasattr(tarfile, "data_filter") else t.extractall(tmp)
        pkg = "./cmd" if os.path.exists("cmd/docs_flags_test.go") else "."
        p = subprocess.run(["go", "test", "-count=1", "-v", "-run", "^%s$" % TEST, pkg], capture_output=True, text=True,
                           env=dict(os.environ, SHINT_DOCS_SRC=os.path.join(tmp, src)))
    if p.returncode != 0 or "--- PASS: " + TEST not in p.stdout:   # a skip or no such test is not a pass
        print((p.stdout + p.stderr).replace("docs/src/", src + "/")[-3000:])
        print("docs-flags: document it in %s on docs first (a pull request from dev/docs/<topic>), then run this again" % src, file=sys.stderr)
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
