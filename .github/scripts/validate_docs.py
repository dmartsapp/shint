#!/usr/bin/env python3
"""Validate shint's docs against the real binary: commands, subcommands, flags, shorthands,
defaults in flag tables, and pasted --help output. Usage: validate_docs.py <shint> <repo> [extra.md ...]

Draft for #154 (v4.7.0): run by hand for v4.6.0's docs validation on 2026-12-22 (cd00838); not yet in
make check, and its known false positives are listed on the issue."""
import re, shlex, subprocess, sys, os, glob

SHINT, REPO = sys.argv[1], sys.argv[2]
EXTRA = sys.argv[3:]

def run_help(path):
    p = subprocess.run([SHINT] + path + ["--help"], capture_output=True, text=True)
    return p.stdout + p.stderr

def section(h, heading):
    i = h.find("\n" + heading + "\n")
    if i < 0:
        return ""
    rest = h[i + len(heading) + 2:]
    j = rest.find("\n\n")
    return rest[:j] if j >= 0 else rest

FLAG = re.compile(r"^\s+(?:-(\w), )?--([a-z0-9-]+)(?: (\w+))?\s+(.*?)\s*$")
def flags_of(text):
    out = {}
    for line in text.splitlines():
        m = FLAG.match(line)
        if m:
            d = re.search(r"\(default (.*?)\)\s*$", m.group(4))
            out[m.group(2)] = {"short": m.group(1), "type": m.group(3), "default": d.group(1) if d else None}
    return out

tree = {}
def walk(path):
    h = run_help(path)
    tree[tuple(path)] = {"help": h, "flags": {**flags_of(section(h, "Flags:")), **flags_of(section(h, "Global Flags:"))},
                         "subs": [m.group(1) for m in re.finditer(r"(?m)^  ([a-z0-9-]+)\s", section(h, "Available Commands:"))]}
    for s in tree[tuple(path)]["subs"]:
        if s != "help" or path:
            walk(path + [s])
walk([])
root = tree[()]
GLOBAL = root["flags"]

problems = []
def report(where, msg):
    problems.append("%s: %s" % (where, msg))

files = sorted(glob.glob(os.path.join(REPO, "docs/src/*.md"))) + [os.path.join(REPO, f) for f in ("readme.md", "LIMITATIONS.md", "SECURITY.md")] + EXTRA
INV = re.compile(r"(?:^|[\s`$(]|docker run [^`\n]*?shint:[\w.{}-]+\s)shint\s+([a-z][\w-]*)([^\n`]*)")
STOP = re.compile(r"\s(?:\||&&|\|\||;|>|2>|<|#)\s?|\)$|\)\s")

def check_invocation(where, cmd, rest):
    if cmd not in root["subs"] and cmd not in ("help", "completion"):
        if cmd in ("is", "was", "and", "the", "has", "does", "itself", "runs", "can", "will", "on", "to", "in", "a", "or", "binary", "for", "with", "needs", "never", "only", "prints", "itself"):
            return
        report(where, "unknown command `shint %s`" % cmd); return
    m = STOP.search(rest)
    if m:
        rest = rest[:m.start()]
    try:
        toks = shlex.split(rest, posix=True)
    except ValueError:
        toks = rest.split()
    path = [cmd]
    while toks and tuple(path) in tree and toks[0] in tree[tuple(path)]["subs"]:
        path.append(toks.pop(0))
    node = tree.get(tuple(path))
    if not node:
        return
    if node["subs"] and toks and not toks[0].startswith("-") and not toks[0].startswith("<") and not toks[0].startswith("[") and toks[0] not in ("...",):
        report(where, "`shint %s %s`: %s is not a subcommand of %s (has: %s)" % (" ".join(path), toks[0], toks[0], " ".join(path), ", ".join(node["subs"])))
    known = dict(node["flags"]); known.update({"help": {"short": "h"}, "version": {"short": "v"}})
    shorts = {v.get("short") for v in known.values() if v.get("short")}
    for t in toks:
        if t == "--":
            break
        if t.startswith("--"):
            name = t[2:].split("=", 1)[0].rstrip(",.;:)]")
            if name and re.match(r"^[a-z0-9-]+$", name) and name not in known:
                report(where, "`shint %s ... --%s`: no such flag" % (" ".join(path), name))
        elif re.match(r"^-[A-Za-z0-9]+$", t):
            for ch in t[1:]:
                if ch not in shorts:
                    report(where, "`shint %s ... %s`: no such shorthand -%s" % (" ".join(path), t, ch))

for f in files:
    rel = os.path.relpath(f, REPO) if not f.startswith("wiki:") else f
    text = open(f).read() if os.path.exists(f) else ""
    page = os.path.splitext(os.path.basename(f))[0]
    fence = None
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith("```"):
            fence = None if fence is not None else s[3:]
            continue
        if fence is not None:
            if fence in ("text", "plain", "console", "json"):
                continue                   # output, not a command
            for m in INV.finditer(line):
                check_invocation("%s:%d" % (rel, n), m.group(1), m.group(2))
        else:
            for code in re.findall(r"`([^`]+)`", line):     # inline code only, never prose
                for m in re.finditer(r"(?:^|[\s$(])shint\s+([a-z][\w-]*)(.*)", code):
                    check_invocation("%s:%d" % (rel, n), m.group(1), m.group(2))
    # flag tables: | `--flag X` | `default` | ...
    for n, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^\| `--([a-z0-9-]+)[^`]*` \| `([^`]*)` \|", line)
        if not m:
            continue
        name, doc_default = m.group(1), m.group(2)
        cands = [node["flags"][name] for p, node in tree.items() if name in node["flags"] and (not p or p[0] == page or page == "usage")] \
            or [node["flags"][name] for p, node in tree.items() if name in node["flags"]]
        if not cands:
            report("%s:%d" % (rel, n), "table row for --%s: no command on this page has it" % name); continue
        real = {c["default"] for c in cands}
        dd = doc_default.strip('"')
        if not any((r or "") .strip('"') == dd or (r is None and dd in ("", "-", "off", "false", "none", "0")) for r in real):
            report("%s:%d" % (rel, n), "table says --%s default `%s`, --help says %s" % (name, doc_default, sorted(str(r) for r in real)))

# pasted help: a text block starting with the line of a command's --help
helps = {p: node["help"] for p, node in tree.items()}
for f in files:
    if not os.path.exists(f):
        continue
    rel = os.path.relpath(f, REPO)
    for m in re.finditer(r"```(?:text|plain)?\n(.*?)```", open(f).read(), re.S):
        block = m.group(1)
        u = re.search(r"(?m)^Usage:\n  shint ?([a-z0-9 -]*?)(?: \[|$)", block)
        if not u:
            continue
        path = tuple(w for w in u.group(1).split() if not w.startswith("["))
        real = helps.get(path)
        if real is None:
            report(rel, "pasted help for `shint %s`: no such command" % " ".join(path)); continue
        for fl in flags_of(block):
            if fl not in tree[path]["flags"] and fl not in ("help", "version"):
                report(rel, "pasted help for `shint %s` lists --%s, which it no longer has" % (" ".join(path), fl))
        for fl, v in tree[path]["flags"].items():
            if ("--" + fl) not in block and "Flags:" in block:
                report(rel, "pasted help for `shint %s` lacks --%s" % (" ".join(path), fl))
            b = flags_of(block).get(fl)
            if b and b["default"] != v["default"]:
                report(rel, "pasted help for `shint %s`: --%s default %s, real %s" % (" ".join(path), fl, b["default"], v["default"]))

print("commands checked: %d" % len(tree))
for p in sorted(set(problems)):
    print(p)
print("problems: %d" % len(set(problems)))
