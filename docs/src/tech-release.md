---
title: Releases and tagging
lead: The philosophy behind shint's versions and tags, how a release is made with two commands, and how the version string gets into every kind of build.
description: Semantic versioning, tag format, branch conventions, make release-start and make release, commit-message conventions and recovery procedures for shint releases.
section: Technical
order: 6
nav: Releases and tagging
---

## Philosophy

A release is one specific thing: a `vX.Y.Z` tag. An ordinary merge to `main` is not a release by itself - see [Merging a branch to main](tech-ci.md#merging-a-branch-to-main-a-practical-checklist) for that everyday case; everything below is about the tag. **To make a release, follow [Making a release](#making-a-release)**: two commands, step by step.

**A tag is a release, and a release is forever.** Pushing a tag of the form `vX.Y.Z`, on a commit that is on `main`, starts the entire release pipeline ([CI/CD workflows](tech-ci.md)): binaries are built and attached to a GitHub Release, and container images are pushed under that version. People download those files and pull those images, so a published tag is treated as **immutable**. It is never moved, deleted or re-pushed. If something is wrong, the answer is a new, higher version.

**Versions describe what users experience**, following [semantic versioning](https://semver.org):

| Bump | When | Examples from this project |
|---|---|---|
| **Major** (`v4.0.0`) | A change in how existing commands behave broadly enough that scripts and habits may notice | v4.0.0 made every command dual-stack (IPv4 *and* IPv6) - the same command now tests more addresses |
| **Minor** (`v3.1.0`) | A new capability, existing behaviour intact | v3.1.0 added `listen http` |
| **Patch** (`v4.0.2`) | Fixes, measurement corrections, documentation | v4.0.1 per-request listener metrics; v4.0.2 wire-accurate byte counts; v4.0.3 timeout fixes, exit status, progress output, this documentation; v4.0.4 `ping` timeout and payload size, the tag-only release pipeline |

When a patch changes something a script could observe (v4.0.3's exit status is the example), the changelog says so plainly and in bold, rather than the version pretending it did not happen.

**The tag message and the release commit carry the story.** A tag is annotated, with a message of the form `vX.Y.Z: one-line summary` followed by the changelog, and the commit it points at carries the changelog too. `make release` writes the commit from `CHANGELOG.md`; the release run makes the tag from the same two, after the approval; the GitHub release notes are the changelog's section for the tag.

**Built whole, approved, then published.** A release is built and checked before anything is published, and published only when the maintainer approves it ([The approval gate](tech-ci.md#the-approval-gate)): no one sees a half-made release, and a tag only exists for a release that went out.

## Making a release

A release takes **two commands**: `make release-start` when the sprint begins, and `make release` on release day. Everything that used to be typed by hand - the version, the date, the order of the steps - is done by them, and the second one can always be run again after it stops. The steps below use **v4.4.0** as the example; put your version in its place.

### Before your first release

Once per machine, check that you have what `make release` uses:

```bash
gh auth status          # logged in to GitHub as a maintainer of dmartsapp/shint
make check              # the local toolchain is complete: golangci-lint, govulncheck, actionlint
```

and that your SSH public key is in `.github/allowed_signers`: `make attest` signs the check report with it ([the signed local check report](tech-ci.md#the-signed-local-check-report)), and may ask for the key's passphrase.

### Step 1 - start the release branch (the first day of the sprint)

```bash
git switch main && git pull --ff-only
make release-start VERSION=4.4.0
```

You are now on `release/v4.4.0`, already pushed. It has two new things: a `## v4.4.0 - unreleased` heading at the top of `CHANGELOG.md`, and the branch's working page, **`branch_readme.md`**, made from a template with the milestone's link and due date and a **To do** checklist. First, the command also points v4.4.0's row in the roadmap of `main`'s README at that page (adding an `In progress` row if the release has none) and pushes `main`, so anyone reading the README can follow the release as it is built.

### Step 2 - do the work (during the sprint)

On `release/v4.4.0`, for every change:

1. **Commit and push it** (`git push`). A push to a release branch starts no workflow, so push as often as you like.
2. **Add its changelog entry** under `## v4.4.0 - unreleased` in `CHANGELOG.md`: one bullet, its first sentence in bold, saying what changed for users (and, in bold, if it is something a script could notice). Leave the heading as `unreleased` - the date is stamped on release day, never typed.
3. **Keep the working page current**: `branch_readme.md`'s targets, bugs and other changes, with their issues and commits, and its **To do** list - add what is left to do, check items off (`- [x]`) as they are done. `make release` will not publish while an item is unchecked: an item that will not make it goes to an issue on a later milestone instead.

Before release day, fill in the working page's **`Summary:`** line - one plain-language sentence about the release, which becomes its row in the roadmap of `main`'s README - and **`Includes:`** if another release is folded into this one (for example `Includes: v4.5.0`). If `main` gets commits of its own meanwhile, do nothing: `make release` merges them in.

### Step 3 - rehearse (optional, the day before)

```bash
make release VERSION=4.4.0 DRY_RUN=1
```

It runs everything up to the question in a throw-away clone, with pushing disabled, and prints what would be published - and, instead of stopping on them, the to-dos that are still open (a real `make release` stops on those). Read it; the last lines say where the clone is, to look at or delete.

### Step 4 - release (the last day of the sprint window)

```bash
make release VERSION=4.4.0
```

From any branch of a clean checkout: it switches to `release/v4.4.0` (made from origin's if this clone has none), brings it up to date with origin's and carries on from there; it stops if the two have diverged. On `release/v4.4.0` itself, `make release` alone does the same without switching.

What you will see, in order:

1. **`==> main`, `==> stamp`, `==> profile`, `==> the release commit`** - `main` merged in if it moved; the version, today's date and the README row stamped; the stamped tree [profiled](tech-testing.md#profiling) into `.profiling/v4.4.0/`; its [test coverage](tech-coverage.md) measured (`make coverage`), for the site's page and the README's badge; the release commit made, with the profile and the coverage in it. About five minutes, nearly all of it the profile.
2. **`==> checks on the release commit`** - `make attest` (the whole `make check`, signed), `make test-live` and `make release-check`. A few minutes; this is where it may ask for your SSH key's passphrase.
3. **`==> ready to publish v4.4.0`** - the commit, the date, the summary, the README row, the changelog's entries, and any issues still open on the milestone. Then the question:

   ```text
   Publish v4.4.0? This pushes main and starts the release run, which builds everything and then waits for your approval on GitHub before it publishes anything. [y/N]
   ```

   Answer **`y`** to go on. Anything else stops with nothing pushed.
4. **`==> main`, `==> Check on main`** - `main` pushed, then the wait for Check on that commit: about a minute with the signed report.
5. **`==> the release run`** - the Release workflow started on `main`. It builds and checks everything - the binaries, the packages, the images - and makes the GitHub release as a **draft**, publishing nothing. About five minutes.
6. **`==> built - waiting for your approval`** - it prints the draft's link and the run's, and waits:

   ```text
     the draft:   https://github.com/dmartsapp/shint/releases/tag/untagged-...
     approve it:  https://github.com/dmartsapp/shint/actions/runs/...  >  Review deployments  >  release  >  Approve and deploy
   ```

   **Look at the draft** - its notes, its files - and approve on GitHub (the run's page, **Review deployments**, tick `release`, **Approve and deploy**), or with GitHub's mobile app. Only then is anything published: the tag `v4.4.0` is made on the commit the run built, the draft becomes the release, the images get their tags, and the Homebrew tap, the apt and dnf repository and winget follow. About two minutes. To stop the release instead, **Reject** - nothing is published.
7. **`==> v4.4.0 is released`** - the run watched to the end, every job's result printed, the binaries counted - each with its checksum and its two SBOMs - the images' SBOMs and Grype reports and the govulncheck report looked for, this machine's binary downloaded and its checksum, attestation and `--version` checked, the milestone closed. Done.

`make release` can be stopped (Ctrl+C) while it waits at the gate: the run keeps waiting, and approving on GitHub publishes the release all the same; run `make release` again to watch the rest and do the checks.

### Step 5 - if it stops

It prints `release: STOPPED - ` and the reason. Fix what it says and run `make release` again: it recognises what is already done and carries on.

| It stopped at | What it means | What to do |
|---|---|---|
| `the working tree has uncommitted changes` | Something is not committed | Commit it (or `git stash`), then `make release` |
| `there is no release/v4.4.0` | The version is wrong, or the release was never started | Check the version; start it with `make release-start VERSION=4.4.0` |
| `have diverged` | This clone's `release/v4.4.0` and origin's both have commits the other lacks | Look at both (`git log --oneline --left-right release/v4.4.0...origin/release/v4.4.0`), bring them together (`git pull --rebase` or a merge), push, `make release` |
| `has no 'Summary:' line` | The working page has no summary | Write the `Summary:` line in `branch_readme.md`, commit, `make release` |
| `to-do item(s) in branch_readme.md are still open` | Something on the **To do** list is not checked off | Finish it and check it off (`- [x]`), or move it to an issue on a later milestone and remove it; commit, `make release` |
| `has no entries yet`, or `says '...', not 'unreleased'` | The changelog section is empty, or its heading was dated by hand | Add the entries / put the heading back to `## v4.4.0 - unreleased`, commit, `make release` |
| `does not merge cleanly` | `main` moved and conflicts with the branch | `git merge origin/main`, resolve, `git commit`, `make release` |
| `The stamping was undone` | `make profile` failed, or wrote no run | Nothing was committed or pushed, and the branch is as it was. Fix, commit, `make release` |
| `failed. The release commit was taken back off` | `make attest`, `make test-live` or `make release-check` failed | Nothing was pushed and the branch is as it was. Fix, commit, `make release` |
| You answered anything but `y` | - | Nothing was pushed. `make release` again when ready (it asks again), or take the release commit off with the `git reset` it printed |
| `Check on main ended 'failure'` | `main` has the release commit; nothing was started | A flake: `gh run rerun <run-id>` (the id is in the message), then `make release`. A real problem: fix it forward on `main`, then `make release` - the run builds `main`'s tip |
| `ended '...' and vX.Y.Z was not tagged` | The build failed, the approval was rejected, or a publish job did not run: nothing was published, and the version is not used up | Read the run (its failure issue names the step). Fix it - on `main`, if the code is wrong - and `make release`: a new run builds again and replaces the draft |
| `is published, but something above failed` | The release is public; a publish step, the asset count or the binary check failed | Re-run the failed jobs of the run (**Re-run failed jobs**, or `gh run rerun <run-id> --failed`) - nothing is built again - then `make release` to check again. If the content is wrong, the answer is the next patch release |

### Step 6 - afterwards

Nothing. `main`'s README already shows the release, its row links to `releases/v4.4.0.md` - the working page, moved there by the release commit - which is on `main` as the release's record, and the milestone is closed. The release branch can stay: it is history. The next sprint starts again at step 1.

### What `make release` does, stage by stage

| Stage | What happens | Reversible? |
|---|---|---|
| Preflight | A clean tree; the tag is free; the changelog section has entries and still says `unreleased`; the working page has a `Summary:` and nothing unchecked under **To do**. The milestone's open issues are listed. | - |
| Main | If `origin/main` moved since the branch was cut, it is merged in. A conflict stops here. | yes |
| Stamp | `branch_readme.md` moves to `releases/vX.Y.Z.md`; the version from the branch name and **today's date from the clock** go into `main.go`, the changelog heading and the page's title; the release's roadmap row goes into `readme.md` (`readme-reconcile.py --summary`), now linking to the record; then the README's and the Limitations page's [generated parts](#generated-parts-of-the-readme) are written again (`readme-generate.py`). | yes |
| Profile | `make profile TAG=vX.Y.Z` on the stamped tree: runtime stats, profiles and the machine they were measured on, into `.profiling/vX.Y.Z/<time>/` ([Profiling](tech-testing.md#profiling)). A failure undoes the stamping. Then the site is rebuilt (`docs/build.py`), its [Performance](tech-performance.md) page now including this release. | yes |
| Release commit | Its message is generated from the changelog (see [Commit messages](#commit-messages)); the profile is part of it. | yes |
| Checks | [`make attest`](tech-ci.md#the-signed-local-check-report) - the whole `make check`, signed and attached to **this exact commit** - then `make test-live`, then `make release-check`. A failure takes the release commit back off the branch. | yes |
| **Publish v4.4.0? [y/N]** | The summary of what is about to go out. The one question. | - |
| Main | `main` is fast-forwarded to the release commit and pushed; then the wait for [Check](tech-ci.md#check-after-a-merge-to-main) on that commit. A red Check stops here: nothing is started. | a commit on `main` stays, but nothing is published |
| Build | The Release workflow started on `main` (`gh workflow run release.yaml --ref main`): everything built, checked and attested, the release drafted, the images pushed by digest. It stops at the gate, and `make release` prints the draft and where to approve. | yes: nothing is published, and a new run replaces the draft |
| **Approve** (on GitHub) | The maintainer looks at the draft and approves the run's `release` environment. Then the run makes the annotated tag - `vX.Y.Z: <Summary>` and the changelog - on the commit it built, publishes the draft on it, tags the images, and updates the tap, the package repository and winget. | **no** |
| Verify | The run watched to the end, every job's result printed; the binaries counted against the previous release's, and each checked for its checksum and its CycloneDX and SPDX SBOMs; each image's SBOMs and Grype report, and `govulncheck.txt`, looked for; this machine's binary downloaded and its checksum, [attestation](install.md) and `--version` checked; the milestone closed if it has no open issues. | - |

**Main first, then the run, then the approval.** `main` is pushed and Check passes on it before the run starts, so the build is of a commit something outside this machine has checked; `make attest` makes that wait about a minute (`check-quick`) instead of the whole suite. The run then builds everything before anything is published, and the irreversible part - the tag, the release, the image tags - happens only after the maintainer has looked at the result and approved it. The script does the waiting, so the order cannot be got wrong.

**Options:** `NO_ATTEST=1` uses `make check` instead of `make attest` (Check on `main` then runs the whole suite, about three and a half minutes); `SKIP_LIVE=1` leaves out the live smoke test; `RELEASE_YES=1` answers the question for you - for automation only.

:::note Doing it by hand
`.github/scripts/release.py` is the reference for the order. By hand, the same release is: merge `origin/main` into the branch if it moved; set `Version` in `main.go`; date the changelog heading with today's date; run `python3 .github/scripts/readme-reconcile.py --tags-file <every tag and its date, plus the new one> --tag vX.Y.Z --summary "<Summary>"`; `python3 docs/build.py`; `make profile TAG=vX.Y.Z`; commit everything, `.profiling/` included, with the generated message; `make attest`; `make release-check`; push `main`; wait for Check; `gh workflow run release.yaml --ref main`; when the run waits at the gate, look at the draft and approve it on the run's page.
:::

## Tag format

- `v` + `MAJOR.MINOR.PATCH`, **digits only**: `v4.0.3`. The workflows match `v[0-9]+.[0-9]+.[0-9]+` and nothing else - no `-rc1`, no `+build`, no letter suffixes.
- **Annotated**, never lightweight, so a tag has an author, a date and a message: `vX.Y.Z: <Summary>` and the changelog's section. Since v4.6.0 the release run makes it, after the approval (`.github/scripts/release-tag.sh`, through GitHub's API), so its tagger is the workflow (`github-actions[bot]`) and its approver is in the environment's history; tags up to v4.5.2 were made by `make release` on the maintainer's machine.
- The tag points at the commit that contains the version bump and the changelog - the tip of `main` the run built - and the run checks it does.
- **Nobody pushes a release tag.** No workflow starts on a tag any more, so a tag pushed by hand would publish nothing - and would make the [guard](tech-ci.md#the-release-guard) refuse that version's release run. Don't.

:::note History you will see in the tag list
Tags up to `v2.2.6` predate the current process, and the list contains a run of letter-suffixed tags (`v2.2.2a`, `v2.2.4ae`, ...) that appear to have been created while the CI pipeline was being developed. They are historical; the current rule is one tag per real release. Since v4.0.4 a tag like those - or `v3.0.0-dryrun-test`, which once started a build - would start nothing: the pattern no longer matches it. The tags that are real releases (`v3.0.0`, `v3.1.0`, `v4.0.0` ... `v4.0.3`) all match.
:::

## Branches and cadence

`main` always contains the latest release. A repository ruleset (`protect_mother`) forbids deleting it and forbids non-fast-forward pushes to it, so its history is linear: a release is a fast-forward of `main`, and the tag, the release branch tip and `main` all end up on the same commit. No other branch is restricted.

**One release branch per release: `release/vX.Y.Z`**, created from `main` when the release's sprint starts, pushed at once, and ending with the release commit. Never name a branch like a tag: a branch and a tag both called `v4.0.1` make `git` warn that the name is ambiguous. The older version-named branches on the remote (`v3`, `v3.1`, `v4.0.0`, `v4.0.1`) are history and are left alone.

**Cadence: one release every two weeks, one at a time.** A sprint is two weeks, Monday to Sunday. The roadmap in `main`'s README lists the planned releases and their sprint windows.

**Ready is not published.** Finishing early does not mean shipping early: finished work waits on its branch, and the release happens on the last day of the sprint window. That keeps the cadence predictable for users, and keeps `main` - which the documentation site deploys from, and whose `main.go` gives the site its version - in step with what is actually published. An urgent fix does not have to wait for its window; it is released as soon as it is ready.

**The working page is `branch_readme.md`.** A release branch keeps what it is for - the milestone's targets, the bugs it fixes, what changed, and a **To do** checklist - in `branch_readme.md` at its root, updated as the branch moves, alongside the milestone's issues: the page is the branch-level tracking, the issues the project-level one. Two lines in it are read by `make release`: **`Summary:`**, one plain-language sentence that becomes the release's row in the roadmap of `main`'s README, and **`Includes:`**, releases folded into this one, if any; and it will not publish while a to-do is unchecked. The release commit moves the file to [`releases/vX.Y.Z.md`](https://github.com/dmartsapp/shint/tree/main/releases), so it merges into `main` as the release's record and `main` never has a `branch_readme.md`. (Up to v4.2.2 the working page was the branch's own `readme.md`; those branches still have it, and v4.2.2's record is also in `releases/`.)

**The README changes with the release.** It is the project README - every milestone (the roadmap), the releases, the install and usage overview - and it shows the latest release dynamically (the release badge and the download link point at "latest"). Each release's row links to its tracking page: `make release-start` points it at the branch's `branch_readme.md` (live, while the release is built), and the release commit writes the row - from `Summary:` - pointing at `releases/vX.Y.Z.md`, so the README is right the moment `main` has the release. Anything else the release changes in the README - a new command's row, a platform it now supports - is edited on the release branch like any other file and reaches `main` with the release, in the same fast-forward. A correction that cannot wait for a release is a README-only commit on `main`; `make release` merges `main` into the branch first, so the next release keeps it.

What each kind of push starts (see [CI/CD workflows](tech-ci.md)):

| Push | Starts |
|---|---|
| a `release/**` branch | nothing |
| `main` (a merge) | the documentation site deploy, CodeQL and the [Check](tech-ci.md#check-after-a-merge-to-main) workflow (`make check`) - but no release workflow. Nothing at all if the push only changes `.github/`, apart from the site deploy and CodeQL, which GitHub manages |
| a tag, of any form | nothing (since v4.6.0 a release is started by `make release`, not by a tag) |

And what a person starts: `make release` (or `gh workflow run release.yaml --ref main`) starts the release run - the build, then the gate, then, once approved, the publish. Started on another branch, or for a version not stamped or already released, the [guard](tech-ci.md#the-release-guard) refuses it and nothing is built or published.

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

`--version` prints that string, then the Go toolchain the binary was built with and its platform, in brackets, as `go version` writes them: `v{{version}}/<full commit sha>/<UTC build time> (go{{go}} linux/amd64)` (since v4.2.3). So a release binary is traceable to an exact commit, moment and toolchain, and a source build tells you which release it descends from.

**The documentation never hard-codes the current version.** A page that shows it - an install example, a tag list - writes `\{{version}}` (`{{version}}`), `\{{minor}}` (`{{minor}}`) or `\{{major}}` (`{{major}}`), and `docs/build.py` fills them in from `main.go`, so a release edits no page. The Go release shint is built with is the same: `\{{go}}` (`{{go}}`), from `go.mod`'s `go` line, so moving to a new Go edits no page either. A backslash keeps one literally: `\\{{version}}`.

## Generated parts of the README

Some of the README and the [Limitations](limitations.md) page change with every release, and after v4.5.0 none of those changes were made: the platform table still said v4.4.0, the planned rows described old plans, the Limitations page listed three bugs v4.5.0 had fixed, and Homebrew sat under "Later" ([#134](https://github.com/dmartsapp/shint/issues/134)). So those parts are no longer written by hand. `.github/scripts/readme-generate.py` (`make readme`) writes them from where the facts are kept:

| What | Where it comes from | Checked by `make check` |
|---|---|---|
| The README's platform grid, and how many builds have results | The platform tests' committed results files, [`test/platforms/results/`](tech-testing.md#platform-tests) - `<os>-<arch>.txt` for a run as a normal user, `<os>-<arch>.root.txt` as root or administrator - plus the two platforms `make check` itself runs on | yes |
| The Limitations page's "Last run" column | The same files: each run's release, system, user and counts, linked to its file. The row's platforms are the binaries named in its "Binaries" column; the "Notes" column is written by hand and kept | yes |
| The Limitations page's open bugs | The open issues labelled `bug` | no (needs GitHub) |
| The Roadmap's planned rows | The open milestones: the release's `Summary:` from its working page while `release/vX.Y.Z` exists, otherwise a `Summary:` line in the milestone's description; a row links to the working page while the branch exists. A milestone with no row gets one; a planned row with no open milestone is flagged | no (needs GitHub) |
| The README's install channels | Not written, checked: every channel the release workflow publishes (Homebrew, apt and dnf, Docker; winget once Microsoft has listed it) must be in the Install section | yes |

Each written part sits between `<!-- generated: NAME ... -->` and `<!-- end generated: NAME -->`, so the script touches nothing else, and the site's builder leaves the markers out. **When:** `make release` writes all of it into the release commit, so `main` is right the moment the release lands; `make readme` does it at any time; and `make check` fails when the offline parts - the platform parts and the install channels - drift, so a committed results file and its README cell always travel together. A platform's results are committed on the release branch when a tester's file comes in, and reach `main` with the release.

## README after a release

`main`'s README is written by hand, and a hand-kept README drifts: after v4.2.0 it still said v4.0.4 was the newest release, and a donate line that had been queued on a branch never landed. `.github/scripts/readme-reconcile.py` reads the README as it is and changes only what the release facts say it should:

| What | Where it comes from | What it does to the README |
|---|---|---|
| Released, and on which day | The release **tags** in git (the date in the tagger's own timezone) | A planned row becomes `Released Sep 21`; a tag with no row gets one, in version order; a wrong date is corrected |
| The text of a release's row | The release's **`Summary:`** (`--summary`, from `make release`); otherwise the **changelog** section's opening sentence (else its first bullet), for a row that does not exist yet | With a summary, the row says it; without one, a hand-written row keeps its wording |
| Releases folded into another | The working page's **`Includes:`** (`--folded`) | Their rows become `Shipped in vX.Y.Z` |
| The sprint window of a coming release | The GitHub **milestones** (their due date, two weeks back) | `Nov 2 - Nov 15` follows the milestone |
| A command the Commands table lacks | The binary's own `--help` | A row with the command's short description, for a human to complete |
| What every README must have | The script | The tagline's expansion, the badge row **with the donate button**, and the support line at the bottom are put back if missing |

It **warns and never guesses** about what it cannot know: a row that says Released but has no tag, a release still planned although a later one shipped, a release that came out ahead of its sprint window, and - without a summary - a row whose text was written as a plan. It is idempotent - a second run changes nothing - and it fails closed: a README without the Roadmap table, or with a different shape, is refused rather than guessed at.

**`make release` runs it in the release commit**, with the new tag and today's date, `--tag`, `--summary` and `--folded`, so `main`'s README has the release's row the moment `main` has the release. For the few minutes between the push of `main` and the end of the release pipeline, the row says Released while the assets are still being built.

**The `README Reconcile` workflow** ([CI/CD](tech-ci.md#readme-reconcile)) still runs after every release tag, as a safety net: after a release made with `make release` it finds the README already right and does nothing. When it does find work - a release made another way - it pushes `readme/main-vX.Y.Z` and opens a pull request (or, where the repository does not let Actions open pull requests, an issue that links the branch). **By hand**, on any machine with the repository:

```bash
make readme-reconcile TAG=v{{version}}          # a branch readme/main-v{{version}} off origin/main, one commit, nothing pushed
git diff origin/main                       # read it, and the warnings the command printed
make readme-reconcile TAG=v{{version}} PUSH=1   # ... or in one go: push it and open the pull request
```

**When it may commit by itself.** Only a **clean** reconcile may go straight to `main` (`AUTO_COMMIT=1`), and clean means all of: the script has **no warnings**, the commit changes **`readme.md` and nothing else**, the README **link check** (`docs/build.py --check`) passes, and the push is a **fast-forward**. The commit carries `[skip ci]`. If any of the four fails, the script says which and takes the branch-and-pull-request path instead. The workflow does not ask for it.

## When a release goes wrong

- **Never move or delete a published tag.** Binaries and images built from it are already out there; a moved tag makes the source disagree with what people have.
- **A bug in a published release:** fix it, and publish the next patch version.
- **`make release` stopped:** read why, fix it, and run `make release` again - it carries on from where it stopped ([Making a release](#making-a-release)). Before the question nothing has left your machine; before the approval nothing is public; after it, the stop message says what is.
- **The build failed** (before the gate): nothing was published and the version is not used up. Fix it and `make release`: a new run builds again and replaces the draft. This is what used to cost a version - v4.5.1 became v4.5.2 for a step that failed after the release went out.
- **You rejected the release at the gate:** nothing was published; the draft stays, unseen, until the next run replaces it (or delete it on the releases page).
- **A publish step failed** (a flaky registry login, say, after the approval): re-run the failed jobs (`gh run rerun <run-id> --failed`) - they use what the build made. Only if the *content* was wrong does it need a new version.
- **The guard refused the run** (`verify-tag` is red): nothing was built or published; its annotation says why - another branch, a version not stamped, or a version already released.
- **A release published by mistake:** if nothing has been downloaded, remove the release and the image tags first, then the tag, and say so. This is the one case for deleting a tag, and it should be a deliberate, announced act.

## Rehearsing a change to the release flow

A release's own steps are rehearsed by the gate: everything is built and looked at before it is published. A change to **the release flow itself** - `release.yaml`, the scripts it runs, `release.py`, the `Dockerfile`'s release stage - needs more, because the first real run of the new flow would otherwise be a real release. Such a change is rehearsed first in a **throw-away repository**: a public copy of the repository, used for one rehearsal and then deleted. It is not done for every release - only when the flow changes.

**Public, deliberately.** Actions minutes are free on public repositories and attestations work there; a private repository costs minutes on every run and cannot make attestations without a paid plan. The code is public already; the throw-away repository's name and description say what it is.

1. **Make the release commit**, without publishing anything: `SKIP_LIVE=1 RELEASE_CHECK_CMD="echo 'left to the rehearsal repository'" make release DRY_RUN=1` - the real stamping, profile and `release-check` in a throw-away clone; the last lines say where it is.
2. **Make the repository** (`farhansabbir/shint-rehearsal-<version>`, public, description "Throw-away release rehearsal of dmartsapp/shint - not a release; deleted after the run"), with Discussions on and Pages off. Give it the environment `release` with the maintainer as required reviewer, and the label `ci-failure`. Leave out every publishing secret: the tap, the package repository and winget then skip, as in a fork, and Docker Hub does not run there.
3. **Push its tags while Actions is off** (Settings > Actions > Disable): the release tags let README Reconcile and the release notes find the previous release. Then turn Actions on and disable the daily vulnerability check there (`gh workflow disable vulncheck-daily.yaml -R <repo>`).
4. **Push the release commit as its `main`**, in two pushes - its parent first, then the release commit (`git push <remote> HEAD~1:refs/heads/main && git push <remote> HEAD:refs/heads/main`): a new repository's first push has nothing to compare with, so Check's `paths-ignore` lets it run nothing. Check runs `make check` on the release commit there. When it is green, start the run (`gh workflow run release.yaml -R <repo> --ref main`), look at its draft at the gate, approve, and watch the publish.
5. **Read the result**: every job, the draft's files, the image check, the tag and the release. Anything that failed is fixed on the release branch, and the rehearsal repeated (force-push the new release commit; delete the rehearsal's tag and release first if it got that far).
6. **Keep the evidence, then delete the repository** - the run's log (`gh run view <id> -R <repo> --log > rehearsal.log`) and what it found go into the release branch's working page; then `gh repo delete <repo> --yes` and `gh api -X DELETE /user/packages/container/<repo>` (its GHCR image is a package of its own). The maintainer deletes it: it needs the `delete_repo` and `delete:packages` scopes.

What a rehearsal **cannot** show: anything that needs the real secrets - Docker Hub, the signed packages and the repository push, the tap, winget. Those steps are re-runnable on their own after the gate, so a failure there in the real release costs a re-run, not a version.

The first rehearsal (2026-12-12, v4.6.0, of the images built from the release binaries, #131) found two faults before they could reach a release: a README change on the release branch that `release-check` refuses, and a Slack table still naming the images' old dependencies. It also showed why a release cannot be built in one repository and published from another: the attestations name the repository that built the files.

The second rehearsal (2026-12-12, v4.6.0, of the approval gate itself, #128) built everything in five minutes, stopped at the gate with the draft hidden, no tag and the images untagged - and then, approved, published nothing: the publish jobs had no `if:` of their own, so Docker Hub's planned skip further up skipped them too, and the run still ended green. Fixed with an explicit `if:` on every publishing job, held by the [trigger rule](tech-ci.md#the-approval-gate), and `make release` now requires the tag and a published release before it says a release is out. It also found that a new repository's first push runs no Check (step 4). Repeated with the fix, the approval published it: the annotated tag on the built commit (made by the run), the release out of draft, the five image tags on the attested digest, the tap, packages and winget left alone for want of their secrets. One job, GHCR tags, failed once with a bare exit 255 just after its tags were pushed - not reproduced on a second try, on GitHub or on a test host; `image-tags.sh` now reads `docker`'s whole output before parsing it and says which call failed. **Re-run failed jobs** on that job alone finished the release, as the gate promises: nothing was built again, the run went green and announced itself.

## The module path

Since v4.2.0 `go.mod` declares `module github.com/dmartsapp/shint/v4`. Go requires the major version in the module path for v2 and above, so before that - with the path `github.com/dmartsapp/shint` and v4 tags - `go install github.com/dmartsapp/shint@v4.x` could never work. From v4.2.0, `go install github.com/dmartsapp/shint/v4@latest` (or `@v4.2.0`) does. The older tags, v4.0.0 to v4.0.6, keep the old path: a published tag is never changed, so they cannot be `go install`ed and never will be.

Changing the path was a breaking change for anyone importing the packages (`lib` and `lib/handlers`). Nobody does - shint is distributed as binaries and images - so it was judged safe (the decision is on the issue that tracked it). Every import inside the repository uses the new path. The next major version would need the next suffix, `/v5`.
