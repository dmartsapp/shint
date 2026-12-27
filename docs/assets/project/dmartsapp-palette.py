#!/usr/bin/env python3
"""dmartsapp's colour palette: from the name to the hex values, with the checks behind it.

    python3 dmartsapp-palette.py              # the numbers on the shint wiki's Colour palette page
    python3 dmartsapp-palette.py --svg DIR    # and its two pictures, written into DIR
    python3 dmartsapp-palette.py --name WORD  # the same arithmetic on another word

Python 3, standard library only. Its output is the same on every machine: the pictures on the
wiki are what --svg writes, byte for byte.

1. The hue. Each letter's value is its place in the alphabet from zero (A = 0 ... Z = 25),
   weighted by its position in the word (1, 2, 3 ...); the sum, mod 360, is the first hue.
2. The other two hues are 120 and 240 degrees on from it: a triad.
3. Saturation and lightness are set per role (text, surface, accent), not computed: a colour
   used for text is dark, one behind text is light, and how much colour each has is a choice.
4. Every version is checked: the primary as text on white needs 4.5:1 (WCAG 2 AA), and every
   pair of colours must stay apart - 8 or more, as OKLab distance x 100 - for normal vision and
   as the three common kinds of colour blindness see them (simulated with Machado, Oliveira and
   Fernandes 2009, at full severity).
"""
import argparse
import colorsys
import itertools
import math
import os

NAME = "dmartsapp"
WHITE, DARK_TEXT = (255, 255, 255), (31, 35, 40)  # #ffffff and GitHub's text colour #1f2328
TEXT_CONTRAST, SEPARATION = 4.5, 8.0
ROLES = ("primary", "secondary", "accent")

# Each version: its letter, its name, (saturation %, lightness %) for each role in the order the
# hues come out of the name, and what became of it (one line per line of the picture).
VERSIONS = [
    ("A", "Same S and L for all three", [(20, 48), (20, 48), (20, 48)],
     ["near grey; primary and secondary", "merge for red-green colour blindness"]),
    ("B", "Lightness by role", [(70, 28), (55, 52), (60, 62)],
     ["passes the checks, but too pink"]),
    ("C", "Dusty mauve secondary", [(70, 28), (15, 60), (60, 62)],
     ["the green accent too bright"]),
    ("D", "Muted sage accent", [(70, 28), (15, 60), (35, 62)],
     ["in use: the organisation's avatar"]),
]
QUIETER_ACCENT = (30, 62)

# Machado, Oliveira and Fernandes (2009), severity 1.0, applied to linear RGB.
CVD = {
    "protanopia": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "deuteranopia": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "tritanopia": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
}


def letter_values(word):
    return [(i, c, ord(c) - ord("A")) for i, c in enumerate((c for c in word.upper() if "A" <= c <= "Z"), 1)]


def hues(word):
    total = sum(i * v for i, _, v in letter_values(word))
    h = total % 360
    return total, (h, (h + 120) % 360, (h + 240) % 360)


def hsl(h, s, l):
    r, g, b = colorsys.hls_to_rgb(h / 360, l / 100, s / 100)
    return tuple(round(x * 255) for x in (r, g, b))


def hexs(rgb):
    return "#%02x%02x%02x" % rgb


def linear(v):
    v /= 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def encode(v):
    v = max(0.0, min(1.0, v))
    return round(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))


def contrast(a, b):
    """WCAG 2 contrast ratio."""
    la, lb = (0.2126 * linear(c[0]) + 0.7152 * linear(c[1]) + 0.0722 * linear(c[2]) for c in (a, b))
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def oklab(rgb):
    r, g, b = (linear(v) for v in rgb)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def seen_with(rgb, kind):
    """The colour as someone with this kind of colour blindness sees it."""
    lin = [linear(v) for v in rgb]
    m = CVD[kind]
    return tuple(encode(sum(m[i][j] * lin[j] for j in range(3))) for i in range(3))


def distance(a, b):
    return 100 * math.dist(oklab(a), oklab(b))


def closest_pairs(colours):
    """The smallest distance between any two of the colours, for each kind of colour vision."""
    out = {"normal vision": min(distance(a, b) for a, b in itertools.combinations(colours, 2))}
    for kind in CVD:
        out[kind] = min(distance(seen_with(a, kind), seen_with(b, kind)) for a, b in itertools.combinations(colours, 2))
    return out


def palette(word, sl):
    _, hs = hues(word)
    return [(h, s, l, hsl(h, s, l)) for h, (s, l) in zip(hs, sl)]


def report(word):
    total, hs = hues(word)
    lines = ["name      %s" % word.lower(),
             "letters   " + "  ".join("%s=%d" % (c, v) for _, c, v in letter_values(word)),
             "sum       " + " + ".join("%d*%d" % (i, v) for i, _, v in letter_values(word)) + " = %d" % total,
             "hues      %d mod 360 = %d; +120 = %d; +240 = %d" % (total, hs[0], hs[1], hs[2]), ""]
    for key, title, sl, verdict in VERSIONS:
        cols = palette(word, sl)
        lines.append("%s. %s (%s)" % (key, title, " ".join(verdict)))
        lines.append("  %-10s %-20s %-8s %-11s %-9s %s" % ("role", "HSL", "hex", "perceived L", "on white", "dark text on it"))
        for role, (h, s, l, rgb) in zip(ROLES, cols):
            lines.append("  %-10s %-20s %-8s %-11.2f %-9s %.1f:1" % (role, "hsl(%d, %d%%, %d%%)" % (h, s, l), hexs(rgb), oklab(rgb)[0],
                                                                    "%.1f:1" % contrast(rgb, WHITE), contrast(rgb, DARK_TEXT)))
        cp = closest_pairs([c[3] for c in cols])
        text_ok = contrast(cols[0][3], WHITE) >= TEXT_CONTRAST
        sep_ok = min(cp.values()) >= SEPARATION
        lines.append("  closest pair: " + ", ".join("%s %.1f" % kv for kv in cp.items()))
        lines.append("  checks: primary as text on white %s (%.1f:1, needs %.1f); colours apart %s (%.1f, needs %.0f)" % (
            "pass" if text_ok else "FAIL", contrast(cols[0][3], WHITE), TEXT_CONTRAST,
            "pass" if sep_ok else "FAIL", min(cp.values()), SEPARATION))
        lines.append("")
    q = palette(word, VERSIONS[-1][2][:2] + [QUIETER_ACCENT])
    lines.append("D, quieter accent: %s hsl(%d, %d%%, %d%%); closest pair %.1f" % (
        hexs(q[2][3]), q[2][0], q[2][1], q[2][2], min(closest_pairs([c[3] for c in q]).values())))
    return "\n".join(lines)


# --- pictures ---------------------------------------------------------------------------------

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
INK, MUTED = "#1f2328", "#59636e"


def on(rgb):
    """Text colour for a label on this colour: whichever of white and dark text reads better."""
    return "#ffffff" if contrast(rgb, WHITE) >= contrast(rgb, DARK_TEXT) else INK


def text(x, y, s, size=13, fill=INK, weight="normal", anchor="start"):
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return '<text x="%g" y="%g" font-size="%g" fill="%s" font-weight="%s" text-anchor="%s">%s</text>' % (x, y, size, fill, weight, anchor, s)


def chip(x, y, w, h, rgb, lines, size=13):
    out = ['<rect x="%g" y="%g" width="%g" height="%g" rx="8" fill="%s"/>' % (x, y, w, h, hexs(rgb))]
    for k, (s, bold) in enumerate(lines):
        out.append(text(x + 12, y + 22 + k * (size + 5), s, size, on(rgb), "bold" if bold else "normal"))
    return out


def svg(width, height, body, title):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="%s" role="img">\n'
            '<title>%s</title>\n<rect width="%d" height="%d" rx="12" fill="#ffffff"/>\n%s\n</svg>\n') % (
        width, height, width, height, FONT, title, width, height, "\n".join(body))


def picture_proposed(word):
    key, title, sl, _ = VERSIONS[-1]
    cols = palette(word, sl)
    W, pad, gap = 760, 24, 10
    cw = (W - 2 * pad - 2 * gap) / 3
    body = [text(pad, 36, "dmartsapp colour palette (version %s)" % key, 17, INK, "bold"),
            text(pad, 58, "Hues from the name: %d, %d and %d degrees. Saturation and lightness by role." % tuple(c[0] for c in cols), 13, MUTED)]
    y = 76
    for k, (role, (h, s, l, rgb)) in enumerate(zip(ROLES, cols)):
        body += chip(pad + k * (cw + gap), y, cw, 104, rgb,
                     [("%s  %d°" % (role, h), True), (hexs(rgb), False), ("hsl(%d, %d%%, %d%%)" % (h, s, l), False),
                      ("%.1f:1 on white" % contrast(rgb, WHITE), False)], 13)
    y += 104 + 30
    for kind in CVD:
        body.append(text(pad, y, "As seen with %s" % kind, 12, MUTED))
        y += 8
        for k, (_, _, _, rgb) in enumerate(cols):
            body.append('<rect x="%g" y="%g" width="%g" height="30" rx="6" fill="%s"/>' % (pad + k * (cw + gap), y, cw, hexs(seen_with(rgb, kind))))
        y += 30 + 24
    p, s2, a = (hexs(c[3]) for c in cols)
    y += 4
    body.append(text(pad, y, "In use", 12, MUTED))
    y += 14
    body.append(text(pad, y + 19, "A link or heading", 15, p, "bold"))
    body.append('<rect x="%g" y="%g" width="84" height="30" rx="6" fill="%s"/>' % (pad + 150, y, p))
    body.append(text(pad + 192, y + 20, "Button", 14, on(cols[0][3]), "normal", "middle"))
    body.append('<rect x="%g" y="%g" width="56" height="26" rx="13" fill="%s"/>' % (pad + 250, y + 2, s2))
    body.append(text(pad + 278, y + 20, "tag", 13, on(cols[1][3]), "normal", "middle"))
    body.append('<rect x="%g" y="%g" width="56" height="26" rx="13" fill="%s"/>' % (pad + 318, y + 2, a))
    body.append(text(pad + 346, y + 20, "new", 13, on(cols[2][3]), "normal", "middle"))
    body.append('<rect x="%g" y="%g" width="230" height="30" rx="8" fill="#ffffff" stroke="%s" stroke-width="2"/>' % (pad + 390, y, s2))
    body.append(text(pad + 402, y + 20, "a card with a secondary border", 13))
    H = y + 30 + pad
    return svg(W, H, body, "dmartsapp colour palette: %s %s, %s %s, %s %s" % (
        ROLES[0], p, ROLES[1], s2, ROLES[2], a))


def picture_versions(word):
    W, pad, gap = 760, 24, 8
    label_w = 250
    cw = (W - 2 * pad - label_w - 2 * gap) / 3
    body = [text(pad, 36, "How the palette got here", 17, INK, "bold"),
            text(pad, 58, "Each version: its three colours, then below them as red-green colour blindness (deuteranopia) sees them.", 13, MUTED)]
    y = 80
    for key, title, sl, verdict in VERSIONS:
        cols = palette(word, sl)
        cp = min(closest_pairs([c[3] for c in cols]).values())
        body.append(text(pad, y + 18, "%s. %s" % (key, title), 14, INK, "bold"))
        for k, line in enumerate(verdict + ["closest pair %.1f (needs 8)" % cp]):
            body.append(text(pad, y + 38 + 17 * k, line, 12, MUTED))
        for k, (h, s, l, rgb) in enumerate(cols):
            x = pad + label_w + k * (cw + gap)
            body += chip(x, y, cw, 44, rgb, [(hexs(rgb), True)], 12)
            body.append(text(x, y + 59, "hsl(%d, %d%%, %d%%)" % (h, s, l), 11, MUTED))
            body.append('<rect x="%g" y="%g" width="%g" height="22" rx="5" fill="%s"/>' % (x, y + 66, cw, hexs(seen_with(rgb, "deuteranopia"))))
        y += 66 + 22 + 30
    return svg(W, y - 30 + pad, body, "Versions A to D of the dmartsapp colour palette, with how each looks to red-green colour blindness")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--name", default=NAME, help="the word the hues come from (default: %(default)s)")
    ap.add_argument("--svg", metavar="DIR", help="also write palette-proposed.svg and palette-versions.svg into DIR")
    a = ap.parse_args()
    print(report(a.name))
    if a.svg:
        os.makedirs(a.svg, exist_ok=True)
        for fname, draw in (("palette-proposed.svg", picture_proposed), ("palette-versions.svg", picture_versions)):
            with open(os.path.join(a.svg, fname), "w", encoding="utf-8", newline="\n") as f:
                f.write(draw(a.name))
            print("wrote %s" % os.path.join(a.svg, fname))


if __name__ == "__main__":
    main()
