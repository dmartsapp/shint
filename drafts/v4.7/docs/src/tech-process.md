---
title: The whole process
lead: How a change becomes a release, and how the documentation goes live - every branch, pull request, check, approval and tag, in order, and who does each.
description: shint's development, release and documentation process from start to end - release lines, pull requests, checks, approvals, the rc and final runs, and publishing the docs.
section: Technical
order: 0
nav: The whole process
---

## In one picture

Since v4.6.1 ([#171](https://github.com/dmartsapp/shint/issues/171)) there are two roads into `main`, one for the app and one for the documentation, and nothing reaches `main` any other way:

```text
THE APP                                                  THE DOCUMENTATION

dev/vX.Y.Z/<topic>                                       dev/docs/<topic>
  |  pull request: Branch and files, make check,           |  pull request: Branch and files,
  |  govulncheck, go test (Windows), then Approve          |  Build and check, then Approve
  v                                                        v
release/vX.Y   one line: x.y.0 and every patch           docs   every line's pages, the Project
  |                                                        |      pages, the Git book
  |  make release, on my machine: stamp, profile,          |
  |  make attest, test-live, release-check                 |
  |  "Release vX.Y.Z?"                                     |
  v                                                        |
vX.Y.Z-rc.N  ->  the rc run: everything built,             |
  |              Gate 1: the pre-release                   |
  |  "Release vX.Y.Z from vX.Y.Z-rc.N?"                    |
  v                                                        |
vX.Y.Z       ->  the final run: Gate 2, then the rc's      |
  |              files published - nothing rebuilt         |
  v                                                        v
main   the newest line, merged in at its release;   <-  pull request from docs: the same checks,
       the README, one row per line;                     then Approve; merging it publishes
       GitHub Pages serves the site from here
```

Every arrow is either a pull request, with checks and my approval, or a tag that `make release` pushes after asking me; each run's gate waits for my approval on GitHub.

## Who does what

| Step | Done by |
|---|---|
| Write a change - code, tests, a page | me, or anyone, on a `dev/` branch |
| The checks of a pull request | GitHub Actions, on the pull request only - never on `main` |
| **Approve** a pull request, then merge it with a merge commit | me |
| `make release`: stamp, profile, sign the check report, push the tags | me, on my machine, with my key |
| **Gate 1** and **Gate 2** | me, on GitHub |
| Build, attest, publish: binaries, images, packages, Homebrew, winget, the README row | the rc run and the final run |
| Publish the documentation: the pull request from `docs` into `main` | me |

## Branches and tags

| Branch | Holds | Changes by |
|---|---|---|
| `dev/vX.Y.Z/<topic>` | work towards one release | pushes - nothing runs |
| `release/vX.Y` | one line: x.y.0 and every patch | pull requests from `dev/vX.Y.Z/*` and Dependabot; `make release` |
| `dev/docs/<topic>` | a change to the documentation | pushes - nothing runs |
| `docs` | all the documentation | pull requests from `dev/docs/*` |
| `main` | the newest line's code, the README, the published site | the newest line's merge at each release; the pull request from `docs`; the final runs' README rows |

| Tag | Goes on | Starts |
|---|---|---|
| `vX.Y.Z-rc.N` | the stamped release commit of `release/vX.Y` | the rc run - `make release` pushes it |
| `vX.Y.Z` | the commit of its newest rc, once it is a pre-release | the final run - `make release` pushes it, after asking |
| `dev-vX.Y.Z-<label>` | a commit of `dev/vX.Y.Z/<topic>` | nothing - a marker |

**At most three lines are open: two supported and one in development.** The next minor opens only when the one before it is released and the oldest is retired:

| Stage | In development | Supported |
|---|---|---|
| Now | 4.7 | 4.6 |
| v4.7.0 is out, then 4.8 opens | 4.8 | 4.7, 4.6 |
| v4.8.0 is out: 4.6 is [retired](#retire-a-line) | none | 4.8, 4.7 |

The details: [Branches and cadence](tech-release.md#branches-and-cadence), [The tag rules](tech-ci.md#the-tag-rules).

## Develop: a change to the app

1. **Find the line and its open version.** A fix for 4.7 goes into `release/v4.7`; its open version is the first `## vX.Y.Z - unreleased` heading of that line's `CHANGELOG.md` - say v4.7.1.
2. **Branch from the line**, named for that version:

   ```bash
   git fetch origin
   git switch -c dev/v4.7.1/<topic> origin/release/v4.7
   ```

3. **Make the change**, with its tests, its changelog entry under `## v4.7.1 - unreleased`, and the working page, `branch_readme.md`, kept current. `make check` must pass.
4. **Open the pull request into the line:**

   ```bash
   git push -u origin dev/v4.7.1/<topic>
   gh pr create --base release/v4.7 --fill
   ```

5. **The checks run, then Approve waits for me**; once approved, merge it with a merge commit. A new push starts the checks again.
6. **The documentation for it** goes in by its own road: a pull request into `docs` - into `drafts/` while the release is not out ([below](#publish-the-documentation)).
7. **A fix the older line needs too** - a hotfix or a security fix - goes into the newest line first, so an upgrade never brings an old bug back. It is then a second pull request: the same commits cherry-picked (`git cherry-pick -x`) onto `dev/v4.6.2/<topic>` from `release/v4.6`, into `release/v4.6`. An urgent one may go into the older line first, but the newer line must have it before its next release.

Every step, with what the checks refuse: [Getting work into a line](tech-ci.md#getting-work-into-a-line-a-practical-checklist) and [The checks of a pull request](tech-ci.md#the-checks-of-a-pull-request).

## Release

On the line, when I decide:

```bash
make release VERSION=4.7.1
```

1. **On my machine:** the version and today's date stamped, the working page moved to `releases/v4.7.1.md`, the profile and the coverage, the release commit; then `make attest` - the whole `make check`, signed - `make test-live` and `make release-check`.
2. **First question - "Release v4.7.1?"** `y` pushes the release commit to the line and the tag `v4.7.1-rc.1`. The **rc run** checks it is stamped, attested and on its line, builds everything and drafts the release, then waits at **Gate 1**. I look at the draft and approve `rc`: it becomes the pre-release.
3. **Second question - "Release v4.7.1 from v4.7.1-rc.1?"**, once I have tested the pre-release. `y` pushes the tag `v4.7.1` on the rc's commit. The **final run** checks it, waits at **Gate 2**; I approve `release`, and it publishes the rc's own files: the release, the image tags, the packages - and, for the newest line, Latest, `:latest`, Homebrew and winget - and writes the line's README row on `main`.
4. **Afterwards:** for the newest line, the line is merged into `main`; the line opens its next version; the milestone is closed; and a reminder to publish the docs.

A rejected rc, or a failed build, leaves the line as it is; the fix comes in by pull request, and the next `make release` stamps again and pushes the next rc. Every step, and what to do when it stops: [Making a release](tech-release.md#making-a-release); the runs themselves: [The release workflow](tech-ci.md#the-release-workflow).

A new minor starts its line once, on the first day of its cycle: `make release-start VERSION=4.8.0` ([Step 1](tech-release.md#step-1-a-new-minor-only-start-its-line-the-first-day-of-its-cycle)).

## Publish the documentation

1. A branch `dev/docs/<topic>` from `docs`; edit the sources - `docs/src/` for the released line, `drafts/v4.7/docs/src/` for the line not released yet, both for a change both need.
2. `python3 .github/scripts/docs-site.py build`, then look at the pages.
3. A pull request into `docs`: **Branch and files**, **Build and check**, then **Approve**; merge with a merge commit. Accepted - not live yet.
4. A pull request from `docs` into `main`: the same checks, **Approve**, a merge commit. Published: GitHub Pages serves it within a minute or two.

Every step, with the commands and what to do when a check fails: [Publishing the docs, step by step](tech-docs.md#publishing-the-docs-step-by-step).

The version is a folder on `docs`, not a branch:

| Version | Now | Once v4.7.0 is out |
|---|---|---|
| 4.6 | `docs/src/` | `docs/v4.6/src/` |
| 4.7 | `drafts/v4.7/docs/src/` | `docs/src/` |

Publishing sends everything on `docs` live, so a page about something not released yet stays in `drafts/`, or its pull request stays open until the release is out.

## Retire a line

The release of v4.8.0 ends 4.6's support. Then, in this order:

1. List what was merged into `release/v4.6` and never released, and decide whether it needs a last patch.
2. A pull request into `docs` removes `docs/v4.6/` and updates [Supported versions](supported-versions.md).
3. Delete its `dev/` branches, then `release/v4.6`.

The tags keep every release, its source, its downloads and `go install`. If the line is ever needed again, it is made again from its last tag.

## What is waiting for me

Every morning the [daily check](tech-ci.md#the-daily-vulnerability-check) posts to Slack what waits: pull requests and what each one waits for, runs at a gate, changes merged and not released, failures on `main`, branches to delete and actions to update. When nothing waits, it says so in one line.

## What holds it together

Settings on GitHub, so that the process is not only a habit:

| Setting | What it holds |
|---|---|
| Environment `pull-request` | the **Approve** job of every pull request waits for me |
| Environment `rc` (tags `v*-rc.*`) | Gate 1; no other ref can reach it |
| Environment `release` (tags `v*.*.*`) | Gate 2 |
| Ruleset "release lines", on `release/*` | no deleting, no force-push, a pull request with its five checks, Approve included |
| Ruleset "docs", on `docs` | the same, with the docs' three checks |
| Ruleset "release tags", on `v*` tags | only an admin creates, moves or deletes one |
| Ruleset `protect_mother`, on `main` | no deleting, no force-push |
| The pre-push hook (`make hooks`) | a tag that does not fit its branch never leaves my machine |

I can bypass a ruleset as an admin - `make release` does, to push its release commit - and GitHub records every bypass. A pull request is merged with a **merge commit**, never squashed or rebased: the `docs` and `main` histories must stay joined.
