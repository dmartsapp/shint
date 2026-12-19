#!/usr/bin/env python3
"""The picture of which releases are supported, and when (Supported versions).

    python3 docs/support-timeline.py

Writes the same drawing three ways, from the dates below:

  * docs/src/security.md and docs/src/tech-release.md - inline, in the block
    <div class="diagram" id="support-timeline">, drawn with the site's colours, so
    it follows the site's light and dark themes;
  * docs/assets/support-timeline-light.svg and -dark.svg - for SECURITY.md and the
    wiki, which pick one with <picture> and prefers-color-scheme.

It is an example: planned dates, each release built with the newest Go. When a
break moves the releases, or Go's dates are known, change the lists and run it
again, then python3 docs/build.py. Standard library only.
"""
import datetime as dt
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = dt.date

START, END = D(2026, 12, 1), D(2028, 4, 1)
# (minor, its Go, released, the next minor's release, the one after) - the planned dates
MINORS = [
    ("v4.6", "Go 1.27", D(2026, 12, 24), D(2027, 3, 31), D(2027, 6, 30)),
    ("v4.7", "Go 1.28", D(2027, 3, 31), D(2027, 6, 30), D(2027, 9, 30)),
    ("v4.8", "Go 1.28 - last of v4", D(2027, 6, 30), D(2027, 9, 30), D(2027, 12, 31)),
    ("v5.0", "Go 1.29", D(2027, 9, 30), D(2027, 12, 31), D(2028, 3, 31)),
]
RELEASES = [("v4.6.0", D(2026, 12, 24)), ("v4.7.0", D(2027, 3, 31)), ("v4.8.0", D(2027, 6, 30)),
            ("v5.0.0", D(2027, 9, 30)), ("v5.1.0", D(2027, 12, 31)), ("v5.2.0", D(2028, 3, 31))]
# Go: a major every February and August, each with security fixes until two newer majors are out
GO = [("Go 1.27", D(2026, 8, 15), D(2027, 8, 15), "Go 1.29"), ("Go 1.28", D(2027, 2, 15), D(2028, 2, 15), "Go 1.30"),
      ("Go 1.29", D(2027, 8, 15), D(2028, 8, 15), "Go 1.31")]

W = 800
X0, X1 = 150, 788
ROW, BAR = 40, 32
TOP = 96                      # first minor's row
GO_TOP = TOP + ROW * (len(MINORS) + 1) + 34
H = GO_TOP + 32 * len(GO) + 62

COLOURS = {   # the site's own (docs/assets/style.css)
    "light": dict(bg="#ffffff", soft="#f5f7fa", text="#1c2733", muted="#5a6778", border="#e2e7ee",
                  accent="#2563eb", accent_soft="#e8f0fe"),
    "dark": dict(bg="#0b1120", soft="#111a2e", text="#e3e8f0", muted="#98a4b8", border="#223050",
                 accent="#6ea8fe", accent_soft="#14233f"),
}
SANS = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'

ARIA = ("An example of which shint releases are supported, and when, with planned dates. Each minor is fully supported - "
        "every fix - from its release until the next minor, about three months; then it gets hotfixes and security fixes "
        "only for three more months, until the minor after that; then it is not supported. v4.6, released on Dec 24, 2026, "
        "gets every fix until v4.7.0 at the end of March 2027, hotfixes and security fixes until v4.8.0 at the end of June, "
        "and nothing after. v4.5 and older are not supported. v4.8, the last v4 minor, gets hotfixes and security fixes until "
        "v5.1.0. Below, the Go each is built with: Go 1.27 gets security fixes until Go 1.29 comes out, around August 2027 - "
        "after v4.6's support has ended, so a v4.6 hotfix always has a patched Go 1.27 to build with.")


def x(day):
    day = min(max(day, START), END)
    return X0 + (X1 - X0) * (day - START).days / (END - START).days


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(tx, ty, s, cls, anchor="start"):
    a = "" if anchor == "start" else ' text-anchor="%s"' % anchor
    return '<text class="%s" x="%.1f" y="%.1f"%s>%s</text>' % (cls, tx, ty, a, esc(s))


def vline(cls, at, y1):
    """A line down the whole chart, broken around the Go caption."""
    return ('<line class="%s" x1="%.1f" y1="%d" x2="%.1f" y2="%d"/>' % (cls, at, y1, at, GO_TOP - 26)
            + '<line class="%s" x1="%.1f" y1="%d" x2="%.1f" y2="%d"/>' % (cls, at, GO_TOP - 2, at, H - 54))


def bar(a, b, y, kind, top, bottom):
    """A support bar from date a to b: kind every / hot / none, with two lines of text."""
    xa, xb = x(a), x(b)
    if xb - xa < 4:
        return ""
    out = ['<rect class="%s" x="%.1f" y="%.1f" width="%.1f" height="%d" rx="5"/>' % (kind, xa, y, xb - xa, BAR)]
    mid = (xa + xb) / 2
    out.append(text(mid, y + 13.5, top, "t-top %s-t" % kind, "middle"))
    out.append(text(mid, y + 26, bottom, "t-low %s-t" % kind, "middle"))
    return "".join(out)


def body(hatch_id):
    o = []
    o.append('<defs><pattern id="%s" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
             '<rect class="hatch-bg" width="7" height="7"/><line class="hatch" x1="0" y1="0" x2="0" y2="7"/></pattern></defs>'
             % hatch_id)
    o.append(text(10, 18, "Example: planned dates, each release built with the newest Go - a break moves them", "sub"))
    # legend
    lx = 10
    for kind, label in (("every", "supported: every fix"), ("hot", "supported: hotfixes and security fixes only"),
                        ("none", "not supported")):
        o.append('<rect class="%s" x="%d" y="30" width="22" height="13" rx="3"/>' % (kind, lx))
        o.append(text(lx + 28, 41, label, "leg"))
        lx += 28 + int(len(label) * 6.4) + 26
    # months: a light line at each, a label each quarter
    m = START
    while m <= END:
        o.append(vline("grid", x(m), 66))
        if m.month in (1, 4, 7, 10) and m < END:
            o.append(text(x(m) + 3, 62, m.strftime("%b %Y") if m.month == 1 else m.strftime("%b"), "sub"))
        m = D(m.year + (m.month == 12), m.month % 12 + 1, 1)
    # releases: a dashed line through every row, named at the top
    for name, day in RELEASES:
        anchor = "end" if x(day) > X1 - 40 else "middle"
        o.append(vline("rel", x(day), 84))
        label = name if anchor == "end" else "%s %s" % (name, day.strftime("%b %-d"))
        o.append(text(x(day) + (4 if anchor == "end" else 0), 80, label, "rel-t", anchor))
    # v4.5 and older
    y = TOP
    o.append(text(10, y + 15, "v4.5 and older", "h"))
    o.append(text(10, y + 28, "upgrade", "sub"))
    o.append(bar(D(2026, 12, 24), END, y + 4, "none", "NOT SUPPORTED", "no fixes from v4.6.0 on"))
    # the minors
    for i, (name, gov, rel, nxt, after) in enumerate(MINORS):
        y = TOP + ROW * (i + 1)
        o.append(text(10, y + 15, name, "h"))
        o.append(text(10, y + 28, gov, "sub"))
        o.append(bar(rel, nxt, y + 4, "every", "SUPPORTED", "every fix"))
        o.append(bar(nxt, after, y + 4, "hot", "SUPPORTED", "hotfixes + security"))
        o.append(bar(after, END, y + 4, "none", "NOT SUPPORTED", "upgrade"))
    # Go
    o.append(text(10, GO_TOP - 10, "The Go each minor is built with: a patch of a minor stays on its Go line (1.27.x for v4.6)", "sub"))
    for i, (name, rel, eol, until) in enumerate(GO):
        y = GO_TOP + 32 * i
        o.append(text(10, y + 17, name, "h"))
        xa, xb = x(rel), x(eol)
        o.append('<rect class="go" x="%.1f" y="%.1f" width="%.1f" height="24" rx="5"/>' % (xa, y + 2, xb - xa))
        label = "%s gets security fixes until %s (%s)" % (name, until, eol.strftime("%b %Y"))
        o.append(text((max(xa, X0) + xb) / 2, y + 18, label, "go-t", "middle"))
        if eol < END:
            o.append('<rect class="none" x="%.1f" y="%.1f" width="%.1f" height="24" rx="5"/>' % (xb, y + 2, x(END) - xb))
            if x(END) - xb > 130:
                o.append(text((xb + x(END)) / 2, y + 18, "NOT SUPPORTED by Go", "t-low none-t", "middle"))
    # the point of rule 3
    ny = H - 30
    o.append(text(10, ny, "v4.6 is patched until v4.8.0 (end of June 2027); Go 1.27 gets security fixes until Go 1.29 (about August 2027).", "note"))
    o.append(text(10, ny + 16, "So a v4.6.x hotfix always has a patched Go 1.27.x to build with - a minor's support ends before its Go's does.", "note"))
    return "".join(o)


STYLE = """
.st .every{fill:%(accent)s}
.st .every-t{fill:%(bg)s}
.st .hot{fill:%(accent_soft)s;stroke:%(accent)s;stroke-width:1.5}
.st .hot-t{fill:%(text)s}
.st .none{fill:url(#%(hatch)s);stroke:%(border)s;stroke-width:1.2}
.st .none-t{fill:%(muted)s}
.st .hatch-bg{fill:%(bg)s}
.st .hatch{stroke:%(border)s;stroke-width:1.4}
.st .go{fill:%(bg)s;stroke:%(muted)s;stroke-width:1.2}
.st .go-t{fill:%(text)s;font-size:11px}
.st .grid{stroke:%(border)s;stroke-width:1}
.st .rel{stroke:%(muted)s;stroke-width:1;stroke-dasharray:3 3}
.st .rel-t{fill:%(text)s;font-size:11px;font-weight:700}
.st .t-top{font-size:9.5px;font-weight:700;letter-spacing:.06em}
.st .t-low{font-size:10.5px}
.st .leg{font-size:11.5px}
.st .note{fill:%(text)s;font-size:11.5px}
"""
STANDALONE = """
.st text{font-family:%(sans)s;font-size:13px;fill:%(text)s}
.st .sub{fill:%(muted)s;font-size:11.5px}
.st .h{font-weight:700}
.st .card{fill:%(soft)s;stroke:%(border)s;stroke-width:1}
"""


def inline():
    css = STYLE % dict(accent="var(--accent)", bg="var(--bg)", accent_soft="var(--accent-soft)", text="var(--text)",
                       border="var(--border)", muted="var(--muted)", hatch="st-hatch")
    return ('<div class="diagram" id="support-timeline">\n<svg class="st" viewBox="0 0 %d %d" role="img" aria-label="%s">'
            '<style>%s</style>%s</svg>\n</div>' % (W, H, esc(ARIA), css.strip().replace("\n", " "), body("st-hatch")))


def standalone(theme):
    c = dict(COLOURS[theme], sans=SANS.replace('"', "'"), hatch="st-hatch-" + theme)
    css = (STANDALONE % c) + (STYLE % c)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" class="st" viewBox="0 0 %d %d" '
            'width="%d" height="%d" role="img" aria-label="%s"><title>Which shint releases are supported, and when (example)</title>'
            '<style>%s</style><rect class="card" x="0.5" y="0.5" width="%d" height="%d" rx="12"/>'
            '<g transform="translate(14 10)">%s</g></svg>\n'
            % (W + 28, H + 20, W + 28, H + 20, esc(ARIA), css.strip().replace("\n", " "), W + 27, H + 19, body(c["hatch"])))


def main():
    block = inline()
    for page in ("docs/src/security.md", "docs/src/tech-release.md"):
        p = ROOT / page
        s = p.read_text()
        new, n = re.subn(r'<div class="diagram" id="support-timeline">\n.*?\n</div>', lambda m: block, s, flags=re.S)
        if n != 1:
            sys.exit("%s: no <div class=\"diagram\" id=\"support-timeline\"> block to replace" % page)
        p.write_text(new)
    for theme in ("light", "dark"):
        (ROOT / ("docs/assets/support-timeline-%s.svg" % theme)).write_text(standalone(theme))
    print("support timeline written: security.md, tech-release.md, docs/assets/support-timeline-{light,dark}.svg")


if __name__ == "__main__":
    main()
