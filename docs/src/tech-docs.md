---
title: This documentation
lead: How the documentation site is built, hosted and maintained - one branch per release line, live through the site branch - and how to add or change a page.
description: How the shint documentation site is structured, built with docs/build.py, and published with GitHub Pages.
section: Technical
order: 9
nav: This documentation
---

## Structure

The site is plain static HTML served by GitHub Pages. There is no framework and no external service: no JavaScript build, no CDN, no web fonts.

```plain
docs/
├── build.py           the generator (Python 3, standard library only)
├── src/*.md           one Markdown source per page
├── assets/            style.css, site.js, the logo, icons and social card
└── *.html             generated pages - never edited by hand
ROADMAP.md, LIMITATIONS.md   beside docs/, on the same branch
```

Since v4.6.1 ([#171](https://github.com/dmartsapp/shint/issues/171)) this tree is a branch of its own for each release line, `docs/vX.Y`, with none of the app's code; the app's lines have no `docs/`. What a page needs from the app - `CHANGELOG.md`, `main.go`'s version, `go.mod`, `.github/scripts/downloads.py`, the profiles in `.profiling/`, the platform results - is read from the app checked out beside it, at its release tag ([Lines and going live](#lines-and-going-live)).

The generator turns each `docs/src/<name>.md` into `docs/<name>.html`, wraps it in the shared layout (top bar, sidebar, "On this page" list, previous/next links), and renders the app's `CHANGELOG.md` as the [Changelog](changelog.md) page - so the changelog has exactly one source of truth.

## Changing a page

On the line's docs branch - `docs/v4.7` for 4.7, `docs/v4.6` for 4.6 - with the app's line checked out beside it:

```bash
git switch docs/v4.7 && git pull --ff-only
$EDITOR docs/src/telnet.md
python3 docs/build.py --check   # every link and anchor resolves, every flag of the app is documented
git add docs && git commit && git push
```

A documentation change needs no version bump and no app tag - it is not a release. A push to `docs/vX.Y` runs only the light checks (spelling, Markdown, links) and changes nothing on the site: the line's pages go live through `site` ([Lines and going live](#lines-and-going-live)). **A page about something not released yet** waits on the line until its release is out. **A correction to what is published** is a commit on the line, then the same two pull requests. **A change both lines need** is two commits, one on each docs line.

`--check` exits non-zero if an internal link or `#anchor` is broken, **or a published-site URL** (`https://shint.dmarts.app/...`) in `readme.md`, `ROADMAP.md`, `LIMITATIONS.md`, `SECURITY.md`, `CHANGELOG.md` or a page source does not name a page that exists (and an anchor that exists on it). The last rule runs offline: the site is the repository root served as-is, so `.../shint/docs/install.html` must be `docs/install.html` in the repo. It was added after the README linked to `.../shint/install.html` (missing `/docs/`) and every link in that section returned 404 for a release without anything noticing. Use it as a pre-commit or release check.

The generator has its own tests, also standard-library only: `python3 docs/test_build.py`. They cover the URL check (including a regression test for exactly that README bug) and a few renderer rules.

## Page format

Each source starts with a small header, then Markdown:

```plain
---
title: telnet
lead: One-sentence summary shown under the title.
description: Text for search engines and link previews.
section: Commands
order: 1
nav: telnet
---

## First section
```

| Header key | Meaning |
|---|---|
| `title` | The page heading and browser title. |
| `lead` | The larger introductory sentence under the title. |
| `description` | The `<meta name="description">`. |
| `section` | Sidebar group: `Get started`, `Commands`, `Guides`, `Reference` or `Technical`. |
| `order` | Position within the group. |
| `nav` | The sidebar label, if different from `title`. |

The page title is drawn from the header, so the body starts at `##`. The Markdown is a deliberately small dialect:

| Write | To get |
|---|---|
| `## Heading`, `### Sub` | Section headings with anchors; they feed "On this page" |
| `- item`, `1. item` | Lists (nest by indenting) |
| `| a | b |` with a `|---|---|` row | A table |
| text between single backticks | Inline code |
| `**bold**`, `*italic*`, `[text](other.md#anchor)` | Bold, italic, and links (`.md` links become `.html`) |
| a fenced block with `bash`, `text`, `json`, `yaml`, `go`, `dockerfile` or `makefile` | A code block with a label, copy button and light syntax colouring; `text` colours log lines (`OK` green, `ERROR` red) |
| `:::note Title` ... `:::` (also `tip`, `warning`) | A callout box |
| `:::html` ... `:::` | Raw HTML, for the home-page cards and the diagrams |
| `:::downloads \{{version}}` ... `:::` | The [Install](install.md#download) page's Download table: every binary and package of that release, the same table as the README's and the release page's, and the four files with the rest - from `.github/scripts/downloads.py`. `assets/downloads.js` marks the reader's system. |
| `:::performance` ... `:::` | The [Performance](tech-performance.md) page's charts: `build.py` reads every committed run in `.profiling/` (never `dev/`) and embeds it as JSON, which `assets/performance.js` draws, with a plain table for readers without JavaScript. A new run changes the page, so it is rebuilt like any other |

### Adding a page

1. Create `docs/src/<name>.md` with the header above.
2. Run `python3 docs/build.py`. The page appears in the sidebar automatically, ordered by `section` and `order`.
3. Link to it from wherever it belongs, using `[text](<name>.md)`.

## Writing guidelines

- **Real output only.** Examples show output from the real binary, copied verbatim - never typed by hand. If behaviour changes, regenerate the example.
- **Plain language first.** The user-facing pages explain what and why before how; technical detail lives in the Technical section.
- **Every claim checkable.** State versions, defaults and limits exactly as the code has them, and link to the page that goes deeper.
- **The README stays short.** What shint is, why it exists and how to get it, then links: here, `LIMITATIONS.md`, `ROADMAP.md`, `SECURITY.md`, the changelog. Detail belongs on this site.

## Lines and going live

Since v4.6.1 the site has a page set for each supported line, at most two: **`/docs/`** is the newest line, **`/docs/v4.6/`** the line before. A version menu on every page lists them, and the older line's pages say which version is the newest. When a new minor comes out, the line before moves from `/docs/` to `/docs/vX.Y/`; when a line's support ends - 4.6's at v4.8.0 - its pages go.

Pages reach the site by two pull requests, each checked and approved, as a pull request into a release line is:

| Step | How | Checks |
|---|---|---|
| Write | Commits on the line's docs branch, `docs/v4.7` or `docs/v4.6` ([Changing a page](#changing-a-page)) | The light checks on a push: spelling, Markdown, links. Nothing goes live |
| Into the site | `make site LINE=4.7`: a branch `site/v4.7-<date>` off `site`, with the line's pages built against its newest release - the app checked out at that tag - into the line's folder, and a pull request into `site` | The site's checks (below), then **Approve** |
| Live | A pull request from `site` into `main`; merging it publishes | The same checks, then **Approve** |

**`site`** is the branch the site is made on: `main` as it is, plus the built pages of each live line. `make site` first merges `main` into it if `main` moved - a newest line's release - so the pull request into `main` changes only the site. The site's checks build each line's folder again from the sources its commit names - the docs branch's commit and the app's tag - and compare; check every link and anchor; and check, against the app built at that tag, that every command and flag in its `--help` is documented. A pull request into `site` comes only from a `site/*` branch, one into `main` only from `site`, and neither may change anything but the site's files.

**Only released pages go live.** `make site` builds a line against its newest release, and refuses a line that has none: the pages for v4.7.0 wait on `docs/v4.7` until v4.7.0 is out. The version the pages show is that release's. `make release` reminds me to bring the docs in once a release is out ([Step 6](tech-release.md#step-6-afterwards)).

## Hosting

GitHub Pages serves the site from `main`, folder `/`, as it always has. Two small files at the repository root make that work for a site under `docs/`: **`.nojekyll`**, so Pages serves the files exactly as they are instead of running Jekyll over them, and **`index.html`**, which sends `https://shint.dmarts.app/` to `docs/`. A merge into `main` runs GitHub's own `pages-build-deployment`, and the change is live within a minute or two.

Nothing on `main` builds the site: it arrives built, through `site`, which is why the generated HTML is committed there and on `main` and nowhere else. A pull request's checks show only on the pull request, so one that fails, or is never merged, leaves `main` and its status as they are.
