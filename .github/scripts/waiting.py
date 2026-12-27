#!/usr/bin/env python3
"""What is waiting for me: the first part of the daily Slack message (vulncheck-daily.py).

    GH_REPO=dmartsapp/shint python3 .github/scripts/waiting.py     prints it, changes nothing

  * open pull requests, and whether each waits for its checks, my approval or the merge;
  * release runs waiting at a gate, and runs left waiting by a pull request since closed;
  * changes merged into a release line and not released yet;
  * workflows whose latest run on main failed, GitHub's own Pages build included;
  * branches already merged and not deleted;
  * actions behind their newest version, once that is COOLDOWN_DAYS old, on main, docs and
    every release line.

It only reads. A part that could not be read says so; it never fails the check.
Standard library only, like the other scripts here.
"""

import calendar
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LINE_RE = re.compile(r"^release/v(\d+)\.(\d+)$")
USES_RE = re.compile(r"uses:\s*([\w.-]+/[\w.-]+)(?:/[\w./-]+)?@[0-9a-f]{40}\s*#\s*v(\d+(?:\.\d+)*)")
FAILED = ("failure", "timed_out", "startup_failure", "cancelled", "action_required")
COOLDOWN_DAYS = 14
SELF = "Daily vulnerability check"


def run(cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("%s: exit %d: %s" % (" ".join(cmd[:3]), p.returncode, (p.stderr or p.stdout).strip()[-200:]))
    return p.stdout


def gh(*args):
    return json.loads(run(["gh"] + list(args)) or "[]")


def key(version):
    return tuple(int(x) for x in version.split("."))


def plain(text):
    """Somebody else's text (a title, a branch): no Markdown links or code in it."""
    return re.sub(r"[\[\]`]", "", text)


def seconds(stamp):
    return calendar.timegm(time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ"))


def age(stamp, now):
    hours = int((now - seconds(stamp)) // 3600)
    n, unit = (hours, "hour") if hours < 48 else (hours // 24, "day")
    return "less than an hour" if hours < 1 else "%d %s%s" % (n, unit, "" if n == 1 else "s")


def branches():
    return [r.split("/", 1)[1] for r in run(["git", "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/"]).split()
            if "/" in r and not r.endswith("/HEAD")]


def lines():
    return sorted((b for b in branches() if LINE_RE.match(b)), key=lambda b: key(b[len("release/v"):]))


def pull_state(runs):
    """What a pull request waits for, from its runs, newest first."""
    latest = {}
    for r in runs:
        latest.setdefault(r["workflowName"], r)
    states = [(r["status"], r["conclusion"]) for r in latest.values()]
    if any(c in FAILED for _, c in states):
        return "its checks failed"
    if any(s == "waiting" for s, _ in states):
        return "*waits for your approval*"
    if any(s != "completed" for s, _ in states):
        return "its checks are running"
    return "*approved, ready to merge*" if states else "no checks have run"


def pulls_and_runs(now):
    # The runs first: a pull request opened in between is then never taken for a closed one.
    waiting = gh("run", "list", "--status", "waiting", "--limit", "100", "--json", "url,workflowName,headBranch,headSha,event,createdAt")
    pulls = gh("pr", "list", "--state", "open", "--limit", "200", "--json", "number,title,url,createdAt,isDraft,baseRefName,headRefOid")
    out = []
    for r in waiting:
        if r["event"] != "pull_request":
            out.append("*%s is waiting at its gate*: [%s](%s), for %s" % (plain(r["headBranch"]), r["workflowName"], r["url"], age(r["createdAt"], now)))
    for p in pulls:
        if p["isDraft"]:
            state = "a draft"
        else:
            state = pull_state(gh("run", "list", "--commit", p["headRefOid"], "--event", "pull_request", "--json", "workflowName,status,conclusion"))
        out.append("[#%d](%s) into `%s`: %s, open for %s - %s" % (p["number"], p["url"], p["baseRefName"], state, age(p["createdAt"], now), plain(p["title"])))
    heads = {p["headRefOid"] for p in pulls}
    for r in waiting:
        if r["event"] == "pull_request" and r["headSha"] not in heads:
            out.append("a run still waits for a pull request that is closed or has newer commits: [cancel it](%s) (`%s`)" % (r["url"], plain(r["headBranch"])))
    return out


def unreleased(now):
    tags = [t for t in run(["git", "tag", "-l", "v*"]).split() if re.match(r"^v\d+\.\d+\.\d+$", t)]
    out = []
    for line in lines():
        mine = [t for t in tags if t.startswith(line[len("release/"):] + ".")]
        if not mine:
            continue    # in development: nothing of it is released yet
        last = max(mine, key=lambda t: key(t[1:]))
        n = len(run(["git", "rev-list", "--first-parent", "%s..origin/%s" % (last, line)]).split())
        if n:
            out.append("`%s` has %d change%s not released since %s" % (line, n, "" if n == 1 else "s", last))
    return out


def failing(now):
    active = {w["name"] for w in gh("workflow", "list", "--json", "name")} - {SELF}
    latest = {}
    for r in gh("run", "list", "--branch", "main", "--status", "completed", "--limit", "100", "--json", "workflowName,conclusion,url,createdAt"):
        latest.setdefault(r["workflowName"], r)
    return ["*%s failed on main*: [the run](%s), %s ago" % (n, r["url"], age(r["createdAt"], now))
            for n, r in sorted(latest.items()) if n in active and r["conclusion"] in FAILED[:3]]


def merged(now):
    every = branches()
    keep = [b for b in every if b in ("main", "docs") or LINE_RE.match(b)]
    done = []
    for b in every:
        if b in keep:
            continue
        for k in keep:
            if subprocess.run(["git", "merge-base", "--is-ancestor", "origin/" + b, "origin/" + k], cwd=ROOT, capture_output=True).returncode == 0:
                done.append(b)
                break
    return ["merged, can be deleted: " + ", ".join("`%s`" % plain(b) for b in done)] if done else []


def actions(now):
    used = {}    # action -> version -> [branches]
    for b in ["main", "docs"] + lines():
        if b not in branches():
            continue
        text = run(["git", "grep", "-hE", "uses:", "origin/" + b, "--", ".github/workflows"])
        for name, version in set(USES_RE.findall(text)):
            used.setdefault(name, {}).setdefault(version, []).append(b)
    out, unread = [], []
    for name in sorted(used):
        try:
            rel = gh("api", "repos/%s/releases/latest" % name)
            newest = re.match(r"^v?(\d+(?:\.\d+)*)$", rel["tag_name"]).group(1)
            old = now - seconds(rel["published_at"]) >= COOLDOWN_DAYS * 86400
        except (RuntimeError, KeyError, AttributeError, ValueError):
            unread.append(name)
            continue
        behind = {v: bs for v, bs in used[name].items() if key(v) < key(newest)}
        if behind and old:
            out.append("`%s` v%s is out: %s" % (name, newest, "; ".join("v%s on %s" % (v, ", ".join(sorted(bs))) for v, bs in sorted(behind.items()))))
    if unread:
        out.append("no newest version found for " + ", ".join("`%s`" % n for n in unread))
    return out


PARTS = [("pull requests and runs", pulls_and_runs), ("unreleased changes", unreleased), ("main's runs", failing),
         ("merged branches", merged), ("action versions", actions)]


def report(now=None):
    """Everything waiting, one line of Markdown each; [] when nothing is."""
    now = now or time.time()
    try:
        run(["git", "fetch", "--quiet", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*", "--tags"])
    except RuntimeError as e:
        return ["the branches could not be read: %s" % str(e).replace("\n", " ")]
    out = []
    for name, part in PARTS:
        try:
            out += part(now)
        except (RuntimeError, ValueError, KeyError, TypeError) as e:
            out.append("%s could not be read: %s" % (name, str(e).replace("\n", " ")[-200:]))
    return out


def markdown(items):
    if not items:
        return "Nothing is waiting for you.\n"
    return "### Waiting for you\n\n" + "\n".join("- " + i for i in items) + "\n"


if __name__ == "__main__":
    print(markdown(report()))
    sys.exit(0)
