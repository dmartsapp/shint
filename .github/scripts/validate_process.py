#!/usr/bin/env python3
"""Check the process docs against the repository: make targets, paths, env vars, script options,
workflow jobs and environments. Usage: validate_process.py <repo> [extra.md ...]

Draft for #154 (v4.7.0): run by hand for v4.6.0's docs validation on 2026-12-22 (cd00838); not yet in
make check, and its known false positives are listed on the issue."""
import glob, os, re, subprocess, sys

REPO = sys.argv[1]
files = sorted(glob.glob(os.path.join(REPO, "docs/src/*.md"))) + [os.path.join(REPO, f) for f in (
    "readme.md", "LIMITATIONS.md", "SECURITY.md", "ROADMAP.md", "CONTRIBUTING.md", "branch_readme.md",
    "docs/assets/os/README.md", "test/platforms/README.md")] + sys.argv[2:]
files = [f for f in files if os.path.exists(f)]

def read(p):
    with open(os.path.join(REPO, p)) as f:
        return f.read()

makefile = read("Makefile")
targets = set(re.findall(r"(?m)^([a-zA-Z0-9_-]+):", makefile))
tracked = set(subprocess.run(["git", "-C", REPO, "ls-files"], capture_output=True, text=True).stdout.split())
dirs = {os.path.dirname(p) for p in tracked}
while True:
    more = {os.path.dirname(d) for d in dirs} - dirs
    if not more:
        break
    dirs |= more
corpus = makefile + "".join(read(p) for p in tracked if p.startswith((".github/", "test/", "docs/build.py", ".githooks/")) and
                             os.path.isfile(os.path.join(REPO, p)) and not p.endswith((".png", ".svg", ".gif", ".zip", ".ico")))
workflows = {p: read(p) for p in tracked if p.startswith(".github/workflows/")}
jobs = set()
for w in workflows.values():
    m = re.search(r"(?ms)^jobs:\n(.*)", w)
    if m:
        jobs |= set(re.findall(r"(?m)^  ([a-zA-Z0-9_-]+):\s*$", m.group(1)))
envs = set(re.findall(r"(?m)^\s+environment:\s*\n?\s*(?:name:\s*)?([a-z0-9_-]+)", "".join(workflows.values())))
envs |= set(re.findall(r"environment:\s*([a-z0-9_-]+)", "".join(workflows.values())))

problems = []
def bad(where, msg):
    problems.append("%s: %s" % (where, msg))

PATH = re.compile(r"`((?:\.github|\.githooks|docs|test|lib|cmd|internal|releases|\.profiling)/[A-Za-z0-9_./*{}<>-]+|[A-Za-z0-9_-]+\.(?:go|py|sh|yaml|yml|md|txt|json|tape))`")
for f in files:
    rel = os.path.relpath(f, REPO) if f.startswith(REPO) else os.path.basename(f)
    with open(f) as fh:
        lines = fh.read().splitlines()
    for n, line in enumerate(lines, 1):
        where = "%s:%d" % (rel, n)
        for t in re.findall(r"\bmake ([a-z][a-z0-9-]+)", line):
            if t not in targets and t not in ("a", "an", "the", "it", "sure", "them", "one", "that", "this", "its", "your", "every", "and", "no", "any", "use", "release-start"[:0]):
                bad(where, "make %s: no such target" % t)
        for p in PATH.findall(line):
            p = p.rstrip(".")
            if any(c in p for c in "*{}<>") or p.endswith("/"):
                continue
            if "/" not in p:
                if not any(os.path.basename(t) == p for t in tracked) and p not in ("CHANGELOG.md",):
                    bad(where, "file %s: not in the repository" % p)
                continue
            if p not in tracked and p not in dirs:
                bad(where, "path %s: not in the repository" % p)
        for v in re.findall(r"`([A-Z][A-Z0-9_]{3,})=", line) + re.findall(r"\b((?:RELEASE|SHINT|SKIP|NO|DRY|ASSURANCE)_[A-Z0-9_]+)\b", line):
            if v not in corpus:
                bad(where, "variable %s: used nowhere in the Makefile, scripts or workflows" % v)
        for script, opts in re.findall(r"([a-z_-]+\.(?:py|sh))((?: [a-z]+)?(?: --[a-z0-9-]+(?:[ =][^ `]+)?)+)", line):
            src = [t for t in tracked if os.path.basename(t) == script]
            if not src:
                continue
            body = read(src[0])
            for o in re.findall(r"--[a-z0-9-]+", opts):
                if o not in body:
                    bad(where, "%s %s: the script has no such option" % (script, o))
        for j in re.findall(r"`([a-z][a-z0-9-]+)` job", line) + re.findall(r"job `([a-z][a-z0-9-]+)`", line):
            if j not in jobs:
                bad(where, "job %s: in no workflow" % j)
        for e in re.findall(r"environment `([a-z0-9_-]+)`", line):
            if e not in envs:
                bad(where, "environment %s: in no workflow" % e)

print("targets %d, jobs %d, environments %s" % (len(targets), len(jobs), sorted(envs)))
for p in sorted(set(problems)):
    print(p)
print("problems: %d" % len(set(problems)))
