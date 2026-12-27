---
title: This documentation
lead: How the documentation site is built, hosted and maintained - all of it on one branch, docs, live by a pull request into main - and every step from a change to the live site.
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

Since v4.6.1 ([#171](https://github.com/dmartsapp/shint/issues/171)) this tree is on a branch of its own, `docs`, with the other line's pages, the wiki and the Git book, and none of the app's code; the app's lines have no `docs/`. What a page needs from the app - `CHANGELOG.md`, `main.go`'s version, `go.mod`, `.github/scripts/downloads.py`, the profiles in `.profiling/`, the platform results - is read from the app checked out beside it, at its release tag ([Lines and going live](#lines-and-going-live)).

The generator turns each `docs/src/<name>.md` into `docs/<name>.html`, wraps it in the shared layout (top bar, sidebar, "On this page" list, previous/next links), and renders the app's `CHANGELOG.md` as the [Changelog](changelog.md) page - so the changelog has exactly one source of truth.

In the sidebar, `Reference`, `Technical` and `Project` fold: the group of the page being read is open, and the browser remembers the others a reader opens. The page takes at most 80% of the window's width; on a small screen it takes all of it, and the sidebar moves behind the menu button.

## Changing a page

On a branch of `docs`, by pull request:

```bash
git fetch origin
git switch -c dev/docs/telnet-timeout origin/docs
$EDITOR docs/src/telnet.md              # and drafts/v4.7/docs/src/telnet.md, if 4.7 needs it too
python3 .github/scripts/docs-site.py build   # every folder, built against the release it documents
git add docs drafts && git commit
git push -u origin dev/docs/telnet-timeout
gh pr create --base docs --fill        # the docs' checks, then Approve
```

A documentation change needs no version bump and no app tag - it is not a release. Merging it into `docs` changes nothing on the site: the pages go live with the next pull request from `docs` into `main` - every step, with the commands, is in [Publishing the docs, step by step](#publishing-the-docs-step-by-step). **A page about something not released yet** waits in `drafts/` until its release is out. **A correction to what is published** is a pull request like any other. **A change both lines need** is one pull request that changes both folders.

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
| `section` | Sidebar group: `Get started`, `Commands`, `Guides`, `Reference`, `Technical` or `Project`. |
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

Since v4.6.1 all of shint's documentation is on one branch, **`docs`**: every supported line's pages, the wiki, the Git book, `ROADMAP.md` and `LIMITATIONS.md`. It holds documentation only, and it is the one place to change any of it.

| Path on `docs` | What | On the site |
|---|---|---|
| `docs/` | the newest released line's pages: the sources in `docs/src/`, the built pages beside them | `/docs/` |
| `docs/v4.6/` | the line before, once a newer line is released | `/docs/v4.6/` |
| `drafts/v4.7/` | a line that is not released yet | `/drafts/v4.7/docs/`, marked: a Draft banner on every page, `noindex`, linked from nowhere |
| `docs/src/`, section Project | the project's own pages - until December 2026 the GitHub wiki: decisions, supported versions, known issues, the project's history | [`/docs/project.html`](project.md) and the pages it lists |
| `docs/book/` | *Git, according to shint*, the PDF and its licence | `/docs/book/` |
| `ROADMAP.md`, `LIMITATIONS.md` | the roadmap and the limitations | on GitHub, beside the README |

At most two released lines are on the site, beside the drafts of the line in development. When a new minor is released, its drafts become `docs/` and the line before moves to `docs/v4.6/` - the Project pages stay in `docs/`; when a line's support ends - 4.6's at v4.8.0 - its folder goes. A version menu on every page lists the lines there, and the older line's pages say which version is the newest.

Changes reach the site by two pull requests, each checked and approved, as a pull request into a release line is:

| Step | How | Checks |
|---|---|---|
| Change | A branch `dev/docs/<topic>` from `docs`, and a pull request into `docs`. A fix both lines need changes both folders, in the same pull request | The docs' checks (below), then **Approve** |
| Live | A pull request from `docs` into `main`; merging it publishes | The same checks, then **Approve** |

The docs' checks - `python3 .github/scripts/docs-site.py check`, the same on my machine as in the pull request - build every line against its newest release - the app checked out at its tag, since the pages need its changelog, its version, its downloads and its profiles - and compare the result with what is committed; check every link and anchor; and check that every command and flag in that release's `--help` is documented. A pull request into `docs` may change only documentation, and one into `main` comes only from `docs`.

**Only released pages are the documentation.** A line's pages describe what its newest release does: a page about something not released yet waits in `drafts/`, or on its pull request, until the release is out, and the pull request into `main` is mine to time. GitHub Pages serves `main`'s whole tree, so `drafts/` is on the site too - deliberately, as a preview: `docs-site.py` builds every draft page with a banner ("Draft: shint 4.7 is not released yet", a link to the released pages) and `noindex`, so search engines leave it out, and no released page links to it. `make release` reminds me to publish the docs once a release is out ([Step 6](tech-release.md#step-6-afterwards)).

## Publishing the docs, step by step

Every change to the documentation - a typo, a new page, a Project page, the book - takes the same road, from a working copy to the live site, and nothing else writes to the site:

```text
your working copy
  -> dev/docs/<topic>            a branch of docs, pushed as often as you like; nothing runs
  -> pull request into docs      Branch and files, Build and check, then Approve - merge
  -> docs                        the documentation as it will go live; nothing is live yet
  -> pull request into main      the same checks, then Approve - merge
  -> main                        GitHub Pages publishes it within a minute or two
```

Merging into `docs` is "accepted"; merging into `main` is "published". The two can be minutes apart, or weeks: several pull requests into `docs` can go live together in one pull request into `main`.

### 1. Start a branch from docs

```bash
git fetch origin --tags
git switch -c dev/docs/<topic> origin/docs        # lower case, digits and . _ -: dev/docs/telnet-timeout
```

The name must start with `dev/docs/`: the guard refuses a pull request into `docs` from any other branch. Where the change goes:

| To change | Edit |
|---|---|
| A page of the released line (today 4.6) | `docs/src/<page>.md` |
| A page of the line not released yet (4.7) | `drafts/v4.7/docs/src/<page>.md` |
| Something both lines describe | both files, in the same pull request |
| A Project page - known issues, decisions, supported versions, ... | `docs/src/<page>.md`; its pictures in `docs/assets/project/` |
| The Git book | `docs/book/` (the PDF, its licence, its notes) and its page, `docs/src/git-book.md` |
| A new page | `docs/src/<name>.md`, with the header in [Page format](#page-format) |
| The roadmap, the limitations | `ROADMAP.md`, `LIMITATIONS.md`; their generated parts are written from the app's results, not by hand ([Generated parts of the README](tech-release.md#generated-parts-of-the-readme)) |

Only these paths may change: `docs/`, `drafts/`, `ROADMAP.md`, `LIMITATIONS.md` and the docs' own tool and workflow. A change to the app - its code, its README, its workflows - goes into its line instead ([Getting work into a line](tech-ci.md#getting-work-into-a-line-a-practical-checklist)).

### 2. Edit, build, look

```bash
$EDITOR docs/src/telnet.md
python3 .github/scripts/docs-site.py build    # every folder, built against the release it documents
python3 .github/scripts/docs-site.py check    # what the pull request will check
open docs/telnet.html                          # the page as the site shows it (xdg-open on Linux)
```

`build` writes the HTML of every folder: `docs/` against its line's newest release tag, `drafts/v4.7/` against `release/v4.7`. It needs `git`, `python3`, `go` - for the flag check - and the release tags, hence the `--tags` above. Never edit an `.html` file: it is overwritten, and the check refuses a page that is not what its source builds.

### 3. Commit and open the pull request into docs

```bash
git add docs drafts ROADMAP.md LIMITATIONS.md
git commit -m "Docs: telnet - what --timeout covers"
git push -u origin dev/docs/<topic>
gh pr create --base docs --fill
```

Commit the sources and the built pages together.

### 4. The checks, then my approval

| Check | It refuses | What to do |
|---|---|---|
| **Branch and files** | a branch not named `dev/docs/<topic>`; a file outside the documentation | rename the branch (a new pull request); move the app change to its line |
| **Build and check** | a page that is not what its source builds; a broken link or anchor; a command or flag of the release that no page documents; a failing test of the generator | run `docs-site.py build`, fix what it says, commit, push - the checks start again |
| **Approve** | - it waits for me | on the run's page: **Review deployments**, tick `pull-request`, **Approve and deploy** |

Then merge it - **Create a merge commit**, the only way (`gh pr merge <n> --merge --delete-branch`). Nothing is live yet.

### 5. Publish: the pull request from docs into main

```bash
gh pr create --base main --head docs --title "Docs: publish <what>" --fill
```

The same three checks run, on `main` with the documentation merged in; the guard takes a pull request into `main` only from `docs`, and only documentation. Approve, then merge it with **Create a merge commit** - never squash or rebase: a squashed copy is not in `docs`' history, and the next pull request would bring the same changes again, in conflict. Merged, GitHub's `pages-build-deployment` runs on `main`, and the site is live within a minute or two:

```bash
curl -sI https://shint.dmarts.app/docs/telnet.html | head -1     # HTTP/2 200
```

**When to publish.** Pages that describe released behaviour can go any time. A page about something not released yet - a new flag, a new step of the release - waits in `drafts/` (on the site only as a marked draft), or stays in `docs` unpublished, until its release is out; `make release` reminds me at the end of a release. The pull request into `main` is mine to time.

### 6. When something goes wrong

- **A check fails:** fix it on the same branch and push; the run of the push before is cancelled.
- **A mistake went live:** a new pull request into `docs` with the fix, then publish again. Never force-push `docs` or `main`, or edit the documentation on `main` directly: the rulesets refuse a force-push, and an edit on `main` would conflict with the next publish.
- **`main` and `docs` conflict:** something changed a documentation path on `main` outside this road. Make `dev/docs/sync-main` from `docs`, bring the same change over by hand, and open a pull request into `docs`; `docs` never merges `main`, which would bring the app with it. `make release` keeps `main`'s documentation when it merges a line into `main`, so a release never does this.

### 7. A new minor

When a minor is released, its drafts become the site, in one pull request into `docs`: `docs/`'s line pages move to `docs/v4.6/`, the Project pages, the book and `docs/assets/project/` stay in `docs/`, and `drafts/v4.7/docs/` becomes `docs/` with `drafts/v4.7/ROADMAP.md` and `LIMITATIONS.md` at the top. `docs-site.py check` then builds `docs/` against v4.7.0 and `docs/v4.6/` against the newest v4.6.x. When a line's support ends - 4.6's at v4.8.0 - its folder is removed the same way. A new minor's drafts, `drafts/v4.8/`, come in by pull request when its line starts.

## Hosting

GitHub Pages serves the site from `main`, folder `/`, as it always has. Two small files at the repository root make that work for a site under `docs/`: **`.nojekyll`**, so Pages serves the files exactly as they are instead of running Jekyll over them, and **`index.html`**, which sends `https://shint.dmarts.app/` to `docs/`. A merge into `main` runs GitHub's own `pages-build-deployment`, and the change is live within a minute or two.

Nothing on `main` builds the site: it arrives built, from `docs`, which is why the generated HTML is committed. A pull request's checks show only on the pull request, so one that fails, or is never merged, leaves `main` and its status as they are.
