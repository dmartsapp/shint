---
title: Colour palette
lead: dmartsapp's colours - for the project sites, pictures and anything else shint's organisation makes - are worked out, not picked.
description: dmartsapp's colours - for the project sites, pictures and anything else shint's organisation makes - are worked out, not picked.
section: Project
order: 6
nav: Colour palette
---

dmartsapp's colours - for the project sites, pictures and anything else shint's organisation makes - are worked out, not picked. The hues come from the name, by arithmetic anyone can redo; saturation and lightness come from what each colour is for, inside two checks every version must pass. The idea of taking the hues from the name is mine (2026-12-18).

**Status: in use by the organisation's avatar** (2026-12-18). shint and the other projects may take it up later; until then they keep their own colours (shint's are on [Logo and name](logo-and-name.md)).

:::html
<p align="center"><img src="assets/project/palette-proposed.svg" alt="The palette: primary #156479, a dark blue-teal; secondary #a88aa2, a dusty mauve; accent #b1c07c, a muted sage. Below them, the three as protanopia, deuteranopia and tritanopia see them, and the colours in use on a link, a button, two tags and a card." width="760"></p>
:::

## In use

:::html
<p align="center"><img src="https://avatars.githubusercontent.com/u/199445257?v=4" alt="The dmartsapp avatar: a hexagon of wavy layers in muted sage, dusty mauve and dark blue-teal" width="160"></p>
:::

**The organisation's avatar** (2026-12-18): a hexagon of wavy layers in the three colours - the sage about 39% of it, the mauve 25% and the teal 25% - with darker shades of the teal and the mauve along the layers' edges.

## The palette

| Role | Hue | HSL | Hex | Used for | Contrast |
|---|---|---|---|---|---|
| Primary | 193°, blue-teal | `hsl(193, 70%, 28%)` | `#156479` | text, links, headings and buttons | 6.7:1 as text on white |
| Secondary | 313°, dusty mauve | `hsl(313, 15%, 60%)` | `#a88aa2` | tags, soft backgrounds and borders, with dark text on it | 5.1:1 for dark text (`#1f2328`) on it |
| Accent | 73°, muted sage | `hsl(73, 35%, 62%)` | `#b1c07c` | highlights and "new" marks, with dark text on it | 8.0:1 for dark text on it |

A quieter accent, if the sage is still too green: `hsl(73, 30%, 62%)`, `#afbb81`. It passes the checks too (closest pair 11.1).

## Philosophy

- **Worked out, not picked.** The hues follow from the name `dmartsapp` by arithmetic, so anyone can check them and nobody has to defend a favourite colour. Taste comes in only where a rule cannot decide - how much colour each one has - and each such choice is written down here.
- **Lightness follows the job.** A colour used for text has to be dark enough to read on white; a colour behind text has to be light enough for dark text on it. So the three are not one lightness: they step from dark to light.
- **Readable by everyone before it is pretty.** Every version must pass two checks: the primary as text on white, and every pair of colours far enough apart to tell apart - with normal vision and with each of the three common kinds of colour blindness.
- **Colour never says something alone.** A colour marks something together with a word, an icon or a shape, never instead of them.
- **Quiet over loud.** A dusty mauve, not a pink; a sage, not a lime.

## The maths

### 1. The hue, from the name

Each letter's value is its place in the alphabet from zero (A = 0 … Z = 25), weighted by its position in the word (1, 2, 3 …). The sum, wrapped onto the colour wheel by `mod 360`, is the first hue.

| Position *i* | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | |
|---|---|---|---|---|---|---|---|---|---|---|
| Letter | D | M | A | R | T | S | A | P | P | |
| Value *v* | 3 | 12 | 0 | 17 | 19 | 18 | 0 | 15 | 15 | **Sum** |
| *i* × *v* | 3 | 24 | 0 | 68 | 95 | 108 | 0 | 120 | 135 | **553** |

```text
H1 = 553 mod 360 = 193°
```

The two A's add nothing themselves (their value is 0) but still count: each moves every letter after it one position on. The order matters too - the same letters in another order give another hue.

### 2. The other two hues: a triad

```text
H2 = (193 + 120) mod 360 = 313°
H3 = (193 + 240) mod 360 = 433 mod 360 = 73°
```

Three hues a third of the wheel apart: blue-teal, magenta and yellow-green.

### 3. Saturation and lightness, by role

The first idea gave all three the same saturation and lightness, 20% and 48%. But HSL's lightness is not the lightness the eye sees: the same number does not make colours equally bright, or easy to tell apart. Measured as perceived lightness (OKLab's L, from 0 for black to 1 for white):

| | 193° | 313° | 73° |
|---|---|---|---|
| `hsl(h, 20%, 48%)` | 0.60 | 0.56 | 0.64 |
| `hsl(h, 100%, 50%)` | 0.78 | 0.67 | 0.93 |

At 20% saturation the three are nearly grey and nearly as light as each other, so someone who cannot tell the hues apart has nothing left to go by: the primary and the secondary merge for red-green colour blindness. At full saturation, the "same" 50% makes the yellow-green far brighter than the magenta.

So each colour's lightness is set by its job, from dark to light:

| Role | Perceived lightness | Why this lightness | Why this saturation |
|---|---|---|---|
| Primary, `hsl(193, 70%, 28%)` | 0.47 | Text on white needs 4.5:1; it has 6.7:1 | 70% keeps it clearly teal when it is this dark |
| Secondary, `hsl(313, 15%, 60%)` | 0.67 | Light enough for dark text on it (5.1:1). A dark plum here would merge with the dark teal for red-green colour blindness | 313° is magenta: at 55% it was too pink, at 15% it is a dusty mauve |
| Accent, `hsl(73, 35%, 62%)` | 0.78 | The lightest, for highlights with dark text on it (8.0:1) | At 60% it was a bright lime; 35% is a sage |

The lightness values are where the checks put them; the saturations are choices.

### 4. The checks

- **Text contrast.** The [WCAG 2 contrast ratio](https://www.w3.org/TR/WCAG21/#contrast-minimum) between the primary and white must be at least 4.5:1, the AA level for normal text.
- **Colours apart.** Each colour is turned into what someone with protanopia, deuteranopia or tritanopia sees, with the simulation of Machado, Oliveira and Fernandes (2009) at full severity. Then the distance between every pair is measured in OKLab - a colour space in which equal distances look equally different - times 100. The closest pair must be at least 8, with normal vision and with each of the three.

Version D passes both: 6.7:1, and its closest pair is 12.2 (the secondary and the accent, as tritanopia sees them).

## How it got here

:::html
<p align="center"><img src="assets/project/palette-versions.svg" alt="Versions A to D, each with its three colours, their HSL values, and the three as deuteranopia sees them. A's primary and secondary turn into nearly the same grey-blue." width="760"></p>
:::

| Version | What changed | What became of it |
|---|---|---|
| A | The first idea: the hues from the name, and saturation 20%, lightness 48% for all three | Near grey; the primary as text fails (3.8:1); the primary and secondary merge for red-green colour blindness (3.8) |
| B | Lightness by role: a dark primary, a middle secondary, a light accent | Passed both checks, but too pink |
| C | The secondary a dusty mauve: saturation 15%, lightness 60% | The green accent too bright |
| D | The accent a muted sage: saturation 35% | **In use**: the organisation's avatar |

## Reproduce it

Everything on this page - the hues, the HSL and hex values, the checks and both pictures - comes from one script, [dmartsapp-palette.py](assets/project/dmartsapp-palette.py): Python 3 and its standard library, nothing else. Its output is the same on every machine, and the pictures on this page are what it writes, byte for byte.

```sh
git clone --branch docs --depth 1 https://github.com/dmartsapp/shint.git shint-docs && cd shint-docs/docs/assets/project
python3 dmartsapp-palette.py              # the numbers on this page
python3 dmartsapp-palette.py --svg out    # the two pictures
cmp out/palette-proposed.svg palette-proposed.svg && cmp out/palette-versions.svg palette-versions.svg && echo identical
```

`--name` runs the same arithmetic on another word. What it prints:

```text
name      dmartsapp
letters   D=3  M=12  A=0  R=17  T=19  S=18  A=0  P=15  P=15
sum       1*3 + 2*12 + 3*0 + 4*17 + 5*19 + 6*18 + 7*0 + 8*15 + 9*15 = 553
hues      553 mod 360 = 193; +120 = 313; +240 = 73

A. Same S and L for all three (near grey; primary and secondary merge for red-green colour blindness)
  role       HSL                  hex      perceived L on white  dark text on it
  primary    hsl(193, 20%, 48%)   #628893  0.60        3.8:1     4.1:1
  secondary  hsl(313, 20%, 48%)   #936288  0.56        4.8:1     3.3:1
  accent     hsl(73, 20%, 48%)    #889362  0.64        3.3:1     4.8:1
  closest pair: normal vision 9.7, protanopia 8.8, deuteranopia 3.8, tritanopia 7.5
  checks: primary as text on white FAIL (3.8:1, needs 4.5); colours apart FAIL (3.8, needs 8)

B. Lightness by role (passes the checks, but too pink)
  role       HSL                  hex      perceived L on white  dark text on it
  primary    hsl(193, 70%, 28%)   #156479  0.47        6.7:1     2.4:1
  secondary  hsl(313, 55%, 52%)   #c841ab  0.60        4.4:1     3.6:1
  accent     hsl(73, 60%, 62%)    #bfd864  0.84        1.6:1     9.9:1
  closest pair: normal vision 28.4, protanopia 8.2, deuteranopia 14.1, tritanopia 28.7
  checks: primary as text on white pass (6.7:1, needs 4.5); colours apart pass (8.2, needs 8)

C. Dusty mauve secondary (the green accent too bright)
  role       HSL                  hex      perceived L on white  dark text on it
  primary    hsl(193, 70%, 28%)   #156479  0.47        6.7:1     2.4:1
  secondary  hsl(313, 15%, 60%)   #a88aa2  0.67        3.1:1     5.1:1
  accent     hsl(73, 60%, 62%)    #bfd864  0.84        1.6:1     9.9:1
  closest pair: normal vision 22.8, protanopia 16.2, deuteranopia 20.8, tritanopia 18.2
  checks: primary as text on white pass (6.7:1, needs 4.5); colours apart pass (16.2, needs 8)

D. Muted sage accent (in use: the organisation's avatar)
  role       HSL                  hex      perceived L on white  dark text on it
  primary    hsl(193, 70%, 28%)   #156479  0.47        6.7:1     2.4:1
  secondary  hsl(313, 15%, 60%)   #a88aa2  0.67        3.1:1     5.1:1
  accent     hsl(73, 35%, 62%)    #b1c07c  0.78        2.0:1     8.0:1
  closest pair: normal vision 17.5, protanopia 16.2, deuteranopia 15.2, tritanopia 12.2
  checks: primary as text on white pass (6.7:1, needs 4.5); colours apart pass (12.2, needs 8)

D, quieter accent: #afbb81 hsl(73, 30%, 62%); closest pair 11.1
```

## Open questions

- **Dark backgrounds.** The primary is too dark for text on a dark background: 2.8:1 on GitHub's `#0d1117`. A dark theme needs its own lightness steps from the same three hues, checked the same way.
- **shint's green.** The logo's green, `#44a23f`, is at about 117°, outside the three hues. It stays shint's own colour, or it moves into the palette.
- **The projects.** shint and the other projects may take it up later - their sites, social cards and pictures - each as its own decision.
