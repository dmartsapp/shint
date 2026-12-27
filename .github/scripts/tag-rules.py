#!/usr/bin/env python3
"""Which tags this repository uses, and where each may sit (#171). One set of rules for the
pre-push hook (make release) and the workflows that check their own trigger.

  vX.Y.Z-rc.N           the stamped release commit on release/vX.Y: main.go's Version is
                        X.Y.Z and CHANGELOG.md's newest section is `## vX.Y.Z - <date>`
  vX.Y.Z                the commit of vX.Y.Z's newest rc - the one Gate 1 published
  dev-vX.Y.Z-<label>    a commit in a dev/vX.Y.Z/* branch
  docs-vX.Y.Z[-revN]    a commit in docs/vX.Y

Anything else is not a tag this repository uses. A tag sits on a commit, not a branch, so
"in a branch" means the branch's tip reaches the commit.

    python3 .github/scripts/tag-rules.py check <tag> [<commit>]   one tag, against the
                                                                 branches and tags here
    python3 .github/scripts/tag-rules.py pre-push                 git's pre-push lines on
                                                                 stdin; a tag that does not
                                                                 fit stops the push

Both read what this clone has - its branches, origin's (refs/remotes/origin/*) and the
refs being pushed - so a workflow fetches every branch and tag first. Standard library only.
"""
import re
import subprocess
import sys

RC = re.compile(r"^v(\d+)\.(\d+)\.(\d+)-rc\.([1-9]\d*)$")
FINAL = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
DEV = re.compile(r"^dev-v(\d+)\.(\d+)\.(\d+)-([a-z0-9][a-z0-9._-]*)$")
DOCS = re.compile(r"^docs-v(\d+)\.(\d+)\.(\d+)(-rev[1-9]\d*)?$")
ZEROS = re.compile(r"^0+$")


def git(*args, check=True):
    r = subprocess.run(["git"] + list(args), capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), (r.stderr or r.stdout).strip()))
    return r.stdout.strip() if r.returncode == 0 else None


class Repo:
    """What the rules ask about, answered by git in this clone. `pushing` is {ref: commit}
    for the refs a push is about to update: they count as if they were already there."""

    def __init__(self, pushing=None):
        self.pushing = pushing or {}

    def branches(self, pattern):
        """{name: tip} for every branch here or on origin whose name matches the regex."""
        found = {}
        for line in (git("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/remotes/origin", check=False) or "").splitlines():
            ref, sha = line.split()
            name = ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ref[len("refs/remotes/origin/"):]
            if re.match(pattern, name):
                found.setdefault(name, set()).add(sha)
        for ref, sha in self.pushing.items():
            if ref.startswith("refs/heads/") and re.match(pattern, ref[len("refs/heads/"):]):
                found.setdefault(ref[len("refs/heads/"):], set()).add(sha)
        return found

    def reaches(self, tip, commit):
        return subprocess.run(["git", "merge-base", "--is-ancestor", commit, tip], capture_output=True).returncode == 0

    def show(self, commit, path):
        return git("show", "%s:%s" % (commit, path), check=False)

    def tags(self, pattern):
        """{tag: commit} for the tags here, and those being pushed, matching the regex."""
        found = {}
        for line in (git("for-each-ref", "--format=%(refname:short) %(*objectname) %(objectname)", "refs/tags", check=False) or "").splitlines():
            parts = line.split()
            if parts and re.match(pattern, parts[0]):
                found[parts[0]] = parts[1] if len(parts) == 3 else parts[-1]
        for ref, sha in self.pushing.items():
            if ref.startswith("refs/tags/") and re.match(pattern, ref[len("refs/tags/"):]):
                found[ref[len("refs/tags/"):]] = sha
        return found


def in_branch(repo, pattern, commit):
    return any(repo.reaches(tip, commit) for tips in repo.branches(pattern).values() for tip in tips)


def problems(tag, commit, repo):
    """Why tag may not sit on commit; empty when it may."""
    m = RC.match(tag)
    if m:
        x, y, z = m.group(1), m.group(2), m.group(3)
        version, line = "%s.%s.%s" % (x, y, z), "release/v%s.%s" % (x, y)
        found = []
        if not in_branch(repo, r"^%s$" % re.escape(line), commit):
            found.append("%s goes on a commit of %s, and %s is not in it" % (tag, line, commit[:12]))
        main_go = repo.show(commit, "main.go") or ""
        v = re.search(r'^\s*Version\s+string\s*=\s*"([^"]*)"', main_go, re.M)
        if not v or v.group(1) != version:
            found.append("%s goes on the stamped release commit, but main.go's Version there is %r, not %r (make release stamps it)"
                         % (tag, v.group(1) if v else None, version))
        newest = re.search(r"^## v\d.*$", repo.show(commit, "CHANGELOG.md") or "", re.M)
        if not newest or not re.match(r"^## v%s - \d{4}-\d{2}-\d{2}$" % re.escape(version), newest.group(0)):
            found.append("%s goes on the stamped release commit, but CHANGELOG.md's newest section there is %r, not '## v%s - <date>'"
                         % (tag, newest.group(0) if newest else None, version))
        return found
    m = FINAL.match(tag)
    if m:
        rcs = repo.tags(r"^%s-rc\.[1-9]\d*$" % re.escape(tag))
        if not rcs:
            return ["%s goes on the commit of its approved rc, and there is no %s-rc.N" % (tag, tag)]
        newest = max(rcs, key=lambda t: int(t.rsplit(".", 1)[1]))
        if rcs[newest] != commit:
            return ["%s goes on the commit of its newest rc, %s (%s), not on %s" % (tag, newest, rcs[newest][:12], commit[:12])]
        return []
    m = DEV.match(tag)
    if m:
        version = "%s.%s.%s" % m.group(1, 2, 3)
        if not in_branch(repo, r"^dev/v%s/[^/]+$" % re.escape(version), commit):
            return ["%s goes on a commit of a dev/v%s/<topic> branch, and %s is in none" % (tag, version, commit[:12])]
        return []
    m = DOCS.match(tag)
    if m:
        line = "docs/v%s.%s" % m.group(1, 2)
        if not in_branch(repo, r"^%s$" % re.escape(line), commit):
            return ["%s goes on a commit of %s, and %s is not in it" % (tag, line, commit[:12])]
        return []
    return ["%s is not a tag this repository uses: vX.Y.Z-rc.N, vX.Y.Z, dev-vX.Y.Z-<label> or docs-vX.Y.Z[-revN]" % tag]


def pre_push(lines, repo_class=Repo):
    """The pre-push hook's part: (exit status, messages)."""
    pushes = [l.split() for l in lines if len(l.split()) == 4]
    pushing = {remote: local for _, local, remote, _ in pushes if not ZEROS.match(local)}
    repo = repo_class(pushing)
    out, status = [], 0
    for _, local, remote, _ in pushes:
        if not remote.startswith("refs/tags/"):
            continue
        tag = remote[len("refs/tags/"):]
        if ZEROS.match(local):
            out.append("pre-push: deleting the tag %s - a v* tag the Go proxy has seen stays known to it" % tag)
            continue
        commit = git("rev-parse", local + "^{commit}")
        for p in problems(tag, commit, repo):
            out.append("pre-push: refused: " + p)
            status = 1
    return status, out


def main(argv):
    if argv[:1] == ["check"] and len(argv) in (2, 3):
        commit = git("rev-parse", (argv[2] if len(argv) == 3 else argv[1]) + "^{commit}")
        found = problems(argv[1], commit, Repo())
        for p in found:
            print("error: " + p)
        if not found:
            print("%s fits on %s" % (argv[1], commit[:12]))
        return 1 if found else 0
    if argv == ["pre-push"]:
        status, out = pre_push(sys.stdin.read().splitlines())
        for line in out:
            print(line, file=sys.stderr)
        return status
    print("usage: tag-rules.py check <tag> [<commit>] | tag-rules.py pre-push", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
