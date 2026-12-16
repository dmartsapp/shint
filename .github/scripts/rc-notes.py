#!/usr/bin/env python3
"""What's new in a release candidate, and in its release so far, by candidate:

    python3 .github/scripts/rc-notes.py vX.Y.Z-rc.N [--changelog CHANGELOG.md] [--repo-url URL]

Printed as markdown for the rc's release page, in place of the release's "What's new"
(owner's rule, 2026-12-16: every rc says what it brings and what the release has in all,
which change came in which rc):

  * What's new in rc.N - the changelog entries of vX.Y.Z that the rc before it did not
    have, the ones whose text changed since (updated), and the ones it had that are gone;
    with --repo-url, a link to the code changes since that rc.
  * Everything in vX.Y.Z so far, by release candidate - every entry of the release, under
    the rc it first came in (newest rc first, each in the changelog's order), marked when
    a later rc changed it.

The changelog of this rc is the file (the commit being built); every earlier rc's is the
one on its tag (git show vX.Y.Z-rc.K:CHANGELOG.md) - every rc tag that was pushed, so a
rejected rc counts too: its changes were in it. An entry is one top-level "- " item of the
"## vX.Y.Z" section. It is the same entry in the next rc when it links the same issue, or
has the same bold title, or the same text - so rewording one is an update, not a new entry
and a dropped one. For rc.1 there is nothing earlier: it prints the section once, as new.
Prints nothing when this rc's changelog has no section for vX.Y.Z (the caller falls back).
Standard library only.
"""
import argparse
import re
import subprocess
import sys

RC = re.compile(r"^(v\d+\.\d+\.\d+)-rc\.(\d+)$")
ISSUE = re.compile(r"/issues/(\d+)")
TITLE = re.compile(r"\*\*(.+?)\*\*")


def section(text, tag):
    """The lines under "## <tag> - ..." up to the next "## v" heading, blank ends trimmed;
    None when there is no such heading (as changelog-section.sh reads it)."""
    out, on = [], False
    for line in text.splitlines():
        if re.match(r"^## v\d", line):
            if on:
                break
            on = line.split(" - ", 1)[0] == "## " + tag
            continue
        if on:
            out.append(line)
    if not on and not out:
        return None
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    return out


def entries(lines):
    """The top-level "- " items of a section, each with the lines that continue it
    (indented or wrapped); anything before the first item is not an entry."""
    found = []
    for line in lines or []:
        if line.startswith("- "):
            found.append([line])
        elif found and line.strip():
            found[-1].append(line)
    return ["\n".join(e) for e in found]


def ids(entry):
    """What identifies an entry across rcs: its first linked issue, its bold title, its text."""
    issue = ISSUE.search(entry)
    title = TITLE.search(entry)
    return (issue.group(1) if issue else None, title.group(1).strip() if title else None, " ".join(entry.split()))


def same(a, b):
    ia, ib = ids(a), ids(b)
    return any(x is not None and x == y for x, y in zip(ia, ib))


def lineage(rcs):
    """rcs: [(name, [entries])] oldest first. Returns, for the last rc, its entries as
    (entry, first rc, [rcs that changed it]), and what it dropped since the one before."""
    items = []  # [entry text, first rc, updated in]
    for name, current in rcs:
        nxt, left = [], list(items)
        for entry in current:
            match = next((it for it in left if same(entry, it[0])), None)
            if match is None:
                nxt.append([entry, name, []])
                continue
            left.remove(match)
            changed = " ".join(entry.split()) != " ".join(match[0].split())
            nxt.append([entry, match[1], match[2] + ([name] if changed else [])])
        dropped = [it[0] for it in left]
        items = nxt
    return items, (dropped if rcs else [])


def short(rc):
    return "rc." + RC.match(rc).group(2)


def title_of(entry):
    t = TITLE.search(entry)
    return t.group(1).strip() if t else " ".join(entry[2:].split())[:80]


def render(rc, rcs, repo_url=None):
    tag = RC.match(rc).group(1)
    items, dropped = lineage(rcs)
    out = []
    if len(rcs) == 1:
        out += ["### What's new in %s" % rc, "", "%s is the first release candidate of %s: everything in it is new." % (short(rc), tag), ""]
        out += [it[0] for it in items]
        return "\n".join(out) + "\n"
    before = rcs[-2][0]
    new = [it for it in items if it[1] == rc]
    updated = [it for it in items if it[1] != rc and rc in it[2]]
    out += ["### What's new in %s" % rc, "", "Since %s:" % before, ""]
    if new:
        out += [it[0] for it in new] + [""]
    else:
        out += ["- No new changes to the release." if not updated and not dropped else "- No new entries.", ""]
    if updated:
        out += ["Updated since %s:" % short(before), ""] + [it[0] for it in updated] + [""]
    if dropped:
        out += ["No longer in the release since %s: %s." % (short(before), "; ".join("**%s**" % title_of(d) for d in dropped)), ""]
    if repo_url:
        out += ["The code changes since %s: %s/compare/%s...%s" % (short(before), repo_url.rstrip("/"), before, rc), ""]
    out += ["### Everything in %s so far, by release candidate" % tag, "",
            "Every change in %s as of %s, under the release candidate that first brought it." % (tag, short(rc)), ""]
    for name, _ in reversed(rcs):
        group = [it for it in items if it[1] == name]
        if not group:
            continue
        out += ["#### %s%s" % (short(name), " (this one)" if name == rc else ""), ""]
        for entry, _, changed_in in group:
            note = " *(updated in %s)*" % ", ".join(short(c) for c in changed_in) if changed_in else ""
            out.append(entry + note)
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def git_show(ref, path):
    r = subprocess.run(["git", "show", "%s:%s" % (ref, path)], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def earlier_rcs(tag, n):
    names = subprocess.run(["git", "tag", "-l", tag + "-rc.*"], capture_output=True, text=True, check=True).stdout.split()
    found = sorted((int(m.group(2)), name) for name in names for m in [RC.match(name)] if m and m.group(1) == tag)
    return [name for k, name in found if k < n]


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("rc", help="the release candidate, vX.Y.Z-rc.N")
    p.add_argument("--changelog", default="CHANGELOG.md")
    p.add_argument("--repo-url", help="https://github.com/<owner>/<repo>, for the compare link")
    a = p.parse_args(argv)
    m = RC.match(a.rc)
    if not m:
        print("rc-notes: %r is not vX.Y.Z-rc.N" % a.rc, file=sys.stderr)
        return 2
    tag, n = m.group(1), int(m.group(2))
    with open(a.changelog, encoding="utf-8") as f:
        mine = section(f.read(), tag)
    if mine is None:
        return 0
    rcs = [(name, entries(section(git_show(name, "CHANGELOG.md"), tag))) for name in earlier_rcs(tag, n)]
    rcs.append((a.rc, entries(mine)))
    sys.stdout.write(render(a.rc, rcs, a.repo_url))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
