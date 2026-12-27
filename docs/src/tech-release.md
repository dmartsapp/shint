---
title: Releases and tagging
lead: The philosophy behind shint's versions and tags, what v4.6.0 and v4.6.1 changed in how a release is made, how a release is made on its line, how a change is made and what it sets off, and how the version string gets into every kind of build.
description: Semantic versioning, tag format, release lines, make release-start and make release, commit-message conventions and recovery procedures for shint releases.
section: Technical
order: 6
nav: Releases and tagging
---

## Philosophy

For the whole road - develop, release, publish the docs - on one page, see [The whole process](tech-process.md). A release is one specific thing: a `vX.Y.Z` tag. An ordinary merge into a release line is not a release by itself - see [Getting work into a line](tech-ci.md#getting-work-into-a-line-a-practical-checklist) for that everyday case; everything below is about the tag. **To make a release, follow [Making a release](#making-a-release)**: one command on its line, step by step.

**A tag is a release, and a release is forever.** The tag `vX.Y.Z` exists only for a release that went out: a release candidate's tag, `vX.Y.Z-rc.N`, starts the rc run, which builds everything ([CI/CD workflows](tech-ci.md)); `vX.Y.Z` is made on the rc's commit only once that rc is a pre-release, and it starts the final run, which publishes the binaries, the packages and the container images under that version. People download those files and pull those images, so a published tag is treated as **immutable**. It is never moved, deleted or re-pushed. If something is wrong, the answer is a new, higher version.

**Versions describe what users experience**, following [semantic versioning](https://semver.org):

| Bump | When | Examples from this project |
|---|---|---|
| **Major** (`v4.0.0`) | A change in how existing commands behave broadly enough that scripts and habits may notice | v4.0.0 made every command dual-stack (IPv4 *and* IPv6) - the same command now tests more addresses |
| **Minor** (`v3.1.0`) | A new capability, existing behaviour intact | v3.1.0 added `listen http` |
| **Patch** (`v4.0.2`) | Fixes, measurement corrections, documentation | v4.0.1 per-request listener metrics; v4.0.2 wire-accurate byte counts; v4.0.3 timeout fixes, exit status, progress output, this documentation; v4.0.4 `ping` timeout and payload size, the tag-only release pipeline |

When a patch changes something a script could observe (v4.0.3's exit status is the example), the changelog says so plainly and in bold, rather than the version pretending it did not happen.

**The tag message and the release commit carry the story.** A tag is annotated, with a message of the form `vX.Y.Z: one-line summary` followed by the changelog, and the commit it points at carries the changelog too. `make release` writes the commit from `CHANGELOG.md`, and makes the tag from the same two once the rc is a pre-release; the GitHub release notes are the changelog's section for the tag.

**Built whole, approved twice, then published.** A release is built and checked as a release candidate, `vX.Y.Z-rc.N`, before anything is published; I approve the rc as a pre-release in its run, and then the release in a run of its own ([The approval gates](tech-ci.md#the-approval-gates)): no one sees a half-made release, and the tag `vX.Y.Z` only exists for a release that went out.

## What v4.6.0 changed

v4.6.0 is the first release made the way this page describes. Up to v4.5.2, `make release` pushed the final tag and `main` together, and the tag's run built and published at once, with nothing between. What changed, and where it is described:

| | Up to v4.5.2 | From v4.6.0 |
|---|---|---|
| What starts the run | The final tag `vX.Y.Z`, pushed by `make release` from my machine | A release candidate's tag, `vX.Y.Z-rc.N`, pushed by `make release` ([Tag format](#tag-format)) |
| Approval | None: the tag published | **Gate 1** publishes the rc as a pre-release; **Gate 2** publishes the release ([The approval gates](tech-ci.md#the-approval-gates)) |
| The final tag | Made on my machine | Made by the run after Gate 2, on the rc's commit; its tagger is `github-actions[bot]` |
| `main` | Pushed with the tag | Moved only once the release is out, a fast-forward to the release commit |
| A failed build | Cost a version: v4.5.1 became v4.5.2 | Costs nothing: the release commit comes off, and the next rc builds again ([When a release goes wrong](#when-a-release-goes-wrong)) |
| Container images | Built in their own jobs, tagged as they were pushed | The release binary itself, pushed by digest, tagged only after Gate 2 ([The container images](tech-ci.md#the-container-images)) |
| Release files | Every file on its own: the binaries, the packages, their checksums, SBOMs and scan reports | The binaries and packages with their checksums, and the rest in four files: `SHA256SUMS`, `shint.intoto.jsonl`, `shint.sboms.zip`, `shint.reports.zip` ([The release files](tech-ci.md#the-release-files)) |
| Assurance | By hand, after the release | In the run: the rc's report before Gate 2, the release's after it is published, posted under its announcement ([Release assurance](#release-assurance)) |
| Release notes | The changelog's section | Also, for a patch, its minor's changes; and a **Downloads** section - the table, then the commands for each way in - from `.github/scripts/downloads.py`, the same as the README's and the Install page's ([Changing something](#changing-something-where-to-edit-and-what-follows)) |
| Install channels | Docker; from v4.5.0 also Homebrew, apt and dnf | The same, and zypper from the same rpm repository; winget once Microsoft lists shint |
| The README | Long, kept partly by hand, with a workflow job that proposed changes after a release | Short; `LIMITATIONS.md` and `ROADMAP.md` beside it; its install section generated; no workflow touches it ([Generated parts of the README](#generated-parts-of-the-readme)) |
| Cadence | A release every two weeks | From v4.7.0, a feature release every three months and fixes as soon as they are ready, with hotfixes and security fixes also for the minor before ([Branches and cadence](#branches-and-cadence)) |
| The pipeline | Changed with every release | Frozen after v4.6.0 ([The release pipeline is frozen](#the-release-pipeline-is-frozen)) |

## What v4.6.1 changed

v4.6.1 is the first release made on a **release line** ([#171](https://github.com/dmartsapp/shint/issues/171)). Up to v4.6.0 every release had a branch of its own, cut from `main`, and `main` was fast-forwarded to it. Since two minors are supported at once ([Branches and cadence](#branches-and-cadence)), the older one needs a branch that lives as long as its support, and its patches cannot move `main`. What changed, and where it is described:

| | Up to v4.6.0 | From v4.6.1 |
|---|---|---|
| Branches | `release/vX.Y.Z`, one per release, cut from `main` | `release/vX.Y`, one per minor - its x.y.0 and every patch after it; work comes in by pull request from `dev/vX.Y.Z/<topic>` ([Branches and cadence](#branches-and-cadence)) |
| Checks | Check, on every push to `main` | [The checks of a pull request](tech-ci.md#the-checks-of-a-pull-request) into a line, ending in my approval; nothing runs on `main` |
| The run | One run, from the rc tag to the release, with both gates in it | Two: the **rc run** on `vX.Y.Z-rc.N` builds everything and ends at Gate 1, the pre-release; the **final run** on `vX.Y.Z` is Gate 2 and publishes the rc's own files - nothing is built again ([The release workflow](tech-ci.md#the-release-workflow)) |
| The final tag | Made by the run after Gate 2, through GitHub's API | Made by `make release` on my machine, after asking, on the approved rc's commit ([Tag format](#tag-format)) |
| Which tag goes where | Any tag could be pushed; only the run checked its own | [The tag rules](tech-ci.md#the-tag-rules): the pre-push hook and both runs refuse a tag that does not fit its branch |
| `main` | Fast-forwarded to every release | The newest line's code, merged in at each of its releases, and a README with one row per live line, which each final run writes ([README after a release](#readme-after-a-release)) |
| An older line | - | Its own patches, under its own names: `:X.Y`, `:X.Y.Z`, apt and dnf; never Latest, `:latest`, `:4`, Homebrew or winget |
| The documentation | `docs/` on every branch; the site deployed from `main` | One branch, `docs`, for all of it - both lines' pages, the wiki, the Git book; a change is a pull request into `docs`, and a pull request from `docs` into `main` publishes it; at most two lines on the site ([This documentation](tech-docs.md#lines-and-going-live)) |

## Making a release

A release is made on its line with **one command**, `make release`; a new minor also takes `make release-start`, once, on the first day of its cycle. Everything that used to be typed by hand - the version, the date, the order of the steps, both tags - is done by them, and `make release` can always be run again after it stops. The steps below use **v4.7.1**, a patch of the 4.7 line, and **v4.8.0** for a new minor; put your version in their place.

### Before your first release

Once per machine, check that you have what `make release` uses:

```bash
gh auth status          # logged in to GitHub as an admin of dmartsapp/shint
make check              # the local toolchain is complete: golangci-lint, govulncheck, actionlint, shellcheck, python3
make hooks              # the pre-push hook: the tag rules, and make attest before an rc tag
```

and that your SSH public key is in `.github/allowed_signers`: `make attest` signs the check report with it ([the signed local check report](tech-ci.md#the-signed-local-check-report)), and may ask for the key's passphrase.

### Step 1 - a new minor only: start its line (the first day of its cycle)

```bash
git switch main && git pull --ff-only
make release-start VERSION=4.8.0
```

It makes and pushes **`release/v4.8`** from the newest release, with a `## v4.8.0 - unreleased` heading at the top of `CHANGELOG.md` and the line's working page, `branch_readme.md`, made from a template with the milestone's link and due date and a **To do** checklist, and opens 4.8's pages on `docs`, `drafts/v4.8/`, from the newest line's, by pull request. On `main` it adds the line to `dependabot.yml`. It is the only time `release-start` is needed.

**A patch needs no step 1.** A line always has its next version open: publishing v4.7.0 opened `## v4.7.1 - unreleased` and a fresh working page on `release/v4.7`.

### Step 2 - do the work

Every change reaches the line as a pull request, from a branch named for the version it goes into:

```bash
git fetch origin
git switch -c dev/v4.7.1/fix-web origin/release/v4.7
# ... commit; push as often as you like - a dev branch runs nothing
git push -u origin dev/v4.7.1/fix-web
gh pr create --base release/v4.7 --fill
```

1. **The name says where it goes:** `dev/vX.Y.Z/<topic>`, X.Y the line's and Z its open version. The [guard](tech-ci.md#the-checks-of-a-pull-request) refuses any other name, and any change to `README.md`, which is `main`'s alone.
2. **Add its changelog entry** under `## v4.7.1 - unreleased` in `CHANGELOG.md`, in the same pull request: one bullet, its first sentence in bold, saying what changed for users (and, in bold, if it is something a script could notice). Leave the heading as `unreleased` - the date is stamped on release day, never typed.
3. **Keep the working page current**, in the same pull request: `branch_readme.md`'s targets, bugs and other changes, with their issues and commits, and its **To do** list - add what is left to do, check items off (`- [x]`) as they are done. `make release` will not publish while an item is unchecked: an item that will not make it goes to an issue on a later milestone instead.
4. **The checks run, then wait for me:** Branch and files, `make check`, govulncheck and the Go tests on Windows, then **Approve**, in the environment `pull-request`. Once they pass, approve it on the run's page (**Review deployments**, tick `pull-request`, **Approve and deploy**), and merge. A new push to the pull request starts them again. See [Getting work into a line](tech-ci.md#getting-work-into-a-line-a-practical-checklist).

**A fix both supported lines need** is two pull requests: one into the newest line, then the same commits cherry-picked (`git cherry-pick -x`) onto `dev/v4.6.2/<topic>`, made from `release/v4.6`, and pulled into `release/v4.6` - only a hotfix or a security fix, and only when it applies without being rewritten ([Branches and cadence](#branches-and-cadence)). A fix made first on the older line goes up the same way.

Before release day, fill in the working page's **`Summary:`** line - one plain-language sentence about the release, which becomes its row in the roadmap - and **`Includes:`** if another release is folded into this one (for example `Includes: v4.5.0`).

### Step 3 - rehearse (optional, the day before)

```bash
make release VERSION=4.7.1 DRY_RUN=1
```

It runs everything up to the first question in a throw-away clone, with pushing disabled, and prints what would be published - and, instead of stopping on them, the to-dos that are still open (a real `make release` stops on those). Read it; the last lines say where the clone is, to look at or delete.

### Step 4 - release

```bash
make release VERSION=4.7.1
```

From any branch of a clean checkout: it switches to `release/v4.7`, the line of 4.7.1 (made from origin's if this clone has none), brings it up to date with origin's and carries on from there; it stops if the two have diverged, and refuses a version that is not the line's open one. On `release/v4.7` itself, `make release` alone does the same without switching.

What you will see, in order:

1. **`==> stamp`, `==> profile`, `==> the release commit`** - for an x.y.0 only, first a check that the newest release of the line below is in this line: v4.8.0 needs the last v4.7.x merged in (`release-check` says which), which is what lets the line merge into `main` cleanly. Then the version, today's date and the changelog heading stamped; the working page moved to `releases/v4.7.1.md`; `main`'s README copied in as it is; the stamped tree [profiled](tech-testing.md#profiling) into `.profiling/v4.7.1/`; its [test coverage](tech-coverage.md) measured (`make coverage`); the release commit made, with the profile and the coverage in it. About five minutes, nearly all of it the profile - the first time: `make release` keeps the last profile in `.git/profile-cache/`, and the next rc whose Go code (`*.go`, `go.mod`, `go.sum`) is the same, byte for byte, gets it back instead of measuring again; it says so. `RELEASE_PROFILE_AGAIN=1 make release` measures anyway.
2. **`==> checks on the release commit`** - `make attest` (the whole `make check`, signed), `make test-live` and `make release-check`. A few minutes; this is where it may ask for your SSH key's passphrase.
3. **`==> ready to publish v4.7.1`** - the commit, the date, the summary, the changelog's entries, and any issues still open on the milestone. Then the first question:

   ```text
   Release v4.7.1? This pushes the release commit to release/v4.7 and the next release-candidate tag (v4.7.1-rc.N), which starts the rc run: it builds everything, then waits at Gate 1 (the rc pre-release) for your approval on GitHub. Nothing is published before Gate 1. [y/N]
   ```

   Answer **`y`** to go on. Anything else stops with nothing pushed.
4. **`==> the release candidate`** - the release commit is pushed to `release/v4.7` (as an admin, past the line's ruleset; GitHub records the bypass), then the tag `v4.7.1-rc.1` (the next number, if earlier rcs exist) is made on it and pushed, and the rc run starts. Its guard checks the commit - stamped, attested, on `release/v4.7`, `v4.7.1` not yet made - then it builds and checks everything - the binaries, the packages, the images - and makes the rc's GitHub release as a **draft**, publishing nothing. About five minutes.
5. **`==> built - waiting at Gate 1 (rc): publish v4.7.1-rc.1 as a pre-release`** - it prints the draft's link and the run's, and waits:

   ```text
     the draft:   https://github.com/dmartsapp/shint/releases/tag/untagged-...
     approve it:  https://github.com/dmartsapp/shint/actions/runs/...  >  Review deployments  >  rc  >  Approve and deploy
   ```

   **Look at the draft** - its notes, its files - and approve on GitHub (the run's page, **Review deployments**, tick `rc`, **Approve and deploy**), or with GitHub's mobile app. The draft becomes the pre-release `v4.7.1-rc.1`; the rc run writes the rc's assurance report and its build record, and ends. To stop instead, **Reject** - nothing is published.
6. **`==> v4.7.1-rc.1 is a pre-release`** - test it as long as you need; `make release` can be stopped here and run again later. Then the second question:

   ```text
   Release v4.7.1 from v4.7.1-rc.1? This pushes the tag v4.7.1 on the rc's commit, which starts the final run: it waits at Gate 2 for your approval, then publishes the rc's files - nothing is built again. [y/N]
   ```

   **`y`** makes the annotated tag `v4.7.1` - `v4.7.1: <Summary>` and the changelog - on the rc's commit and pushes it. The final run starts; its guard (`verify-final.py`) checks that the tag is on the newest rc's commit and that the rc's run passed Gate 1.
7. **`==> waiting at Gate 2 (final): release v4.7.1 from v4.7.1-rc.1`** - approve `release` on the final run's page, the same way. Only then is the release published: created from the rc's files and the notes the rc run wrote, the rc's pre-release deleted (its tag stays), the images given their tags, and the packages updated - on the newest line also GitHub's Latest, `:latest`, `:4`, Homebrew and winget; on an older line only its own names, apt and dnf. About two minutes. **Reject** instead and nothing is published; the tag `v4.7.1` then stays with no release on it ([Tag format](#tag-format) says what to do).
8. **`==> main`** - for the newest line, `release/v4.7` is merged into `main` (`main`'s README wins) and pushed; an older line's release leaves `main` alone. Either way the final run has written the line's row in `main`'s README. Then the line's next version is opened - `## v4.7.2 - unreleased` and a fresh working page - and pushed to `release/v4.7`.
9. **`==> v4.7.1 is released`** - every job's result printed, the binaries counted - each with its checksum and its two SBOMs - the images' SBOMs and Grype reports and the govulncheck report looked for, this machine's binary downloaded and its checksum, attestation and `--version` checked, the milestone closed, and a reminder to publish the docs. Done.

`make release` can be stopped (Ctrl+C) at either question, or while it waits at a gate: the run keeps waiting, and approving on GitHub goes on all the same; run `make release` again on the line - it finds the rc tag, or the release tag, on the release commit, follows its run, and carries on from there.

**A rejection, or a failed build, leaves the line as it is.** The release commit stays on `release/v4.7` - a line is never rewound - and `make release` stops with `... was not released`. The fix comes in by pull request like any other change; then `make release` stamps again on top of it and pushes the next rc, `v4.7.1-rc.2`, with its own run, draft and gate. An rc tag is never reused or moved.

### Step 5 - if it stops

It prints `release: STOPPED - ` and the reason. Fix what it says and run `make release` again: it recognises what is already done and carries on.

| It stopped at | What it means | What to do |
|---|---|---|
| `the working tree has uncommitted changes` | Something is not committed | Commit it on a dev branch and pull it in, or `git stash`; then `make release` |
| `there is no release/v4.7` | The version is wrong, or the line was never started | Check the version; a new minor starts with `make release-start VERSION=4.8.0` |
| `is not the line's open version` | The line has another version open (`## v4.7.2 - unreleased`, say) | Use that version |
| `have diverged` | This clone's `release/v4.7` and origin's both have commits the other lacks | Look at both (`git log --oneline --left-right release/v4.7...origin/release/v4.7`); keep origin's (`git reset --hard origin/release/v4.7` once your own commits are on a dev branch), `make release` |
| `has no 'Summary:' line` | The working page has no summary | Add it in a pull request, then `make release` |
| `to-do item(s) in branch_readme.md are still open` | Something on the **To do** list is not checked off | Finish it and check it off (`- [x]`), or move it to an issue on a later milestone; by pull request, then `make release` |
| `has no entries yet`, or `says '...', not 'unreleased'` | The changelog section is empty, or its heading was dated by hand | Add the entries / put the heading back to `## v4.7.1 - unreleased`, by pull request, then `make release` |
| `the newest release of the line below is not in here` (an x.y.0) | v4.8.0, but the last v4.7.x is not merged into `release/v4.8` | Merge it in by pull request (`dev/v4.8.0/merge-v4.7.N`), then `make release` |
| `The stamping was undone` | `make profile` failed, or wrote no run | Nothing was committed or pushed, and the line is as it was. Fix, `make release` |
| `failed. The release commit was taken back off` | `make attest`, `make test-live` or `make release-check` failed | Nothing was pushed: the release commit was only on this machine. Fix it by pull request, `make release` |
| You answered anything but `y` | - | At the first question nothing was pushed; at the second the rc stays a pre-release. `make release` again when ready (it asks again) |
| `ended '...' and vX.Y.Z was not released` | The build or a guard failed, a gate was rejected, or `publish` did not run: the version is not used up | Read the run (its failure issue, or its guard's annotation, names the step). Fix it by pull request, and `make release`: it stamps again and pushes the next rc |
| `release/v4.7 does not merge cleanly into main` | The release is out, but `main` has commits of its own that conflict | Merge it into `main` by hand, `main`'s README winning, and push |
| `is published, but something above failed` | The release is public; a publish step, the asset count or the binary check failed | Re-run the failed jobs of the final run (**Re-run failed jobs**, or `gh run rerun <run-id> --failed`) - nothing is built again - then `make release` to check again. If the content is wrong, the answer is the next patch release |

### Step 6 - afterwards

Publish the docs once they describe the release: the pull request from `docs` into `main` ([This documentation](tech-docs.md#lines-and-going-live)). The line's README row on `main` and the milestone are already done, and `releases/v4.7.1.md` - the working page, moved there by the release commit - is the release's record on its line. The line has its next version open; the next release starts again at step 2.

### What `make release` does, stage by stage

| Stage | What happens | Reversible? |
|---|---|---|
| Preflight | A clean tree on the line; the version is the line's open one and its tag is free; the changelog section has entries and still says `unreleased`; the working page has a `Summary:` and nothing unchecked under **To do**; for an x.y.0, the newest release of the line below is in the line. The milestone's open issues are listed. | - |
| Stamp | `branch_readme.md` moves to `releases/vX.Y.Z.md`; the version and **today's date from the clock** go into `main.go`, the changelog heading and the page's title; `main`'s README is copied in as it is, so pkg.go.dev shows one. | yes |
| Profile | `make profile TAG=vX.Y.Z` on the stamped tree: runtime stats, profiles and the machine they were measured on, into `.profiling/vX.Y.Z/<time>/` ([Profiling](tech-testing.md#profiling)) - or, for a later rc with the same Go code, the earlier rc's run from `.git/profile-cache/`. A failure undoes the stamping. | yes |
| Release commit | Its message is generated from the changelog (see [Commit messages](#commit-messages)); the profile is part of it. | yes |
| Checks | [`make attest`](tech-ci.md#the-signed-local-check-report) - the whole `make check`, signed and attached to **this exact commit** - then `make test-live`, then `make release-check`. A failure takes the release commit back off: it was never pushed. | yes |
| **Release vX.Y.Z? [y/N]** | The summary of what is about to go out. | - |
| Release candidate | The release commit pushed to `release/vX.Y`; the annotated tag `vX.Y.Z-rc.N` (`vX.Y.Z-rc.N: a release candidate for vX.Y.Z`) made on it and pushed. The pre-push hook checks it against [the tag rules](tech-ci.md#the-tag-rules) and runs `make attest` if the report is missing. | the commit stays on the line; an rc number is used once |
| rc run | Everything built, checked and attested, the rc's release drafted, the images pushed by digest. It stops at Gate 1, and `make release` prints the draft and where to approve. | yes: nothing is published |
| **Gate 1** (on GitHub) | I look at the draft and approve the run's `rc` environment: the draft becomes the pre-release `vX.Y.Z-rc.N`; the rc's assurance report and build record are written. | the pre-release stays (it can be deleted) |
| **Release vX.Y.Z from vX.Y.Z-rc.N? [y/N]** | The second question, once the rc is a pre-release. | - |
| Release tag | The annotated tag `vX.Y.Z` - `vX.Y.Z: <Summary>` and the changelog - made on the rc's commit and pushed; the final run starts. | the tag stays; without a release on it, it is deleted before the next rc |
| **Gate 2** (on GitHub) | I approve the final run's `release` environment. It creates the release from the rc's files, tags the images, and updates the packages: on the newest line also Latest, `:latest`, `:4`, the tap and winget. | **no** |
| Main | For the newest line, the line merged into `main` (`main`'s README wins) and pushed; the final run writes the line's README row either way. Then the next version is opened on the line. | - |
| Verify | The run watched to the end, every job's result printed; the binaries counted against the previous release's, each checked for its checksum, and every package of the version and the four files with the rest (`SHA256SUMS`, `shint.intoto.jsonl`, `shint.sboms.zip`, `shint.reports.zip`; see [The release files](tech-ci.md#the-release-files)) looked for; this machine's binary downloaded and its checksum - beside it and in `SHA256SUMS` - its [attestation](install.md#verify-your-download), from GitHub and from `shint.intoto.jsonl`, and its `--version` checked; the milestone closed if it has no open issues. | - |

**Two runs, one tag each, and `main` last.** The rc is built and checked on its line: the guard checks the signed check report on the commit (`make attest`, so the run trusts what the whole suite said on this exact commit) and that the commit is on the line of its version. The release tag can only sit on the commit the rc run built and Gate 1 published, so what is released is exactly what was checked. The irreversible part - the release, the image tags - happens only after I have approved twice, once per run. `main` moves only for the newest line, and only to a released commit.

**Options:** `NO_ATTEST=1` uses `make check` instead of `make attest` (the rc run's guard then refuses the rc: it needs the signed report - for a rehearsal only); `SKIP_LIVE=1` leaves out the live smoke test; `RELEASE_YES=1` answers both questions for you - for automation only; `RELEASE_ALLOW_OPEN_TODOS=1` lets a rehearsal through with to-dos still open.

:::note Doing it by hand
`.github/scripts/release.py` is the reference for the order. By hand, the same release is: on the line, set `Version` in `main.go`; date the changelog heading with today's date; move `branch_readme.md` to `releases/vX.Y.Z.md`; copy `main`'s `README.md` in; `make profile TAG=vX.Y.Z`; commit everything, `.profiling/` included, with the generated message; `make attest`; `make release-check`; push the line; `git tag -a vX.Y.Z-rc.N -m "vX.Y.Z-rc.N: a release candidate for vX.Y.Z"` and push it; when the rc run waits at Gate 1, look at the draft and approve `rc`; once it is a pre-release, `git tag -a vX.Y.Z` on the same commit, with the release's message, and push it; approve `release` at Gate 2; for the newest line, merge the line into `main` and push; open the next version on the line.
:::

## Changing something: where to edit, and what follows

Most of what people read about shint - the README's install section, the documentation site, the release page, the roadmap - is generated from a few sources. **Edit the source, never what it generates.** A hand edit to a generated part is undone the next time it is generated, and the other pages built from the same source do not get it: on 2026-12-22 a fine-tune made by hand in the README's download table had to be carried into `downloads.py` before the release page and the Install page showed it too. `make check` fails while a generated part differs from its source.

### The steps, for any change

On a dev branch of the line for the app's sources (`downloads.py`, `install.sh`, `CHANGELOG.md`, the results files), or on a `dev/docs/<topic>` branch of `docs` for a page:

1. **Edit the source** - the table below says which one.
2. **Generate**, in this order: `make readme`, then `python3 docs/build.py`. `make readme` writes the generated parts of the README, `LIMITATIONS.md`, `ROADMAP.md` and the Limitations page's source; `docs/build.py` then turns every page's source into the site's HTML, so it runs second.
3. **Check**: `make check`. It fails if anything generated is stale, a link or an anchor is broken, or a test of the generators fails.
4. **Commit the source and what it generated together**, and the change's `CHANGELOG.md` bullet if a user would notice it ([Step 2](#step-2-do-the-work)).
5. **Get it in.** An app source goes into its line by pull request ([Step 2](#step-2-do-the-work)) and reaches the release page with the release, and `main` with the newest line's. A page goes into `docs` by pull request, and live with the pull request from `docs` into `main` ([Changing a page](tech-docs.md#changing-a-page)).

### What each source feeds

| You edit | It changes | Generated by | Checked by `make check` |
|---|---|---|---|
| `.github/scripts/downloads.py`: the systems and architectures, the packages, the Linux distributions with their icons, the install commands | The README's **How is shint?** table and install boxes; the [Install](install.md) page's Download table and its `:::install` boxes; the release page's **Downloads** section | `make readme` (README), `docs/build.py` (Install page), the Release workflow (release page: at the rc, and again at the release) | `test_downloads.py`, `docs/test_build.py`, `readme-generate.py --check`, `docs/build.py --check` |
| `install.sh`, the one-command installer | What `curl -fsSL https://shint.dmarts.app/install.sh \| sh` does: served from `main`, as the site is, so a change reaches people with the release. Its package repository and its list of binaries must match `downloads.py`'s; its command box comes from `downloads.py` | - | `test_install_script.py` (which way it picks on each system, and that it matches `downloads.py`), `shellcheck -s sh install.sh` |
| `docs/assets/os/*.svg`, an icon | The icons in those three tables | - | Every icon file must have its row in `docs/assets/os/README.md` (`test_downloads.py`); `CREDITS.md` is kept by hand |
| `CHANGELOG.md` | The [Changelog](changelog.md) page; the release commit's message; the tag's message; the release page's **What's new**, and for a patch, **Also in this release** | `docs/build.py`; `make release` (the commit); the Release workflow (the tag and the notes) | `docs/build.py --check` |
| `docs/src/*.md`, a page | The site: its line's pages, live once `docs` is merged into `main` | `docs/build.py` | `docs/build.py --check`, `docs/test_build.py` |
| `test/platforms/results/*.txt`, a platform test's results | `LIMITATIONS.md`'s platform grid; the Limitations page's **Last run** column | `make readme`, then `docs/build.py` | `readme-generate.py --check` |
| On GitHub: the milestones, and the open issues labelled `bug` | `ROADMAP.md`'s planned rows; the Limitations page's open bugs | `make readme` (it asks GitHub) | no - it needs GitHub |
| `branch_readme.md`: `Summary:`, `Includes:`, **To do** | The release's row in `ROADMAP.md`, its commit and its tag; `make release` will not publish while a to-do is open | `make release` | `make release`'s preflight |
| `main.go`'s `Version` - stamped by `make release`, never typed | `\{{version}}` on every page, the site's version, and the files the Install page links to | `docs/build.py` | `docs/build.py --check` |
| `go.mod`'s `go` line | `\{{go}}` on every page, and the Go box's "Go 1.27.5 or later" in all three places | `docs/build.py`, `make readme` | `docs/build.py --check`, `readme-generate.py --check` |
| `.profiling/`, a profile run | The [Performance](tech-performance.md) page | `docs/build.py` (`make release` does it) | `docs/build.py --check` |
| `.github/workflows/`, the rest of `.github/scripts/`, the `Makefile`'s release targets, the `Dockerfile` | The release run itself | - | `make check` (`make workflows`, and each script's tests); after v4.6.0 only as [the freeze](#the-release-pipeline-is-frozen) allows, and [rehearsed](#rehearsing-a-change-to-the-release-flow) when the flow changes |

What a push then starts is in [the table above](#branches-and-cadence) ("What each kind of push starts").

## Tag format

- `v` + `MAJOR.MINOR.PATCH`, **digits only**: `v4.0.3`. A release candidate adds `-rc.N`: `v4.6.0-rc.1`. The rc run starts on `v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+`, the final run on `v[0-9]+.[0-9]+.[0-9]+` - no `-rc1`, no `+build`, no letter suffixes. Every tag must also follow [the tag rules](tech-ci.md#the-tag-rules) (#171), which the pre-push hook and both runs check: which tag goes on which branch.
- **Annotated**, never lightweight, so a tag has an author, a date and a message: `vX.Y.Z: <Summary>` and the changelog's section. Since v4.6.1 `make release` makes it on my machine, after asking, on the newest rc's commit once that rc is a pre-release, and pushing it starts the final run - whose Gate 2 is the approval. For v4.6.0 alone the release run made it after Gate 2, through GitHub's API (its tagger is `github-actions[bot]`); tags up to v4.5.2 were made by `make release`, as now.
- The tag points at the commit that contains the version bump and the changelog - the rc's commit, the one the rc run built - and the final run checks it does. The rc tags stay beside it (`make release` makes them, annotated: `vX.Y.Z-rc.N: a release candidate for vX.Y.Z`); Go's module proxy lists them as pre-releases, so `@latest` never picks one.
- **A final tag goes only on a published rc.** Pushed anywhere else it is refused by the pre-push hook, and the final run's guard refuses it and publishes nothing. If Gate 2 is rejected, the tag stays with no release on it: delete it (`git push origin :refs/tags/vX.Y.Z`) before the next rc, whose guard refuses a version whose tag exists.

:::note History you will see in the tag list
Tags up to `v2.2.6` predate the current process, and the list contains a run of letter-suffixed tags (`v2.2.2a`, `v2.2.4ae`, ...) that appear to have been created while the CI pipeline was being developed. They are historical; the current rule is one tag per real release. Since v4.0.4 a tag like those - or `v3.0.0-dryrun-test`, which once started a build - would start nothing: the pattern does not match it. The tags that are real releases (`v3.0.0`, `v3.1.0`, `v4.0.0` ... `v4.0.3`) all match.
:::

## Branches and cadence

Since v4.6.1 ([#171](https://github.com/dmartsapp/shint/issues/171)) each minor has a **release line**, a branch that carries its x.y.0 and every patch after it, and work reaches a line only by pull request:

| Branch | Holds | Changes by |
|---|---|---|
| `dev/vX.Y.Z/<topic>` (`dev/v4.7.1/fix-web`) | work towards one release; as many as needed, merged at different points | pushes - nothing runs |
| `release/vX.Y` (`release/v4.7`, `release/v4.6`) | one line: its x.y.0 and every patch after it | pull requests from `dev/vX.Y.Z/*` and Dependabot, each [checked and approved](tech-ci.md#the-checks-of-a-pull-request); `make release`'s release commits |
| `main` (the default branch) | the newest line's code, the README with one row per live line, and what GitHub reads only from the default branch | the newest line's merge at each of its releases; README rows by the final runs; my own README edits; the documentation, by pull request from `docs` |
| `docs` | all the documentation: each supported line's pages, the wiki, the Git book, `ROADMAP.md` and `LIMITATIONS.md` | pull requests from `dev/docs/<topic>` ([This documentation](tech-docs.md#lines-and-going-live)) |

`main` keeps real code on purpose: the dependency graph, CodeQL, Scorecard and Go Report Card read only the default branch. A repository ruleset (`protect_mother`) forbids deleting it and forbids non-fast-forward pushes to it, and pull requests into it come only from `docs`. A ruleset on `release/**` makes a line's checks, **Approve** included, required for every merge, and forbids rewinding or deleting a line; as an admin I can bypass it - `make release` does, to push the release commit - and GitHub records every bypass.

**A line lives as long as its minor is supported**: `release/v4.6` takes v4.6.x patches until v4.8.0 comes out, and is then [retired](tech-process.md#retire-a-line): the branch is deleted, and its tags keep every release. At most three lines are open at once, two supported and one in development, so a new minor opens only when the one before it is released and the oldest is retired. A fix goes into the newest line first, then by cherry-pick into each supported line that has the problem; the working page has a line for it. Never name a branch like a tag: a branch and a tag both called `v4.0.1` make `git` warn that the name is ambiguous. The branches of the releases up to v4.6.0, one per release, were removed on 2026-12-26; every one of those releases keeps its tag.

**Cadence: new features every three months, fixes as soon as they are ready.** Up to v4.6.0 every release came out on a two-week sprint. From v4.7.0 a feature release (`vX.Y.0`) comes out every three months - at the end of March, June, September and December - and its window is those three months. Fixes and security fixes do not wait for it: they come out in patch releases (`vX.Y.Z`) and take priority over feature work. A serious one - wrong results, a crash, a vulnerability that shint's code reaches - is released within 48 hours; any other fix goes into the next patch release, without waiting for the next feature release. A patch release's window is the two weeks that end on its milestone's due date. A patch can come out while a feature release is still being built: they are on different lines, and the fix is cherry-picked into the newer one, so the feature release keeps it. The roadmap, [`ROADMAP.md`](https://github.com/dmartsapp/shint/blob/main/ROADMAP.md) on `main`, lists the planned releases and their windows; `make readme-reconcile` reads each window from its milestone's due date.

**The date holds** (owner's decision, 2026-12-19). A feature release comes out on its date. Its features freeze on the 15th of its last month - March 15 for v4.7.0 - and the two weeks after that go to the docs, the platform tests, the profiles and the release candidates. A feature not ready by the freeze moves to the next minor; the release does not wait for it.

**One minor back, for what cannot wait** (owner's decision, 2026-12-19). From v4.7.0, hotfixes and security fixes also go to the minor before the newest: once v4.7.0 is out, such a fix comes out as v4.7.x and, when v4.6 has the problem too, as v4.6.x. A hotfix is a serious bug - wrong results, a crash; a security fix includes a new Go release or a dependency update for a vulnerability shint reaches. Other fixes, and features, go into the newest minor only. Enterprises do not update their tools often, and with a minor every three months a release is replaced quickly: one minor back gives each release about six months of these fixes, and stays manageable for me alone. Across a major, v4.8 is the minor before v5.0.0 and gets them until v5.1.0. The [maintenance rules](security.md#supported-versions) are strict: one minor back and never more; hotfixes and security fixes only; a patch of the older minor stays on its own Go - the newest patch of the Go it was released with, moved to a newer Go only when that one gets no more security fixes; and a fix that would have to be rewritten for the older code, or would be riskier than the problem, is not backported - the older minor's answer is then to upgrade. A patch of the older minor is made on its own line, `release/v4.6`, exactly as any release is; it moves only its own names, and `main` stays on the newest release. See [Supported versions](security.md#supported-versions).

:::html
<div class="diagram" id="support-timeline">
<svg class="st" viewBox="0 0 800 488" role="img" aria-label="An example of which shint releases are supported, and when, with planned dates. Each minor is fully supported - every fix - from its release until the next minor, about three months; then it gets hotfixes and security fixes only for three more months, until the minor after that; then it is not supported. v4.6, released on Dec 24, 2026, gets every fix until v4.7.0 at the end of March 2027, hotfixes and security fixes until v4.8.0 at the end of June, and nothing after. v4.5 and older are not supported. v4.8, the last v4 minor, gets hotfixes and security fixes until v5.1.0. Below, the Go each is built with: Go 1.27 gets security fixes until Go 1.29 comes out, around August 2027 - after v4.6's support has ended, so a v4.6 hotfix always has a patched Go 1.27 to build with."><style>.st .every{fill:var(--accent)} .st .every-t{fill:var(--bg)} .st .hot{fill:var(--accent-soft);stroke:var(--accent);stroke-width:1.5} .st .hot-t{fill:var(--text)} .st .none{fill:url(#st-hatch);stroke:var(--border);stroke-width:1.2} .st .none-t{fill:var(--muted)} .st .hatch-bg{fill:var(--bg)} .st .hatch{stroke:var(--border);stroke-width:1.4} .st .go{fill:var(--bg);stroke:var(--muted);stroke-width:1.2} .st .go-t{fill:var(--text);font-size:11px} .st .grid{stroke:var(--border);stroke-width:1} .st .rel{stroke:var(--muted);stroke-width:1;stroke-dasharray:3 3} .st .rel-t{fill:var(--text);font-size:11px;font-weight:700} .st .t-top{font-size:9.5px;font-weight:700;letter-spacing:.06em} .st .t-low{font-size:10.5px} .st .leg{font-size:11.5px} .st .note{fill:var(--text);font-size:11.5px}</style><defs><pattern id="st-hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect class="hatch-bg" width="7" height="7"/><line class="hatch" x1="0" y1="0" x2="0" y2="7"/></pattern></defs><text class="sub" x="10.0" y="18.0">Example: planned dates, each release built with the newest Go - a break moves them</text><rect class="every" x="10" y="30" width="22" height="13" rx="3"/><text class="leg" x="38.0" y="41.0">supported: every fix</text><rect class="hot" x="192" y="30" width="22" height="13" rx="3"/><text class="leg" x="220.0" y="41.0">supported: hotfixes and security fixes only</text><rect class="none" x="521" y="30" width="22" height="13" rx="3"/><text class="leg" x="549.0" y="41.0">not supported</text><line class="grid" x1="150.0" y1="66" x2="150.0" y2="304"/><line class="grid" x1="150.0" y1="328" x2="150.0" y2="434"/><line class="grid" x1="190.6" y1="66" x2="190.6" y2="304"/><line class="grid" x1="190.6" y1="328" x2="190.6" y2="434"/><text class="sub" x="193.6" y="62.0">Jan 2027</text><line class="grid" x1="231.2" y1="66" x2="231.2" y2="304"/><line class="grid" x1="231.2" y1="328" x2="231.2" y2="434"/><line class="grid" x1="267.9" y1="66" x2="267.9" y2="304"/><line class="grid" x1="267.9" y1="328" x2="267.9" y2="434"/><line class="grid" x1="308.5" y1="66" x2="308.5" y2="304"/><line class="grid" x1="308.5" y1="328" x2="308.5" y2="434"/><text class="sub" x="311.5" y="62.0">Apr</text><line class="grid" x1="347.8" y1="66" x2="347.8" y2="304"/><line class="grid" x1="347.8" y1="328" x2="347.8" y2="434"/><line class="grid" x1="388.4" y1="66" x2="388.4" y2="304"/><line class="grid" x1="388.4" y1="328" x2="388.4" y2="434"/><line class="grid" x1="427.7" y1="66" x2="427.7" y2="304"/><line class="grid" x1="427.7" y1="328" x2="427.7" y2="434"/><text class="sub" x="430.7" y="62.0">Jul</text><line class="grid" x1="468.3" y1="66" x2="468.3" y2="304"/><line class="grid" x1="468.3" y1="328" x2="468.3" y2="434"/><line class="grid" x1="509.0" y1="66" x2="509.0" y2="304"/><line class="grid" x1="509.0" y1="328" x2="509.0" y2="434"/><line class="grid" x1="548.3" y1="66" x2="548.3" y2="304"/><line class="grid" x1="548.3" y1="328" x2="548.3" y2="434"/><text class="sub" x="551.3" y="62.0">Oct</text><line class="grid" x1="588.9" y1="66" x2="588.9" y2="304"/><line class="grid" x1="588.9" y1="328" x2="588.9" y2="434"/><line class="grid" x1="628.2" y1="66" x2="628.2" y2="304"/><line class="grid" x1="628.2" y1="328" x2="628.2" y2="434"/><line class="grid" x1="668.8" y1="66" x2="668.8" y2="304"/><line class="grid" x1="668.8" y1="328" x2="668.8" y2="434"/><text class="sub" x="671.8" y="62.0">Jan 2028</text><line class="grid" x1="709.4" y1="66" x2="709.4" y2="304"/><line class="grid" x1="709.4" y1="328" x2="709.4" y2="434"/><line class="grid" x1="747.4" y1="66" x2="747.4" y2="304"/><line class="grid" x1="747.4" y1="328" x2="747.4" y2="434"/><line class="grid" x1="788.0" y1="66" x2="788.0" y2="304"/><line class="grid" x1="788.0" y1="328" x2="788.0" y2="434"/><line class="rel" x1="180.1" y1="84" x2="180.1" y2="304"/><line class="rel" x1="180.1" y1="328" x2="180.1" y2="434"/><text class="rel-t" x="180.1" y="80.0" text-anchor="middle">v4.6.0 Dec 24</text><line class="rel" x1="307.2" y1="84" x2="307.2" y2="304"/><line class="rel" x1="307.2" y1="328" x2="307.2" y2="434"/><text class="rel-t" x="307.2" y="80.0" text-anchor="middle">v4.7.0 Mar 31</text><line class="rel" x1="426.4" y1="84" x2="426.4" y2="304"/><line class="rel" x1="426.4" y1="328" x2="426.4" y2="434"/><text class="rel-t" x="426.4" y="80.0" text-anchor="middle">v4.8.0 Jun 30</text><line class="rel" x1="546.9" y1="84" x2="546.9" y2="304"/><line class="rel" x1="546.9" y1="328" x2="546.9" y2="434"/><text class="rel-t" x="546.9" y="80.0" text-anchor="middle">v5.0.0 Sep 30</text><line class="rel" x1="667.5" y1="84" x2="667.5" y2="304"/><line class="rel" x1="667.5" y1="328" x2="667.5" y2="434"/><text class="rel-t" x="667.5" y="80.0" text-anchor="middle">v5.1.0 Dec 31</text><line class="rel" x1="786.7" y1="84" x2="786.7" y2="304"/><line class="rel" x1="786.7" y1="328" x2="786.7" y2="434"/><text class="rel-t" x="790.7" y="80.0" text-anchor="end">v5.2.0</text><text class="h" x="10.0" y="111.0">v4.5 and older</text><text class="sub" x="10.0" y="124.0">upgrade</text><rect class="none" x="180.1" y="100.0" width="607.9" height="32" rx="5"/><text class="t-top none-t" x="484.1" y="113.5" text-anchor="middle">NOT SUPPORTED</text><text class="t-low none-t" x="484.1" y="126.0" text-anchor="middle">no fixes from v4.6.0 on</text><text class="h" x="10.0" y="151.0">v4.6</text><text class="sub" x="10.0" y="164.0">Go 1.27</text><rect class="every" x="180.1" y="140.0" width="127.1" height="32" rx="5"/><text class="t-top every-t" x="243.7" y="153.5" text-anchor="middle">SUPPORTED</text><text class="t-low every-t" x="243.7" y="166.0" text-anchor="middle">every fix</text><rect class="hot" x="307.2" y="140.0" width="119.2" height="32" rx="5"/><text class="t-top hot-t" x="366.8" y="153.5" text-anchor="middle">SUPPORTED</text><text class="t-low hot-t" x="366.8" y="166.0" text-anchor="middle">hotfixes + security</text><rect class="none" x="426.4" y="140.0" width="361.6" height="32" rx="5"/><text class="t-top none-t" x="607.2" y="153.5" text-anchor="middle">NOT SUPPORTED</text><text class="t-low none-t" x="607.2" y="166.0" text-anchor="middle">upgrade</text><text class="h" x="10.0" y="191.0">v4.7</text><text class="sub" x="10.0" y="204.0">Go 1.28</text><rect class="every" x="307.2" y="180.0" width="119.2" height="32" rx="5"/><text class="t-top every-t" x="366.8" y="193.5" text-anchor="middle">SUPPORTED</text><text class="t-low every-t" x="366.8" y="206.0" text-anchor="middle">every fix</text><rect class="hot" x="426.4" y="180.0" width="120.5" height="32" rx="5"/><text class="t-top hot-t" x="486.7" y="193.5" text-anchor="middle">SUPPORTED</text><text class="t-low hot-t" x="486.7" y="206.0" text-anchor="middle">hotfixes + security</text><rect class="none" x="546.9" y="180.0" width="241.1" height="32" rx="5"/><text class="t-top none-t" x="667.5" y="193.5" text-anchor="middle">NOT SUPPORTED</text><text class="t-low none-t" x="667.5" y="206.0" text-anchor="middle">upgrade</text><text class="h" x="10.0" y="231.0">v4.8</text><text class="sub" x="10.0" y="244.0">Go 1.28 - last of v4</text><rect class="every" x="426.4" y="220.0" width="120.5" height="32" rx="5"/><text class="t-top every-t" x="486.7" y="233.5" text-anchor="middle">SUPPORTED</text><text class="t-low every-t" x="486.7" y="246.0" text-anchor="middle">every fix</text><rect class="hot" x="546.9" y="220.0" width="120.5" height="32" rx="5"/><text class="t-top hot-t" x="607.2" y="233.5" text-anchor="middle">SUPPORTED</text><text class="t-low hot-t" x="607.2" y="246.0" text-anchor="middle">hotfixes + security</text><rect class="none" x="667.5" y="220.0" width="120.5" height="32" rx="5"/><text class="t-top none-t" x="727.7" y="233.5" text-anchor="middle">NOT SUPPORTED</text><text class="t-low none-t" x="727.7" y="246.0" text-anchor="middle">upgrade</text><text class="h" x="10.0" y="271.0">v5.0</text><text class="sub" x="10.0" y="284.0">Go 1.29</text><rect class="every" x="546.9" y="260.0" width="120.5" height="32" rx="5"/><text class="t-top every-t" x="607.2" y="273.5" text-anchor="middle">SUPPORTED</text><text class="t-low every-t" x="607.2" y="286.0" text-anchor="middle">every fix</text><rect class="hot" x="667.5" y="260.0" width="119.2" height="32" rx="5"/><text class="t-top hot-t" x="727.1" y="273.5" text-anchor="middle">SUPPORTED</text><text class="t-low hot-t" x="727.1" y="286.0" text-anchor="middle">hotfixes + security</text><text class="sub" x="10.0" y="320.0">The Go each minor is built with: a patch of a minor stays on its Go line (1.27.x for v4.6)</text><text class="h" x="10.0" y="347.0">Go 1.27</text><rect class="go" x="150.0" y="332.0" width="336.7" height="24" rx="5"/><text class="go-t" x="318.3" y="348.0" text-anchor="middle">Go 1.27 gets security fixes until Go 1.29 (Aug 2027)</text><rect class="none" x="486.7" y="332.0" width="301.3" height="24" rx="5"/><text class="t-low none-t" x="637.3" y="348.0" text-anchor="middle">NOT SUPPORTED by Go</text><text class="h" x="10.0" y="379.0">Go 1.28</text><rect class="go" x="249.6" y="364.0" width="478.2" height="24" rx="5"/><text class="go-t" x="488.7" y="380.0" text-anchor="middle">Go 1.28 gets security fixes until Go 1.30 (Feb 2028)</text><rect class="none" x="727.7" y="364.0" width="60.3" height="24" rx="5"/><text class="h" x="10.0" y="411.0">Go 1.29</text><rect class="go" x="486.7" y="396.0" width="301.3" height="24" rx="5"/><text class="go-t" x="637.3" y="412.0" text-anchor="middle">Go 1.29 gets security fixes until Go 1.31 (Aug 2028)</text><text class="note" x="10.0" y="458.0">v4.6 is patched until v4.8.0 (end of June 2027); Go 1.27 gets security fixes until Go 1.29 (about August 2027).</text><text class="note" x="10.0" y="474.0">So a v4.6.x hotfix always has a patched Go 1.27.x to build with - a minor's support ends before its Go's does.</text></svg>
</div>
:::

**Breaks.** Now and then the project stops for a while - my holidays. A break moves every release planned after it: their milestones' due dates move, and the roadmap follows them (`make readme-reconcile` reads each window from its milestone). The release before a break comes out on the last day before it, and its milestone's due date says so. During a break nothing is released, and issues, reports and pull requests wait; the [daily vulnerability check](tech-ci.md#the-daily-vulnerability-check) keeps running, so a vulnerability is still found the next morning. `ROADMAP.md` says when the next break is, above its table. **The first: Dec 25, 2026 to Jan 15, 2027.** v4.6.0 comes out on Dec 24 instead of Jan 3. The break is the start of v4.7.0's window (Jan 1 - Mar 31), the first three-month one; v4.8.0 follows it, Apr 1 - Jun 30.

**Ready is not published.** Finishing a feature early does not mean shipping it early: finished work waits on its branch, and the feature release happens on the last day of its window. That keeps the cadence predictable for users, and keeps `main` and the documentation - whose pages go live only once their release is out - in step with what is actually published. Fixes are different: a fix is released in a patch release as soon as it is ready, without waiting for a window.

**The working page is `branch_readme.md`.** A line keeps what its open version is for - the milestone's targets, the bugs it fixes, what changed, and a **To do** checklist - in `branch_readme.md` at its root, updated as the branch moves, alongside the milestone's issues: the page is the branch-level tracking, the issues the project-level one. Two lines in it are read by `make release`: **`Summary:`**, one plain-language sentence that becomes the release's row in `main`'s roadmap (`ROADMAP.md`), and **`Includes:`**, releases folded into this one, if any; and it will not publish while a to-do is unchecked. The release commit moves the file to [`releases/vX.Y.Z.md`](https://github.com/dmartsapp/shint/tree/main/releases), the release's record on its line - and on `main`, once the newest line is merged in - and opening the next version starts a fresh one, so `main` never has a `branch_readme.md`. (Up to v4.2.2 the working page was the branch's own `readme.md`; those branches still have it, and v4.2.2's record is also in `releases/`.)

**The README is `main`'s; the roadmap is the docs'.** Since v4.6.1 the README lives on `main` alone - what shint is, why, how to get it - with one row per live line between `<!-- line vX.Y -->` markers, which that line's final run writes ([README after a release](#readme-after-a-release)); `make release` copies it into each release commit as it is, so the line's tree, and pkg.go.dev, show one. A pull request into a line may not change it. [`ROADMAP.md`](https://github.com/dmartsapp/shint/blob/main/ROADMAP.md) and [`LIMITATIONS.md`](https://github.com/dmartsapp/shint/blob/main/LIMITATIONS.md) live on `docs`, and the documentation build generates their release-dependent parts from the app's tag ([This documentation](tech-docs.md#lines-and-going-live)).

What each kind of push starts (see [CI/CD workflows](tech-ci.md)):

| Push | Starts |
|---|---|
| a `dev/**` branch, a `dev-vX.Y.Z-<label>` tag | nothing |
| a pull request into `release/vX.Y` | [the checks of a pull request](tech-ci.md#the-checks-of-a-pull-request), ending in **Approve** |
| a `release/**` branch | nothing |
| `main` | GitHub's Pages build, which publishes the site, and CodeQL - both GitHub's own; and Scorecard, unless only `.md` files or `CNAME` changed. No check of the code and no release. The daily vulnerability check runs on a schedule, from `main` |
| an rc tag `vX.Y.Z-rc.N` | the [rc run](tech-ci.md#the-release-workflow) - `make release` pushes it |
| a release tag `vX.Y.Z` | the [final run](tech-ci.md#the-final-run) - `make release` pushes it, after asking |
| a pull request into `docs`, from `dev/docs/*` | the docs' checks, ending in **Approve** |
| a pull request into `main`, from `docs` | the same; merging it publishes the site |
| any other tag | nothing - and the pre-push hook refuses it ([the tag rules](tech-ci.md#the-tag-rules)) |

So `make release` starts both runs, one tag each: the rc tag the build and Gate 1, the release tag Gate 2 and the publish. For a commit not stamped, not attested or not on its line, or a version already released, the rc run's [guard](tech-ci.md#the-release-guard) refuses it; for a release tag anywhere but on a published rc's commit, the final run's guard does; and nothing is built or published.

## Commit messages

```plain
<type>: <what changed and why, in one line>

<body: what a reader needs - the why, and the tests that pin the behaviour>
```

- **Types** seen in the history: `feat:` (new capability), `fix:` (correction), `docs:` (documentation only), and `release:` for the two commits `make release-start` and `make release` write.
- **The release commit is generated**, never typed: `release: <Summary> (vX.Y.Z)`, then the summary, then `Full changelog for vX.Y.Z` and the changelog's section for the version. The GitHub release page shows that section under "What's new" (`.github/scripts/changelog-section.sh`; the tagged commit's message is only the fallback for a tag with no section).
- **A patch carries its minor version.** A patch made in a hurry - v4.5.1 and v4.5.2 fixed v4.5.0's package pipeline the same day - must not read as if it were only that fix: someone who lands on v4.5.2 should see what v4.5 brought. So a patch's release page adds **Also in this release: what's new in vX.Y**, the changelog's sections of vX.Y.0 and any patches between (`.github/scripts/changelog-minor.sh`), and the Slack and Discussions announcements say it is a patch of vX.Y and link vX.Y.0's release notes. The patch's own changelog section still says only what the patch changed.
- Bodies explain *why*, especially for behaviour changes, and name the tests that pin the behaviour.

## How the version string gets into the binary

`main.Version` is a string variable with a default in the source, overridden at link time. Each build path sets it differently:

| Build | Version reported by `shint --version` | Set by |
|---|---|---|
| `go build` from a clone | `{{version}}` | The default in `main.go` (`make release` stamps it) |
| `make <target>` | `<tag-or-dev>-<commit date as ddmmyyyyHHMMSS>` | `Makefile` (`git tag --contains`, `git show --format=%cd`) |
| Release binary (CI) | `v{{version}}/<full commit sha>/<UTC build time>` | `release.yaml`'s `binaries` job (`-X main.Version=${GITHUB_REF_NAME}/${GITHUB_SHA}/$DT`) |
| Docker image (released) | `v{{version}}/<full commit sha>/<UTC build time>`, as the release binary: it is that binary (since v4.6.0) | `release.yaml`'s `binaries` job; the `Dockerfile`'s `release` stage copies the binary in |
| Docker image built from a clone | `dev`, or what `--build-arg VERSION=` gives | `Dockerfile` (`ARG VERSION`) |

`--version` prints that string, then the Go toolchain the binary was built with and its platform, in brackets, as `go version` writes them (since v4.2.3), then the project's page (since v4.6.0): `v{{version}}/<full commit sha>/<UTC build time> (go{{go}} linux/amd64) https://github.com/dmartsapp/shint`, on one line. So a release binary is traceable to an exact commit, moment and toolchain, and a source build tells you which release it descends from.

**The documentation never hard-codes the current version.** A page that shows it - an install example, a tag list - writes `\{{version}}` (`{{version}}`), `\{{minor}}` (`{{minor}}`) or `\{{major}}` (`{{major}}`), and `docs/build.py` fills them in from `main.go`, so a release edits no page. The Go release shint is built with is the same: `\{{go}}` (`{{go}}`), from `go.mod`'s `go` line, so moving to a new Go edits no page either. A backslash keeps one literally: `\\{{version}}`.

## Release assurance

`make assurance VERSION=X.Y.Z` checks a published release the way someone outside the project would - a security team that wants to check it without taking our word for it - and writes down what it found, in `shint-vX.Y.Z-assurance.md` (for people) and `shint-vX.Y.Z-assurance.json` (for tools). It is read-only: it downloads the release from GitHub and changes nothing there or in the clone it runs in (the git refs it needs live under `refs/assurance/` and are removed at the end). `.github/scripts/assurance.py` does it; `test_assurance.py` tests its logic in `make check`.

| Step | What it checks |
|---|---|
| The commit | the tag's commit, and that every binary says it was built from it, unmodified - the version string it carries, and Go's build information (`vcs.revision`, `vcs.modified`) |
| Checksums | every binary and package against its `.sha256`, `SHA256SUMS` (from v4.6.0) and the SHA-256 GitHub recorded at upload |
| Attestations | every one, with `gh attestation verify --signer-workflow dmartsapp/shint/.github/workflows/release.yaml --source-digest <commit> --deny-self-hosted-runners`: each binary's provenance and both SBOMs, each package's provenance - from v4.6.0 against `shint.intoto.jsonl`, earlier releases against GitHub's attestation store |
| Rebuilt | every binary built again from the commit, with the Go version and settings its build information records and the version string it carries, and compared byte for byte |
| Signed check report | the report `make attest` put on the commit: its SSH signature against `.github/allowed_signers` on `main`, the tree, every stage passed, its log when one was kept (and the copy in `shint.reports.zip`); and whether the key is one of the signer's SSH signing keys on GitHub |
| SBOMs | each binary's CycloneDX and SPDX SBOM is the one its attestation carries |
| Vulnerabilities | the `govulncheck` report that gated the release, and `govulncheck -mode=binary` run now on the released `shint.linux.amd64` |
| Exceptions | whatever did not pass, and every `#nosec` and `nolint` comment in the commit's Go code, with the reason written beside it |

The result is **PASS** (exit status 0) when every check passed, **FAIL** when one did not and **INCOMPLETE** when one could not run - `gh` or `govulncheck` missing, say (both 1). It needs git, Go 1.21 or newer (it fetches the release's Go version when the one installed differs), the GitHub CLI signed in, `ssh-keygen`, and `govulncheck` for the last step. `OUT=dir` says where the report goes; `ASSURANCE_ARGS` passes `--only <file>` (repeatable), `--no-rebuild` or `--no-vulncheck`.

**In every release, the moment it goes live.** The Release workflow runs it too (`.github/scripts/assure-release.sh`; owner's call, 2026-12-18): `assure-rc` on the rc as soon as Gate 1 publishes it - Gate 2 asks only once the rc's report is on the pre-release, so it can be read before approving - and `assure` on the release as soon as it is published. Each puts `shint-<tag>-assurance.md` and `.json` on what it checked and in the run's summary, and `announce` posts the report as a comment under the release's announcement in Discussions - or, for an rc that was not released, under the rc's own announcement; an rc that became the release is not announced, and its report went with its pre-release. A FAIL turns the job red (and opens the failure issue once the release is out); an INCOMPLETE is a warning. `make release` shows the rc's result at Gate 2. In CI the report says which run made it; `SHINT_REPO` is the workflow's own repository, so a [rehearsal](#rehearsing-a-change-to-the-release-flow) checks its throw-away copy.

**The binaries are reproducible.** Built again from the tagged commit, with the same Go and settings, each is identical to the released one, byte for byte - on any machine: the release's Linux, Windows, BSD, AIX and Android binaries rebuild identically on a Mac. The one input that is not in the commit is the build time in the version string (see above), so it is read from the released binary. The other is a tag: Go (1.24 and later) writes the main module's version into the binary from the tag on the commit, and a release's binaries were built as its rc - they say `v4.6.0-rc.N`, and a build where the commit also carries `v4.6.0` says `v4.6.0` and differs. So each binary is built again in a copy of the commit whose only tag is the one the binary recorded (`go version -m` shows it as the `mod` line); the [rehearsal](#rehearsing-a-change-to-the-release-flow) of 2026-12-18 found this, when the release's own report failed every rebuild and the rc's had passed them all. The report's Reproduce section gives each binary's exact `go build` line, after a `git clone --no-tags` and that one tag.

**Not covered:** the Linux packages are checked by checksum and attestation but not rebuilt; the Docker images are not checked (`gh attestation verify oci://<image> --repo dmartsapp/shint` does that); and what shint does not do is in [LIMITATIONS.md](https://github.com/dmartsapp/shint/blob/main/LIMITATIONS.md).

## Generated parts of the README

:::note Since v4.6.1
`LIMITATIONS.md`, `ROADMAP.md` and the Limitations page are on `docs`, with `readme-generate.py`; the documentation build writes their generated parts from the app's tag, not `make release`. The README is `main`'s, and only its download table and install channels are generated. The rest of this section is how the parts are made.
:::

Some of what the README links to - `LIMITATIONS.md` and `ROADMAP.md`, sections of the README itself until v4.6.0 - and the [Limitations](limitations.md) page change with every release, and after v4.5.0 none of those changes were made: the platform table still said v4.4.0, the planned rows described old plans, the Limitations page listed three bugs v4.5.0 had fixed, and Homebrew sat under "Later" ([#134](https://github.com/dmartsapp/shint/issues/134)). So those parts are no longer written by hand. `.github/scripts/readme-generate.py` (`make readme`) writes them from where the facts are kept:

| What | Where it comes from | Checked by `make check` |
|---|---|---|
| `LIMITATIONS.md`'s platform grid, and how many builds have results | The platform tests' committed results files, [`test/platforms/results/`](tech-testing.md#platform-tests) - `<os>-<arch>.txt` for a run as a normal user, `<os>-<arch>.root.txt` as root or administrator - plus the two platforms `make check` itself runs on | yes |
| The Limitations page's "Last run" column | The same files: each run's release, system, user and counts, linked to its file. The row's platforms are the binaries named in its "Binaries" column; the "Notes" column is written by hand and kept | yes |
| The Limitations page's open bugs | The open issues labelled `bug` | no (needs GitHub) |
| `ROADMAP.md`'s planned rows | The open milestones: the release's `Summary:` from its working page while `release/vX.Y.Z` exists, otherwise a `Summary:` line in the milestone's description; a row links to the working page while the branch exists. A milestone with no row gets one; a planned row with no open milestone is flagged | no (needs GitHub) |
| The README's download table and install commands (region `downloads`, in **How is shint?**) | `.github/scripts/downloads.py` - the same list the Install page and the release page are made from ([What each source feeds](#what-each-source-feeds)) | yes |
| The README's install channels | Not written, checked: every channel the release workflow publishes (Homebrew, apt and dnf, Docker; winget once Microsoft has listed it) must be in its install section, **How is shint?** | yes |

Each written part sits between `<!-- generated: NAME ... -->` and `<!-- end generated: NAME -->`, so the script touches nothing else, and the site's builder leaves the markers out. **When:** `make release` writes all of it into the release commit, so `main` is right the moment the release lands; `make readme` does it at any time; and `make check` fails when the offline parts - the platform parts, the download table and the install channels - drift, so a committed results file and its cell in `LIMITATIONS.md` always travel together. A platform's results are committed on the release branch when a tester's file comes in, and reach `main` with the release.

## README after a release

:::note Since v4.6.1
`main`'s README has one row per live line - its newest release, the date, what it is - between `<!-- line vX.Y -->` and the end of that row. The line's final run replaces that row, and nothing else, through GitHub's API (`.github/scripts/readme-row.py`), so the commit is GitHub's and signed; if it cannot, it warns and the release stays green, and the row is edited by hand. `readme-reconcile.py`, below, keeps `ROADMAP.md` on `docs`.
:::

`main`'s README and roadmap are written by hand, and hand-kept pages drift: after v4.2.0 the README still said v4.0.4 was the newest release, and a donate line that had been queued on a branch never landed. `.github/scripts/readme-reconcile.py` reads the README and `ROADMAP.md` as they are and changes only what the release facts say it should - the rows in `ROADMAP.md`, the rest in the README:

| What | Where it comes from | What it does |
|---|---|---|
| Released, and on which day | The release **tags** in git (the date in the tagger's own timezone) | A planned row becomes `Released Sep 21`; a tag with no row gets one, in version order; a wrong date is corrected |
| The text of a release's row | The release's **`Summary:`** (`--summary`, from `make release`); otherwise the **changelog** section's opening sentence (else its first bullet), for a row that does not exist yet | With a summary, the row says it; without one, a hand-written row keeps its wording |
| Releases folded into another | The working page's **`Includes:`** (`--folded`) | Their rows become `Shipped in vX.Y.Z` |
| The window of a coming release | The GitHub **milestones**: the due date and the two weeks before it, or for a feature release from v4.7.0 on the three calendar months that end with it | `Nov 2 - Nov 15`, `Jan 1 - Mar 31` follow the milestone |
| A command the Commands table lacks (a README that has one; since v4.6.0 it has not - the documentation lists every command) | The binary's own `--help` | A row with the command's short description, for a human to complete |
| What every README must have | The script | The tagline's expansion, the badge row **with the donate button**, and the support line at the bottom are put back if missing. The row has no badge for the Release workflow (2026-12-18): it shows the last Release run, and a release candidate that is not released ends its run red, so it said *failing* with nothing wrong |

It **warns and never guesses** about what it cannot know: a row that says Released but has no tag, a release still planned although a later one shipped, a release that came out ahead of its window, and - without a summary - a row whose text was written as a plan. It is idempotent - a second run changes nothing - and it fails closed: a roadmap without its table, or with a different shape, is refused rather than guessed at. (A README that still has its own `## Roadmap`, as before v4.6.0, is read as both files when there is no `ROADMAP.md`.)

**`make release` runs it in the release commit**, with the new tag and today's date, `--tag`, `--summary` and `--folded`, so `main`'s roadmap has the release's row the moment `main` has the release - and `main` gets the release commit only once the release is out.

**No workflow touches the README** since v4.6.0 ([CI/CD](tech-ci.md#the-readme)); until then a `readme` job proposed a change after every release, and after a release made with `make release` it always found the README already right. For a README that drifted anyway - a release made another way - reconcile it **by hand**, on any machine with the repository:

```bash
make readme-reconcile TAG=v{{version}}          # a branch readme/main-v{{version}} off origin/main, one commit, nothing pushed
git diff origin/main                       # read it, and the warnings the command printed
make readme-reconcile TAG=v{{version}} PUSH=1   # ... or in one go: push it and open the pull request
```

**When it may commit by itself.** Only a **clean** reconcile may go straight to `main` (`AUTO_COMMIT=1`), and clean means all of: the script has **no warnings**, the commit changes **`readme.md` and `ROADMAP.md` and nothing else**, the README **link check** (`docs/build.py --check`) passes, and the push is a **fast-forward**. The commit carries `[skip ci]`. If any of the four fails, the script says which and takes the branch-and-pull-request path instead.

## When a release goes wrong

- **Never move or delete a published tag.** Binaries and images built from it are already out there; a moved tag makes the source disagree with what people have.
- **A bug in a published release:** fix it, and publish the next patch version.
- **`make release` stopped:** read why, fix it, and run `make release` again - it carries on from where it stopped ([Making a release](#making-a-release)). Before the question nothing has left your machine; before Gate 1 nothing is public; after it, the stop message says what is.
- **The build failed** (before Gate 1): nothing was published and the version is not used up. The release commit stays on the line; the fix comes in by pull request, and `make release` stamps again and pushes the next rc. This is what used to cost a version - v4.5.1 became v4.5.2 for a step that failed after the release went out.
- **You rejected an rc at a gate:** at Gate 1 nothing was published, and the draft stays, unseen (delete it on the releases page if you like); at Gate 2 the rc stays a pre-release and nothing is released; delete the tag `vX.Y.Z` ([Tag format](#tag-format)). Either way the release commit stays on the line, and the next `make release` stamps again and pushes the next rc.
- **Two rcs at once:** each gate's name says which rc and which tag it is for. Reject the older one; `publish` refuses an older rc anyway once a newer one exists.
- **A publish step failed** (a flaky registry login, say, after the approval): re-run the failed jobs (`gh run rerun <run-id> --failed`) - they use what the build made. Only if the *content* was wrong does it need a new version.
- **A guard refused the run** (`verify-tag` is red): nothing was built or published; its annotation says why. In the rc run: not an rc tag, a version not stamped, no valid signed check report, a commit not on its line, or a version already released. In the final run: a release tag not on the newest rc's commit, or an rc whose run did not pass Gate 1.
- **A release published by mistake:** if nothing has been downloaded, remove the release and the image tags first, then the tag, and say so. This is the one case for deleting a tag, and it should be a deliberate, announced act.

## The release pipeline is frozen

From v4.6.0 (owner's call, 2026-12-18) the release pipeline - `.github/workflows/`, `.github/scripts/`, the `Makefile`'s release targets and the `Dockerfile` - is frozen. Over v4.6.0 it took more of the work than shint did: of the lines changed in shint and go-net, about 37% went into the release machinery (workflows, scripts and their tests) and 25% into shint's own Go code; by commit, 19 of 92 touched Go. It is built; from here it only has to keep working, and the work goes back into shint.

**What may change:**

- a fix for something that broke a release or a rehearsal;
- a change GitHub forces - a new rule, a retired feature - as on 2026-12-18, when GitHub began refusing pushes of commits that show a private e-mail address;
- updates of pinned actions, images and tools (Dependabot's pull requests, security fixes);
- an exception I approve: its own issue, labelled `pipeline`, put in a milestone.

The release lines of [#171](https://github.com/dmartsapp/shint/issues/171) - the pull request checks, the two runs, the tag rules - are such an exception, approved on 2026-12-25 and built for v4.6.1.

**What waits:** new jobs, new release files, new checks, new announcements, new channels. Their issues are labelled `pipeline` and have no milestone until I lift one out as an exception.

**Held at release time:** the working page's to-do list has the line *the release pipeline is unchanged since vX.Y.Z, or changed only as the freeze allows*, with any change listed, and `make release` refuses to publish while it is unchecked; `git diff --stat vX.Y.Z -- .github Makefile Dockerfile` shows what changed.

## Rehearsing a change to the release flow

A release's own steps are rehearsed by the gates: everything is built and looked at before it is published. A change to **the release flow itself** - `release.yaml`, the scripts it runs, `release.py`, the `Dockerfile`'s release stage - needs more, because the first real run of the new flow would otherwise be a real release. Such a change is rehearsed first in a **throw-away repository**: a public copy of the repository, used for one rehearsal and then deleted. It is not done for every release - only when the flow changes.

**Public, deliberately.** Actions minutes are free on public repositories and attestations work there; a private repository costs minutes on every run and cannot make attestations without a paid plan. The code is public already; the throw-away repository's name and description say what it is.

1. **Make the release commit**, without publishing anything: `SKIP_LIVE=1 RELEASE_CHECK_CMD="echo 'left to the rehearsal repository'" make release DRY_RUN=1` - the real stamping, profile and `release-check` in a throw-away clone; the last lines say where it is.
2. **Sign it with a throw-away key**, never mine: in that clone, make a key for the rehearsal (`ssh-keygen -t ed25519 -N "" -f <scratch>/key`), put a rehearsal-only commit under the release commit that puts its public half in `.github/allowed_signers` (the guard reads the file from the commit before the release commit), and cherry-pick the release commit onto it. Point the clone's `origin` at a local bare repository, so nothing reaches GitHub, and sign: `SHINT_SIGNING_KEY=<scratch>/key make attest` (a whole `make check`; do not set `NO_PUSH`, attest's own tests read it). Then give the two notes a history of their own - the notes' history carries the old address that GitHub now refuses (below): `git notes --ref=rehearsal-checks add -C "$(git notes --ref=checks list HEAD)" HEAD`, and the same for `check-logs`.
3. **Fork the repository** (`gh repo fork dmartsapp/shint --fork-name shint-rehearsal-<version> --clone=false`), public, with the description "Throw-away release rehearsal of dmartsapp/shint - not a release; deleted after the run", Discussions on. A fork, because since 2026-12-18 GitHub refuses a push of commits that show a private e-mail address and shint's history has them: a new repository cannot take the history, a fork gets it - and every tag - on GitHub's side. Give it the environments `rc` (deployment tags `v*-rc.*`), `release` (deployment tags `v*.*.*`) and `pull-request`, each with me as required reviewer, Issues on (a fork starts with them off, and the failure issue then cannot be opened) and the label `ci-failure`; turn Actions on (`gh api -X PUT repos/<repo>/actions/permissions -F enabled=false`, then `enabled=true`: a fork starts with its workflows held). Leave out every publishing secret: the tap, the package repository and winget then skip, and Docker Hub does not run there.
4. **Push the rehearsal-only commit as its `main` with Actions off**, so no Check and no Scorecard run start (a Scorecard run would publish a score for the copy); then turn Actions on and disable Scorecard and the daily vulnerability check there (`gh workflow disable scorecard.yaml -R <repo>`, the same for `vulncheck-daily.yaml`; cancel a Scorecard run that started anyway). Then the release commit as its branch, with the notes and an rc tag on it - numbered after the version's rcs the fork brought along: `git push <remote> HEAD:refs/heads/release/vX.Y.Z +refs/notes/rehearsal-checks:refs/notes/checks +refs/notes/rehearsal-check-logs:refs/notes/check-logs`, `git tag -a vX.Y.Z-rc.N -m "vX.Y.Z-rc.N: a release candidate for vX.Y.Z"`, `git push <remote> vX.Y.Z-rc.N`. The tag starts the run; look at its draft at Gate 1, approve both gates, and watch the publish. To rehearse an rc that is not released too, reject Gate 2 of a first rc, then tag the same commit with the next rc and approve both. (Before the rc flow, this step pushed the release commit as `main` and started the run by hand.)
5. **Read the result**: every job, the draft's files, the image check, the tag and the release. Anything that failed is fixed on the release branch, and the rehearsal repeated (force-push the new release commit; delete the rehearsal's tag and release first if it got that far).
6. **Keep the evidence, then delete the repository** - the run's log (`gh run view <id> -R <repo> --log > rehearsal.log`) and what it found go into the release branch's working page; then `gh repo delete <repo> --yes` and `gh api -X DELETE /user/packages/container/<repo>` (its GHCR image is a package of its own). I delete it: it needs the `delete_repo` and `delete:packages` scopes.

What a rehearsal **cannot** show: anything that needs the real secrets - Docker Hub, the signed packages and the repository push, the tap, winget. Those steps are re-runnable on their own after the gate, so a failure there in the real release costs a re-run, not a version.

The first rehearsal (2026-12-12, v4.6.0, of the images built from the release binaries, #131) found two faults before they could reach a release: a README change on the release branch that `release-check` refuses, and a Slack table still naming the images' old dependencies. It also showed why a release cannot be built in one repository and published from another: the attestations name the repository that built the files.

The second rehearsal (2026-12-12, v4.6.0, of the approval gate itself, #128) built everything in five minutes, stopped at the gate with the draft hidden, no tag and the images untagged - and then, approved, published nothing: the publish jobs had no `if:` of their own, so Docker Hub's planned skip further up skipped them too, and the run still ended green. Fixed with an explicit `if:` on every publishing job, held by the [trigger rule](tech-ci.md#the-approval-gates), and `make release` now requires the tag and a published release before it says a release is out. It also found that a new repository's first push runs no Check (step 4). Repeated with the fix, the approval published it: the annotated tag on the built commit (made by the run), the release out of draft, the five image tags on the attested digest, the tap, packages and winget left alone for want of their secrets. One job, GHCR tags, failed once with a bare exit 255 just after its tags were pushed - not reproduced on a second try, on GitHub or on a test host; `image-tags.sh` now reads `docker`'s whole output before parsing it and says which call failed. **Re-run failed jobs** on that job alone finished the release, as the gate promises: nothing was built again, the run went green and announced itself.

## The module path

Since v4.2.0 `go.mod` declares `module github.com/dmartsapp/shint/v4`. Go requires the major version in the module path for v2 and above, so before that - with the path `github.com/dmartsapp/shint` and v4 tags - `go install github.com/dmartsapp/shint@v4.x` could never work. From v4.2.0, `go install github.com/dmartsapp/shint/v4@latest` (or `@v4.2.0`) does. The older tags, v4.0.0 to v4.0.6, keep the old path: a published tag is never changed, so they cannot be `go install`ed and never will be.

Changing the path was a breaking change for anyone importing the packages (`lib` and `lib/handlers`). Nobody does - shint is distributed as binaries and images - so it was judged safe (the decision is on the issue that tracked it). Every import inside the repository uses the new path. The next major version would need the next suffix, `/v5`.
