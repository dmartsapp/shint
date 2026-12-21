#!/usr/bin/env python3
"""Build the shint documentation site.

    python3 docs/build.py            # render docs/src/*.md (+ ../CHANGELOG.md) -> docs/*.html
    python3 docs/build.py --check    # build in memory; fail if committed pages are stale or a link is broken
                                     # (links between pages, AND published-site URLs in readme.md,
                                     # ROADMAP.md, LIMITATIONS.md, SECURITY.md, CHANGELOG.md and the
                                     # page sources - see check_site_urls)

Standard library only, on purpose: the site is plain static files served by
GitHub Pages, and the project has no Node/Ruby/pip toolchain to maintain.
The Markdown dialect is a small, deliberate subset (see docs/src/tech-docs.md):

    ---                       front matter: title, lead, description, section, order, nav
    ## / ### / ####           headings (h2/h3 get anchors and feed the "On this page" list)
    - / 1.                    lists (nesting by indentation)
    | a | b |                 tables
    ```bash / text / json     fenced code, with light syntax colouring
    :::note Title  ...  :::   callouts: note, tip, warning
    :::html ... :::           raw HTML passthrough (diagrams, cards)
    :::performance            the Performance page's charts, from .profiling/ (performance_html)
    :::downloads {{version}}  the Install page's Download tables, from .github/scripts/downloads.py
    **bold** *italic* `code` [link](page.md#anchor)   inline
"""
import html
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent
SRC = DOCS / "src"
ROOT = DOCS.parent
REPO_URL = "https://github.com/dmartsapp/shint"
# Where GitHub Pages publishes this repository. Pages serves the repository root as-is
# (.nojekyll), so a URL under SITE_URL names a file at the same path in the repo.
SITE_URL = "https://shint.dmarts.app"

# The files a release offers for download - the list the release page's own Downloads table is
# made from (.github/scripts/downloads.py) - for the Install page's (downloads_html).
_spec = importlib.util.spec_from_file_location("downloads", ROOT / ".github" / "scripts" / "downloads.py")
downloads = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(downloads)

# Sidebar order. A page's front matter `section` picks its group and `order`
# its position inside it.
SECTIONS = ["Get started", "Commands", "Guides", "Reference", "Technical"]


# --------------------------------------------------------------------------
# Inline Markdown
# --------------------------------------------------------------------------

def slugify(text):
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[`*_]", "", text)
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "section"


def fix_href(url):
    """Sources link to each other as .md (so they also work on GitHub); the site uses .html."""
    if re.match(r"^(https?:|mailto:|#|/)", url):
        return url
    return re.sub(r"\.md(#|$)", r".html\1", url)


def inline(text):
    spans = []

    def stash(m):
        spans.append("<code>" + html.escape(m.group(1), quote=False) + "</code>")
        return "\x00%d\x00" % (len(spans) - 1)

    text = re.sub(r"`([^`]+)`", stash, text)
    text = html.escape(text, quote=False)
    text = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)\)",
        lambda m: '<a href="%s">%s</a>' % (fix_href(m.group(2)), m.group(1)),
        text,
    )
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: spans[int(m.group(1))], text)


# --------------------------------------------------------------------------
# Syntax colouring for code blocks (regex tokenisers; no external deps)
# --------------------------------------------------------------------------

def _tokenise(code, pattern):
    out, pos = [], 0
    for m in pattern.finditer(code):
        out.append(html.escape(code[pos:m.start()], quote=False))
        kind = m.lastgroup
        out.append('<span class="tok-%s">%s</span>' % (kind, html.escape(m.group(), quote=False)))
        pos = m.end()
    out.append(html.escape(code[pos:], quote=False))
    return "".join(out)


_LOG = re.compile(
    r"(?P<ts>^\w{3} \w{3} [ \d]\d \d\d:\d\d:\d\d \w+ \d{4}:)"
    r"|(?P<mod>\[[\w-]+\])"
    r"|(?P<ok>(?<=\] )OK\b)"
    r"|(?P<err>(?<=\] )ERROR\b)"
    r"|(?P<banner>^=+ .* =+$)"
    r"|(?P<key>\b[A-Za-z_][\w.\u00b5]*(?==))",
    re.M,
)
_BASH = re.compile(
    r"(?P<com>(?<![\w$])#.*$)"
    r"|(?P<str>'[^']*'|\"(?:[^\"\\]|\\.)*\")"
    r"|(?P<cmd>^(?:\$ )?[A-Za-z][\w./-]*)"
    r"|(?P<flag>(?<![\w-])--?[A-Za-z][\w-]*)",
    re.M,
)
_JSON = re.compile(
    r"(?P<key>\"(?:[^\"\\]|\\.)*\"(?=\s*:))"
    r"|(?P<str>\"(?:[^\"\\]|\\.)*\")"
    r"|(?P<lit>\b(?:true|false|null)\b)"
    r"|(?P<num>-?\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b)"
)
_YAML = re.compile(
    r"(?P<com>#.*$)"
    r"|(?P<key>^\s*-?\s*[\w.-]+(?=:))"
    r"|(?P<str>\"[^\"]*\"|'[^']*')"
    r"|(?P<lit>\b(?:true|false|null)\b)",
    re.M,
)
_GO = re.compile(
    r"(?P<com>//.*$)"
    r"|(?P<str>\"(?:[^\"\\]|\\.)*\"|`[^`]*`)"
    r"|(?P<kw>\b(?:package|import|func|type|var|const|return|if|else|for|range|struct|interface|go|defer|select|case|switch|chan|map|nil|true|false)\b)",
    re.M,
)
_DOCKER = re.compile(
    r"(?P<com>^\s*#.*$)"
    r"|(?P<kw>^(?:FROM|RUN|COPY|ARG|ENTRYPOINT|CMD|WORKDIR|ENV|USER)\b|\bAS\b)"
    r"|(?P<str>\"[^\"]*\")",
    re.M,
)
_MAKE = re.compile(
    r"(?P<com>#.*$)"
    r"|(?P<kw>^[\w.-]+(?=:))"
    r"|(?P<flag>\$\([^)]*\))",
    re.M,
)
_LANGS = {
    "text": ("Output", _LOG), "bash": ("Shell", _BASH), "sh": ("Shell", _BASH),
    "json": ("JSON", _JSON), "yaml": ("YAML", _YAML), "go": ("Go", _GO),
    "dockerfile": ("Dockerfile", _DOCKER), "makefile": ("Makefile", _MAKE),
    "plain": ("", None), "": ("", None),
}


def render_code(code, lang):
    label, pattern = _LANGS.get(lang, (lang.upper(), None))
    body = _tokenise(code, pattern) if pattern else html.escape(code, quote=False)
    bar = '<div class="codebar"><span class="codelabel">%s</span></div>' % label if label else ""
    return '<div class="codeblock lang-%s">%s<pre><code>%s</code></pre></div>' % (lang or "plain", bar, body)


# --------------------------------------------------------------------------
# Block Markdown
# --------------------------------------------------------------------------

LIST_RE = re.compile(r"^(\s*)([-*]|\d+[.)])\s+(.*)$")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
CALLOUT_TITLES = {"note": "Note", "tip": "Tip", "warning": "Warning"}


def split_row(line):
    """Split a table row on pipes that are not inside `code` or escaped."""
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    cells, cur, in_code, i = [], "", False, 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line) and line[i + 1] == "|":
            cur += "|"
            i += 2
            continue
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
        i += 1
    cells.append(cur.strip())
    return cells


def render_list(lines, i):
    m = LIST_RE.match(lines[i])
    indent, ordered = len(m.group(1)), m.group(2)[0].isdigit()
    tag = "ol" if ordered else "ul"
    out = ["<%s>" % tag]
    while i < len(lines):
        m = LIST_RE.match(lines[i])
        if not m or len(m.group(1)) != indent or m.group(2)[0].isdigit() != ordered:
            break
        text = m.group(3)
        i += 1
        while (i < len(lines) and lines[i].strip() and not LIST_RE.match(lines[i])
               and len(lines[i]) - len(lines[i].lstrip()) > indent):
            text += " " + lines[i].strip()
            i += 1
        item = inline(text)
        if i < len(lines):
            n = LIST_RE.match(lines[i])
            if n and len(n.group(1)) > indent:
                sub, i = render_list(lines, i)
                item += sub
        out.append("<li>%s</li>" % item)
        j = i
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j > i and j < len(lines):
            n = LIST_RE.match(lines[j])
            if n and len(n.group(1)) == indent and n.group(2)[0].isdigit() == ordered:
                i = j
    out.append("</%s>" % tag)
    return "".join(out), i


def render_blocks(lines, headings, used_ids):
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue

        if re.match(r"^\s*<!--.*-->\s*$", line):   # a comment line: make readme's region markers
            i += 1
            continue

        fence = re.match(r"^```(\w*)\s*$", line)
        if fence:
            i += 1
            code = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            out.append(render_code("\n".join(code), fence.group(1)))
            continue

        cont = re.match(r"^:::(\w+)\s*(.*)$", line)
        if cont:
            kind, title = cont.group(1), cont.group(2).strip()
            i += 1
            inner = []
            while i < len(lines) and lines[i].strip() != ":::":
                inner.append(lines[i])
                i += 1
            i += 1
            if kind == "html":
                out.append("\n".join(inner))
            elif kind == "performance":
                out.append(performance_html(performance_data()))
            elif kind == "downloads":
                out.append(downloads_html(title))
            elif kind in CALLOUT_TITLES:
                body = render_blocks(inner, [], used_ids)
                out.append('<div class="callout callout-%s"><p class="callout-title">%s</p>%s</div>'
                           % (kind, html.escape(title or CALLOUT_TITLES[kind], quote=False), body))
            else:
                raise ValueError("unknown container :::%s" % kind)
            continue

        head = re.match(r"^(#{2,4})\s+(.*?)\s*$", line)
        if head:
            level, text = len(head.group(1)), head.group(2)
            slug = base = slugify(text)
            n = 2
            while slug in used_ids:
                slug = "%s-%d" % (base, n)
                n += 1
            used_ids.add(slug)
            headings.append((level, text, slug))
            out.append('<h%d id="%s">%s<a class="anchor" href="#%s" aria-label="Link to this section">#</a></h%d>'
                       % (level, slug, inline(text), slug, level))
            i += 1
            continue

        if re.match(r"^-{3,}\s*$", line):
            out.append("<hr>")
            i += 1
            continue

        if line.lstrip().startswith("|") and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1]):
            header = split_row(line)
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            t = ['<div class="tablewrap"><table><thead><tr>']
            t += ["<th>%s</th>" % inline(c) for c in header]
            t.append("</tr></thead><tbody>")
            for r in rows:
                r = (r + [""] * len(header))[: len(header)]
                t.append("<tr>" + "".join("<td>%s</td>" % inline(c) for c in r) + "</tr>")
            t.append("</tbody></table></div>")
            out.append("".join(t))
            continue

        if line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(re.sub(r"^>\s?", "", lines[i]))
                i += 1
            out.append("<blockquote>%s</blockquote>" % render_blocks(quote, [], used_ids))
            continue

        if LIST_RE.match(line):
            block, i = render_list(lines, i)
            out.append(block)
            continue

        para = [line.strip()]
        i += 1
        while (i < len(lines) and lines[i].strip() and not lines[i].startswith(("```", ":::", ">", "#", "|", "<!--"))
               and not LIST_RE.match(lines[i])):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % inline(" ".join(para)))
    return "\n".join(out)


def parse_page(text):
    meta = {}
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if m:
        for row in m.group(1).splitlines():
            if ":" in row:
                k, v = row.split(":", 1)
                meta[k.strip()] = v.strip()
        text = text[m.end():]
    headings = []
    body = render_blocks(text.splitlines(), headings, set())
    return meta, body, headings


# --------------------------------------------------------------------------
# The Install page's Download tables: every binary and package of the release the docs are for
# --------------------------------------------------------------------------

def downloads_html(version):
    """Every binary and package of release `version`, linked with its .sha256, by system, then the
    four files with the rest - from .github/scripts/downloads.py, as the release page's own table
    is. assets/downloads.js marks the rows for the reader's system; without it nothing is lost."""
    if not re.match(r"^\d+\.\d+\.\d+$", version):
        raise ValueError(":::downloads needs the version, X.Y.Z (write :::downloads {{version}}), not %r" % version)
    base = "%s/releases/download/v%s/" % (REPO_URL, version)
    esc = html.escape

    def group(cls, caption, groups):
        rows = []
        for label, icon, items in groups:
            for i, (os_, arch, arch_label, name) in enumerate(items):
                head = ('<th scope="rowgroup" rowspan="%d"><span class="os">%s<span>%s</span></span></th>'
                        % (len(items), downloads.img("assets/os/%s.svg" % downloads.ICONS[icon]), esc(label)) if i == 0 else "")
                rows.append('<tr data-os="%s" data-arch="%s">%s<td>%s</td><td><a href="%s%s"><code>%s</code></a></td>'
                            '<td><a href="%s%s.sha256" aria-label="SHA-256 of %s">.sha256</a></td></tr>'
                            % (os_, arch, head, esc(arch_label), base, name, name, base, name, name))
        return ('<div class="tablewrap"><table class="downloads-table %s"><caption>%s</caption><thead><tr><th>%s</th>'
                '<th>Architecture</th><th>File</th><th>Checksum</th></tr></thead><tbody>%s</tbody></table></div>'
                % (cls, esc(caption), "System" if cls == "downloads-binaries" else "Package for", "".join(rows)))

    binaries = [(system, items[0][0], [(o, a, label, name) for o, a, label, name in items]) for system, items in downloads.systems()]
    packages = [("%s (.deb)" % downloads.DEB_SYSTEMS, "deb", [("linux", g, label, downloads.deb_name(version, d)) for g, d, _, label in downloads.PACKAGES]),
                ("%s (.rpm)" % downloads.RPM_SYSTEMS, "rpm", [("linux", g, label, downloads.rpm_name(version, r)) for g, _, r, label in downloads.PACKAGES])]
    extras = "".join('<li><a href="%s%s"><code>%s</code></a> - %s</li>' % (base, name, name, esc(what))
                     for name, what in downloads.EXTRAS)
    return ('<div class="downloads" data-version="%s">\n'
            '<p class="downloads-you" hidden></p>\n%s\n%s\n'
            '<p>Everything else of v%s is in four files:</p><ul>%s</ul>\n'
            '</div>\n<script src="assets/downloads.js" defer></script>'
            % (version, group("downloads-binaries", "Binaries of shint v%s" % version, binaries),
               group("downloads-packages", "Linux packages of shint v%s" % version, packages), version, extras))


# --------------------------------------------------------------------------
# The Performance page: make profile's history in .profiling/, drawn by assets/performance.js
# --------------------------------------------------------------------------

PROFILING = ROOT / ".profiling"
_TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


def _version_key(tag):
    m = _TAG_RE.match(tag or "")
    return tuple(int(x) for x in m.groups()) if m else (10 ** 9,)


def performance_data(base=None):
    """Every committed profiling run (.profiling/vX.Y.Z/<time>/summary.json - never dev/, which
    is each person's own), cut down to what the page draws: per scenario the median, minimum and
    maximum of wall time, CPU time and peak memory; the binary's size; the tests' times; and each
    machine's description. Runs are in version order, then in time order. The page opens on
    "default": the Linux machine with the most runs (owner's decision, 2026-12-19: the Linux arm64
    machine measures every release), or the machine with the most runs when no Linux one has any."""
    base = base or PROFILING
    runs, machines, systems = [], {}, {}
    scenarios = []
    for f in sorted(base.glob("v*/*/summary.json")):
        s = json.loads(f.read_text())
        m = s.get("machine", {})
        mid = m.get("id", "?")
        run = {"tag": s.get("tag", f.parent.parent.name), "kind": s.get("kind", ""), "at": s.get("run_at", ""),
               "machine": mid, "power": m.get("power", ""), "load": m.get("load_1m_start"), "size": s.get("binary", {}).get("host_size_bytes"),
               "go_tests": (s.get("go_tests") or {}).get("wall_seconds"), "battery": (s.get("battery") or {}).get("wall_seconds"),
               "s": {}}
        for name, sc in s.get("scenarios", {}).items():
            if name not in [x[0] for x in scenarios]:
                scenarios.append((name, sc.get("what", "")))
            if not sc.get("available"):
                continue
            # A metric the machine does not keep (peak memory on Solaris) is left out.
            run["s"][name] = {k: [round(sc[key][f], 2) for f in ("median", "min", "max")]
                              for k, key in (("w", "wall_ms"), ("c", "cpu_ms"), ("r", "max_rss_mib")) if sc.get(key)}
            if not sc.get("ok", True):
                run["s"][name]["failed"] = True
        runs.append(run)
        systems[mid] = m.get("os", "")
        cpu = m.get("cpu", {})
        machines[mid] = {"label": m.get("label", ""), "model": m.get("model", ""), "cpu": cpu.get("model", ""),
                         "cores": cpu.get("logical_cores"), "physical": cpu.get("physical_cores"),
                         "performance": cpu.get("performance_cores"), "efficiency": cpu.get("efficiency_cores"),
                         "memory": m.get("memory_bytes"), "os": m.get("os_version") or m.get("os", ""),
                         "arch": m.get("arch", ""), "go": m.get("go", "")}
    runs.sort(key=lambda r: (_version_key(r["tag"]), r["at"]))
    counts = {}
    for r in runs:
        counts[r["machine"]] = counts.get(r["machine"], 0) + 1
    order = sorted(counts, key=lambda k: (systems.get(k) != "Linux", -counts[k], k))
    return {"scenarios": scenarios, "machines": machines, "runs": runs, "default": order[0] if order else None}


def performance_html(data):
    """The page's data, and a plain table for readers without JavaScript: wall time per
    scenario for the page's default machine, over its builds."""
    counts = {}
    for r in data["runs"]:
        counts[r["machine"]] = counts.get(r["machine"], 0) + 1
    table = "<p>No profiling runs yet.</p>"
    if counts:
        mid = data.get("default") or sorted(counts, key=lambda k: (-counts[k], k))[0]
        latest = {}
        for r in data["runs"]:
            if r["machine"] == mid:
                latest[r["tag"]] = r
        builds = list(latest.values())
        head = "".join("<th>%s</th>" % html.escape(r["tag"]) for r in builds)
        rows = []
        for name, _ in data["scenarios"]:
            cells = "".join("<td>%s</td>" % (("%.1f" % r["s"][name]["w"][0]) + (" (failed)" if r["s"][name].get("failed") else "")
                                             if name in r["s"] else "n/a") for r in builds)
            rows.append("<tr><td><code>%s</code></td>%s</tr>" % (html.escape(name), cells))
        table = ('<p>Wall time in milliseconds (median), machine <code>%s</code>.</p><div class="tablewrap"><table>'
                 '<thead><tr><th>scenario</th>%s</tr></thead><tbody>%s</tbody></table></div>' % (html.escape(mid), head, "".join(rows)))
    payload = json.dumps(data, separators=(",", ":"), sort_keys=True).replace("</", "<\\/")
    return ('<div class="perf" id="perf"><noscript>%s</noscript></div>\n'
            '<script type="application/json" id="perf-data">%s</script>\n'
            '<script src="assets/performance.js" defer></script>' % (table, payload))


# --------------------------------------------------------------------------
# Page assembly
# --------------------------------------------------------------------------

def read_version():
    m = re.search(r'Version\s+string\s*=\s*"([^"]+)"', (ROOT / "main.go").read_text())
    return m.group(1) if m else "dev"


def read_go_version():
    """The Go release go.mod's `go` line names - the one every workflow builds with
    (go-version-file: go.mod) and the Dockerfile's builder image must match."""
    m = re.search(r"^go\s+(\S+)\s*$", (ROOT / "go.mod").read_text(), re.M)
    return m.group(1) if m else "unknown"


def changelog_page():
    """CHANGELOG.md (repo root, the single source of truth) rendered as a docs page."""
    text = (ROOT / "CHANGELOG.md").read_text()
    text = re.sub(r"^# .*\n", "", text, count=1)
    intro = ("---\ntitle: Changelog\nlead: What changed in every release, newest first.\n"
             "description: Release history for shint.\nsection: Reference\norder: 2\nnav: Changelog\n---\n")
    return intro + text


_TOKEN_RE = re.compile(r"(\\?)\{\{(version|minor|major|go)\}\}")


def fill_tokens(text, version, go=None):
    """The current release in a docs page, from main.go's Version, so an example never goes
    stale and a release edits no page: {{version}} -> 4.2.2, {{minor}} -> 4.2, {{major}} -> 4.
    {{go}} is the Go release shint is built with, from go.mod's go line, so moving Go edits no
    page either. A backslash keeps one literal: \\{{version}} -> {{version}}. Other {{...}} are
    left alone."""
    parts = version.split(".")
    values = {"version": version, "minor": ".".join(parts[:2]), "major": parts[0],
              "go": go if go is not None else read_go_version()}
    return _TOKEN_RE.sub(lambda m: m.group(0)[1:] if m.group(1) else values[m.group(2)], text)


def collect_pages(version=None):
    version = version or read_version()
    pages = []
    for path in sorted(SRC.glob("*.md")):
        pages.append((path.stem, fill_tokens(path.read_text(), version), "docs/src/%s.md" % path.stem))
    if (ROOT / "CHANGELOG.md").exists():
        pages.append(("changelog", changelog_page(), "CHANGELOG.md"))
    out = []
    for slug, text, edit in pages:
        meta, body, headings = parse_page(text)
        meta.setdefault("title", slug)
        out.append({"slug": slug, "meta": meta, "body": body, "headings": headings, "edit": edit})
    return out


LOGO = '<img src="assets/favicon.svg" width="26" height="26" alt="">'


def nav_html(pages, current):
    groups = {s: [] for s in SECTIONS}
    for p in pages:
        groups.setdefault(p["meta"].get("section", "Guides"), []).append(p)
    out = []
    for section in SECTIONS:
        items = sorted(groups.get(section, []), key=lambda p: int(p["meta"].get("order", 99)))
        if not items:
            continue
        out.append('<div class="navgroup"><p class="navtitle">%s</p><ul>' % section)
        for p in items:
            cls = ' class="active" aria-current="page"' if p["slug"] == current else ""
            out.append('<li><a href="%s.html"%s>%s</a></li>' % (p["slug"], cls, html.escape(p["meta"].get("nav", p["meta"]["title"]))))
        out.append("</ul></div>")
    return "".join(out)


def ordered(pages):
    def key(p):
        s = p["meta"].get("section", "Guides")
        return (SECTIONS.index(s) if s in SECTIONS else 99, int(p["meta"].get("order", 99)))
    return sorted(pages, key=key)


def render_page(p, pages, version):
    meta, slug = p["meta"], p["slug"]
    seq = ordered(pages)
    idx = [q["slug"] for q in seq].index(slug)
    prev_p = seq[idx - 1] if idx > 0 else None
    next_p = seq[idx + 1] if idx + 1 < len(seq) else None

    toc = [(l, t, s) for (l, t, s) in p["headings"] if l in (2, 3)]
    toc_html = ""
    if len(toc) >= 3:
        toc_html = '<aside class="toc" aria-label="On this page"><p class="toctitle">On this page</p><ul>%s</ul></aside>' % "".join(
            '<li class="toc%d"><a href="#%s">%s</a></li>' % (l, s, inline(t)) for (l, t, s) in toc)

    pager = ""
    if prev_p or next_p:
        pager = '<nav class="pager" aria-label="Pagination">'
        pager += ('<a class="prev" href="%s.html"><span>Previous</span>%s</a>' % (prev_p["slug"], html.escape(prev_p["meta"]["title"]))) if prev_p else "<span></span>"
        pager += ('<a class="next" href="%s.html"><span>Next</span>%s</a>' % (next_p["slug"], html.escape(next_p["meta"]["title"]))) if next_p else "<span></span>"
        pager += "</nav>"

    lead = '<p class="lead">%s</p>' % inline(meta["lead"]) if meta.get("lead") else ""
    title = meta["title"]
    page_title = "shint" if slug == "index" else "%s · shint" % title
    desc = html.escape(meta.get("description", meta.get("lead", "shint documentation")), quote=True)
    section = meta.get("section", "")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(page_title)}</title>
<meta name="description" content="{desc}">
<meta name="google-site-verification" content="f8HZndbzPlmiY4bsjViQCpBxHRTPAp1wtew-RUsIJws" />
<meta name="color-scheme" content="light dark">
<meta property="og:type" content="website">
<meta property="og:title" content="{html.escape(page_title)}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="https://shint.dmarts.app/docs/assets/social-card.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="assets/favicon.ico" sizes="32x32">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">
<link rel="stylesheet" href="assets/style.css">
<script>try{{var t=localStorage.getItem("shint-theme");if(t)document.documentElement.setAttribute("data-theme",t)}}catch(e){{}}</script>
</head>
<body>
<input type="checkbox" id="nav-toggle" class="nav-toggle" aria-label="Toggle navigation">
<header class="topbar">
  <label for="nav-toggle" class="burger" aria-hidden="true"><span></span><span></span><span></span></label>
  <a class="brand" href="index.html">{LOGO}<span class="brandname">shint</span></a>
  <span class="version">v{html.escape(version)}</span>
  <nav class="toplinks" aria-label="Site">
    <a href="install.html">Install</a>
    <a href="usage.html">Docs</a>
    <a href="tech-architecture.html">Technical</a>
    <a href="{REPO_URL}/releases/latest">Releases</a>
    <a href="{REPO_URL}/wiki">Wiki</a>
    <a href="{REPO_URL}">GitHub</a>
    <button type="button" class="themebtn" id="themebtn" aria-label="Toggle color theme" title="Toggle color theme">&#9680;</button>
  </nav>
</header>
<div class="layout">
<nav class="sidebar" aria-label="Documentation">{nav_html(pages, slug)}</nav>
<main class="content" id="content">
<article>
{'<p class="eyebrow">%s</p>' % html.escape(section) if section and slug != 'index' else ''}
<h1>{inline(title)}</h1>
{lead}
{p["body"]}
</article>
{pager}
<footer class="pagefoot"><a href="{REPO_URL}/edit/main/{p["edit"]}">Edit this page on GitHub</a><span>shint v{html.escape(version)} &middot; MIT License</span></footer>
</main>
{toc_html}
</div>
<script src="assets/site.js" defer></script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# Link checking
# --------------------------------------------------------------------------

def check_links(rendered):
    """Every internal href must hit a page (or asset) that exists, and every #anchor an id on it."""
    ids = {name: set(re.findall(r'\bid="([^"]+)"', page)) for name, page in rendered.items()}
    problems = []
    for name, page in rendered.items():
        for href in re.findall(r'href="([^"]+)"', page):
            if re.match(r"^(https?:|mailto:)", href):
                continue
            target, _, frag = href.partition("#")
            if not target:
                if frag and frag not in ids[name]:
                    problems.append("%s: #%s has no matching id" % (name, frag))
                continue
            if target.startswith("assets/"):
                if not (DOCS / target).exists():
                    problems.append("%s: missing asset %s" % (name, target))
                continue
            if target not in rendered:
                problems.append("%s: link to missing page %s" % (name, target))
            elif frag and frag not in ids[target]:
                problems.append("%s: %s#%s has no matching id" % (name, target, frag))
    return problems


def site_url_sources():
    """Texts that link to the published site by absolute URL: name -> text."""
    sources = {}
    for name in ("readme.md", "LIMITATIONS.md", "ROADMAP.md", "SECURITY.md", "CHANGELOG.md"):
        f = ROOT / name
        if f.exists():
            sources[name] = f.read_text()
    for f in sorted(SRC.glob("*.md")):
        sources["docs/src/%s" % f.name] = f.read_text()
    return sources


_SITE_URL_RE = re.compile(re.escape(SITE_URL) + r"[^\s)\]\"'<>`]*")


def ignored_by_git(path):
    """True when git ignores `path`, so it is never committed and never published - even
    though it may be on this disk (docs/coverage.json was, under .gitignore's *.json, and
    only a clean checkout showed the README's badge pointing at nothing). Outside a git
    checkout nothing is known to be ignored."""
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "--", str(path)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    return r.returncode == 0


def check_site_urls(sources, rendered):
    """Every absolute URL of the published site in `sources` must name a file that exists.

    The site is the repository root served as-is, so `SITE_URL/docs/install.html` must be
    `docs/install.html` in the repo, and its `#anchor` must be an id on that page. This runs
    offline and deterministically - it exists because the README once linked to
    `SITE_URL/install.html` (missing `/docs/`) and nothing noticed: the page checks in
    check_links only look at links between generated pages.
    """
    ids = {name: set(re.findall(r'\bid="([^"]+)"', page)) for name, page in rendered.items()}
    problems = []
    for name, text in sources.items():
        for url in sorted(set(u.rstrip(".,;:") for u in _SITE_URL_RE.findall(text))):
            path, _, frag = url[len(SITE_URL):].partition("#")
            path = path.partition("?")[0]
            rel = path.lstrip("/")
            if rel == "" or rel.endswith("/"):
                rel += "index.html"
            target = ROOT / rel
            if target.is_dir():  # /shint/docs -> Pages redirects to /docs/ and serves its index
                rel = rel.rstrip("/") + "/index.html"
                target = ROOT / rel
            page = rel[len("docs/"):] if rel.startswith("docs/") else None
            exists = target.exists() or (page in rendered)
            if exists and page not in rendered and ignored_by_git(target):
                problems.append("%s: %s -> %s is ignored by git (.gitignore), so it is never published"
                                % (name, url, rel))
            elif not exists:
                hint = ""
                if (DOCS / rel).exists() or ("%s" % rel) in rendered:
                    hint = " (did you mean %s/docs/%s?)" % (SITE_URL, rel)
                problems.append("%s: %s -> no such file %s in the published site%s" % (name, url, rel, hint))
            elif frag and page in ids and frag not in ids[page]:
                problems.append("%s: %s -> %s has no #%s" % (name, url, rel, frag))
    return problems


def main():
    check = "--check" in sys.argv[1:]
    version = read_version()
    pages = collect_pages(version)
    rendered = {"%s.html" % p["slug"]: render_page(p, pages, version) for p in pages}

    problems = check_links(rendered) + check_site_urls(site_url_sources(), rendered)
    if check:
        for name, content in rendered.items():
            f = DOCS / name
            if not f.exists() or f.read_text() != content:
                problems.append("%s is stale - run: python3 docs/build.py" % name)
    else:
        for name, content in rendered.items():
            (DOCS / name).write_text(content)
        print("built %d pages (v%s) into %s" % (len(rendered), version, DOCS))

    for p in problems:
        print("PROBLEM:", p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
