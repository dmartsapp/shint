---
title: CI/CD workflows
lead: The GitHub Actions workflows - Release, which a release-candidate tag vX.Y.Z-rc.N starts, Check, which a merge to main starts, the checks of a pull request into a release line, and the daily vulnerability check - what triggers them, what each job does, what it hands on to the next, and how to watch them.
description: Documentation of shint's GitHub Actions - the Release workflow (lint, vulnerability check, binaries and the GitHub release, Docker Hub and GHCR images, the two approval gates, the release assurance reports, the Slack and Discussions announcement), Check, the pull request checks and the daily vulnerability check - plus the GitHub-managed automation around them.
section: Technical
order: 5
nav: CI/CD workflows
---

## Overview

How the workflows fit into the whole road, from a change to a release and the live site, is on [The whole process](tech-process.md).

A release is **two runs**, each started by a tag and by nothing else - not a push to any branch, not a pull request - so that a release is never half-published ([#128](https://github.com/dmartsapp/shint/issues/128)) and each line releases on its own ([#171](https://github.com/dmartsapp/shint/issues/171)):

**[The rc run](#the-release-workflow)** (`.github/workflows/release.yaml`) is started by **a release candidate tag**, `vX.Y.Z-rc.N`, which `make release` makes and pushes on the stamped release commit of the line, `release/vX.Y`:

1. **Build** - nothing anyone else can see changes. The guard checks the commit (stamped, attested, on its line, the version not yet released); the checks, the 18 binaries, the deb and rpm packages and the two images are built, checked and attested; the rc's GitHub release is created as a **draft**, which only the repository's maintainers see, with every file on it; the images are pushed **by digest, with no tag**, so no `docker pull` finds them. The last build job writes the **build record** (`build.json`, the artifact `build-record`: the commit, the rc and the images' digests) for the final run.
2. **Gate 1 (rc)** - the run stops and waits for me to look at the draft (GitHub's environment `rc`, with a required reviewer). **Approve** it, and the rc is published as a GitHub **pre-release** - `vX.Y.Z-rc.N`, for anyone who wants to try it - and checked at once, from the outside, the way anyone can: its [assurance report](tech-release.md#release-assurance) goes on it. Reject it, or leave it, and nothing is published. Either way the run ends there.

**[The final run](#the-final-run)** (`.github/workflows/final.yaml`) is started by **the release tag**, `vX.Y.Z`, which `make release` makes - annotated, after asking - on the newest rc's commit, once that rc is a pre-release:

3. **Gate 2 (final)** - the guard checks the tag is on its newest rc's commit and that rc's run passed Gate 1, then the run waits (environment `release`). **Approve** it, and the release is published. Reject it, and the rc is announced on its own in Discussions, as a pre-release to test, with its report.
4. **Publish** - small steps, each re-runnable on its own, and nothing is built again: the release `vX.Y.Z` is created from the rc's files, the images get their tags (the digests in the build record, which the build attested), and the apt and dnf repository is updated - and, for the newest line only, Homebrew and winget; the release's own assurance report goes on it, main's README gets the line's new row, and the release is announced, with the report under the announcement. For the newest line, `make release` then merges the line into `main`.

**Only the newest line moves what "latest" means** - the GitHub release marked Latest, the images' `latest` and `{{major}}` tags, Homebrew and winget. A release of an older line, one minor back, gets its own version tags and `{{minor}}`, and apt and dnf, and nothing else ([Supported versions](supported-versions.md)).

**The release is only published for a tag that passed both gates.** A build that fails, or a rejection at Gate 1, leaves an rc tag and a draft and images no tag points at: fix it and run again - `make release` pushes the next rc, `vX.Y.Z-rc.N+1`. Every gate's name says which tag it is for (*Gate 1 (rc): publish v{{version}}-rc.2 as a pre-release*, *Gate 2 (final): release v{{version}} from v{{version}}-rc.2*), so two rcs waiting side by side cannot be mixed up, and the final run refuses a tag that is not on the newest rc. Before v4.6.0 a pushed `vX.Y.Z` tag started the whole release, and a step that failed after the GitHub release went out left a release half-published (v4.5.1's apt and dnf step, [#126](https://github.com/dmartsapp/shint/issues/126)); for v4.6.0 one run held both gates, and made the tag itself after Gate 2.

Everything each run does is a job of its workflow, so the run's graph on GitHub shows what waits for what, and the last two jobs get every job's result - one opens an issue when something failed, the other posts the outcome to Slack (and, in the final run, announces a published release). Each run has **one result**: green only when every part passed.

**No check runs on a push to `main`** (since v4.6.1, #171): `main` takes no work of its own - each line is checked by its pull requests and by `make attest` before its rc - so the Check workflow is gone. The [daily vulnerability check](#the-daily-vulnerability-check) runs on its schedule, and [Scorecard](#openssf-scorecard), which reads the repository's settings rather than the code, still runs on a push to `main`.

**[Pull request](#the-checks-of-a-pull-request)** (`.github/workflows/pull-request.yaml`) runs `make check`, `govulncheck` and the Go tests on Windows for a pull request into a release line, `release/vX.Y`, before it is merged - once a first check has found it is one the line takes. It can read the code and nothing more: no secret, no environment, no write permission.

:::html
<div class="diagram">
<svg viewBox="0 0 800 400" role="img" aria-label="The Release workflow's jobs. Build: make release pushes the rc tag, which starts the run; verify-tag, then lint, vulncheck and hadolint side by side, then the binaries, then the two images from the binaries and the rc's GitHub release as a draft; the deb and rpm packages and the images' reports go on the draft. The gates: rc-gate in the environment rc publishes the rc as a pre-release; assure-rc puts the rc's assurance report on it; approve, in the environment release. Publish: the final tag and release from the rc's files, and the release's assurance report; then the image tags, the Homebrew tap, the package repository and winget. Last, the failure issue and the announcement.">
  <defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z"/></marker></defs>
  <text class="sub" x="10" y="20">BUILD - nothing anyone else sees changes</text>
  <rect class="box accent" x="6" y="118" width="104" height="52" rx="10"/>
  <text class="h" x="58" y="140" text-anchor="middle">make release</text>
  <text class="sub" x="58" y="158" text-anchor="middle">pushes vX.Y.Z-rc.N</text>
  <path class="arrow" d="M110 144H130"/>
  <rect class="box" x="130" y="118" width="110" height="52" rx="10"/>
  <text class="h" x="185" y="140" text-anchor="middle">verify-tag</text>
  <text class="sub" x="185" y="158" text-anchor="middle">stamped, attested</text>
  <path class="arrow" d="M240 144C252 144 252 52 266 52"/>
  <path class="arrow" d="M240 144H266"/>
  <path class="arrow" d="M240 144C252 144 252 236 266 236"/>
  <rect class="box" x="266" y="32" width="112" height="40" rx="9"/><text class="h" x="322" y="57" text-anchor="middle">lint</text>
  <rect class="box" x="266" y="124" width="112" height="40" rx="9"/><text class="h" x="322" y="149" text-anchor="middle">vulncheck</text>
  <rect class="box" x="266" y="216" width="112" height="40" rx="9"/><text class="h" x="322" y="241" text-anchor="middle">hadolint</text>
  <path class="arrow" d="M378 52H410"/>
  <path class="arrow" d="M378 144C394 144 394 52 410 52"/>
  <path class="arrow" d="M378 236C394 236 394 52 410 52"/>
  <rect class="box" x="410" y="32" width="128" height="40" rx="9"/><text class="h" x="474" y="57" text-anchor="middle">binaries (x18)</text>
  <path class="arrow" d="M474 72V124"/>
  <path class="arrow" d="M420 72C398 96 396 222 410 236"/>
  <rect class="box" x="410" y="124" width="128" height="40" rx="9"/><text class="h" x="474" y="141" text-anchor="middle">docker-hub</text><text class="sub" x="474" y="157" text-anchor="middle">by digest, no tag</text>
  <rect class="box" x="410" y="216" width="128" height="40" rx="9"/><text class="h" x="474" y="233" text-anchor="middle">ghcr</text><text class="sub" x="474" y="249" text-anchor="middle">by digest, no tag</text>
  <path class="arrow" d="M538 52H580"/>
  <rect class="box" x="580" y="32" width="206" height="40" rx="9"/><text class="h" x="683" y="57" text-anchor="middle">github-release (rc draft)</text>
  <path class="arrow" d="M629 72V98"/>
  <path class="arrow" d="M737 72V98"/>
  <rect class="box" x="580" y="98" width="98" height="36" rx="9"/><text class="h" x="629" y="120" text-anchor="middle" style="font-size:11px">deb, rpm</text>
  <rect class="box" x="688" y="98" width="98" height="36" rx="9"/><text class="h" x="737" y="120" text-anchor="middle" style="font-size:11px">image reports</text>
  <path class="arrow" d="M538 144C560 144 570 150 600 150H760V134"/>
  <path class="arrow" style="marker-end:none" d="M538 236C566 236 570 150 600 150"/>
  <text class="sub" x="584" y="166">GATES</text>
  <path class="arrow" d="M629 134V176"/>
  <path class="arrow" d="M737 150V176"/>
  <rect class="box accent" x="580" y="176" width="206" height="40" rx="9"/><text class="h" x="683" y="193" text-anchor="middle" style="font-size:12px">rc-gate, assure-rc, approve</text><text class="sub" x="683" y="209" text-anchor="middle">environments: rc, release</text>
  <text class="sub" x="584" y="234">PUBLISH - small steps, nothing rebuilt</text>
  <path class="arrow" d="M683 216V244"/>
  <rect class="box" x="580" y="244" width="206" height="40" rx="9"/><text class="h" x="683" y="261" text-anchor="middle">publish</text><text class="sub" x="683" y="277" text-anchor="middle">tag, release from the rc; assure</text>
  <path class="arrow" d="M603 284V306"/>
  <path class="arrow" d="M655 284V306"/>
  <path class="arrow" d="M711 284V306"/>
  <path class="arrow" d="M763 284V306"/>
  <rect class="box" x="580" y="306" width="46" height="36" rx="9"/><text class="h" x="603" y="328" text-anchor="middle" style="font-size:11px">tags</text>
  <rect class="box" x="630" y="306" width="50" height="36" rx="9"/><text class="h" x="655" y="328" text-anchor="middle" style="font-size:11px">brew</text>
  <rect class="box" x="684" y="306" width="54" height="36" rx="9"/><text class="h" x="711" y="328" text-anchor="middle" style="font-size:11px">apt, dnf</text>
  <rect class="box" x="742" y="306" width="44" height="36" rx="9"/><text class="h" x="764" y="328" text-anchor="middle" style="font-size:11px">winget</text>
  <text class="sub" x="584" y="362">then make release moves main</text>
  <rect class="box" x="266" y="340" width="160" height="38" rx="9"/><text class="h" x="346" y="364" text-anchor="middle">report-failure</text>
  <path class="arrow" d="M426 359H460"/>
  <rect class="box accent" x="460" y="340" width="100" height="38" rx="9"/><text class="h" x="510" y="364" text-anchor="middle">announce</text>
  <text class="sub" x="10" y="350">last: they need every job,</text>
  <text class="sub" x="10" y="368">and get each one's result</text>
</svg>
</div>
:::

## Common ground

- **Trigger:** Release has `on: push: tags: ['v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+']`, and nothing else - `make release` pushes the rc tag; Check has `on: push: branches: [main]`. `pull_request` is only in [the checks of a pull request](#the-checks-of-a-pull-request), with `branches: [main]`, and `schedule` only in the [daily vulnerability check](#the-daily-vulnerability-check).
- **The guard:** Release's first job is `verify-tag`; every other job waits for it. See [The release guard](#the-release-guard).
- **The gates:** the rc is published (as a pre-release) only by `rc-gate`, in the environment `rc`; nothing else that publishes runs before `approve`, in the environment `release`, which waits for `rc-gate`. Each needs my approval. See [The approval gates](#the-approval-gates).
- **Go toolchain:** `actions/setup-go@v7` with `go-version-file: go.mod` and `check-latest: true`, so CI builds with the version the module declares (or the newest patch of it).
- **Checkout:** `actions/checkout@v5`.
- **Linter:** `golangci-lint` **pinned to `v2.15.0`**, installed by `golangci/golangci-lint-action@v9` (`install-only`; Check installs the same version with `go install`) and run by `make lint`: the default linters and [gosec](https://github.com/securego/gosec) (`.golangci.yml`), once for each of the eight systems shint is built for. It is pinned because `latest` once resolved to a build made with an older Go than the module targets and failed for that reason alone; and action v6 does not support golangci-lint v2. **A new Go can need a newer golangci-lint**: golangci-lint reads the compiled packages the module's Go writes with its own copy of `golang.org/x/tools`, so when a Go release changes that format, an older golangci-lint fails on every package it type-checks - Go 1.27.3 introduced format version 5, which golangci-lint v2.13.2 (x/tools v0.49.0) cannot read (`export data version 5 is greater than maximum supported version 4`) and v2.14.0 and later (x/tools v0.50.0 and later) can. It is the x/tools inside golangci-lint that matters, not the Go it was built with.
- **Vulnerabilities:** `golang/govulncheck-action@v1`.
- **Third-party code is pinned**: every action by commit SHA (see [Pinned actions and images](#pinned-actions-and-images)); the four tools downloaded directly - Syft, Grype, Dockle, Hadolint - by version and SHA-256 (`.github/scripts/install-tools.sh`).
- **Least privilege:** Release grants nothing at the workflow level (`permissions: {}`), and each job asks for what it needs: `contents: read` by default; `contents: write` only to draft the rc's release or add files to the draft (`github-release`, `linux-packages`, `release-files`), to publish the rc as a pre-release (`rc-gate`) and to make the tag and the release (`publish`) and to put the assurance report on the pre-release or the release (`assure-rc`, `assure`, which also have `attestations: read`); `packages: write` only to push to GHCR and to tag there (`ghcr`, `ghcr-tags`); `id-token: write` and `attestations: write` only where attestations are signed (`binaries`, the image jobs, `linux-packages`); `issues: write` only to open the failure issue; `actions: read` only to read the run's jobs (`report-failure`, `announce`, `gate-outputs`) and their logs (`release-files`); `checks: read` only to read the jobs' annotations (`gate-outputs`); `discussions: write` only to announce (`announce`). Each secret is read only by the jobs that use it: Docker Hub's by `docker-hub` and `docker-hub-tags`, the package signing key by `linux-packages` (the .rpm files) and `package-repo` (the repository), the Homebrew tap's deploy key by `homebrew`, the package repository's deploy key by `package-repo`, the winget token by `winget`, the Slack webhook by `announce`. **The keys that publish - the tap's, the package repository's and the winget token - appear only in jobs after the final gate**, and `make check` refuses a workflow where they do not ([The workflow trigger rule](#the-workflow-trigger-rule)).

## The release guard

The `verify-tag` job of `.github/workflows/release.yaml`, running `.github/scripts/verify-release.sh` and then `.github/scripts/verify-local-check.sh`. (The job keeps the id it had when a pushed `vX.Y.Z` tag started a release.) Its name says which rc it checks: *Verify v{{version}}-rc.1 (stamped, attested, on its line, tag free)*. The final run has a guard of its own ([below](#the-final-run)).

Anyone with write access can push a tag, so the first job decides whether this run may build a release, and which. A refusal skips every job but the announcement. It hands on the rc and the release (`rc`, `tag`, `version`, `minor` and `major`: `v{{version}}-rc.1`, `v{{version}}`, `{{version}}`, `{{minor}}`, `{{major}}`) as outputs, for every job that names them:

| Check | How | Refused when |
|---|---|---|
| Started by an rc tag | `github.ref` is `refs/tags/vX.Y.Z-rc.N` | Started by anything else. GitHub is not asked anything. |
| The version is stamped | `main.go`'s `Version` is `X.Y.Z`, the rc's version | `4.6.0-rc1`, `dev`, another version: `make release` stamps it |
| The changelog is stamped | `CHANGELOG.md`'s newest section is `## vX.Y.Z - YYYY-MM-DD` | `## vX.Y.Z - unreleased`, or another version on top |
| The commit is on its line | the [tag rules](#the-tag-rules) (`.github/scripts/tag-rules.py check`): the commit is in `release/vX.Y`, the rc's own X.Y (the job fetches every branch) | On another line, on `main` alone, or on no branch. Until v4.6.0 the commit had to be on top of `main`. |
| Not released yet | `gh api repos/<repo>/git/ref/tags/vX.Y.Z` answers 404 | The tag exists: that version was published, and a release is never built twice - stamp the next one. |
| The checks passed on it | the signed check report in `refs/notes/checks` (`make attest`), checked against the allowed signers on `main`'s tip, with `main` as the commit before - and its log, `make check`'s whole output in `refs/notes/check-logs`, whose SHA-256 must be the one the report signs; the log goes on the draft as `make-check.log.gz` | No report, a bad signature, a report for another commit, or no log or another log. |

- **It fails closed.** If GitHub cannot answer a question, the release is refused rather than assumed fine.
- **A refused release builds and publishes nothing** and opens no "CI Failure" issue: `report-failure` runs only when `verify-tag` passed and another job failed (`always() && needs.verify-tag.result == 'success' && contains(needs.*.result, 'failure')`). The refusal is one red `verify-tag` job with a plain-English annotation on the run, and the Slack message says the release was refused.
- **What it is not.** It protects against mistakes, not against someone who can edit workflow files - they could change the guard too. What it cannot be talked out of is the gates: approving needs the environments' reviewer.
- **Testing it.** The script has its own offline test, in throw-away git repositories with a fake `gh`: `bash .github/scripts/test-verify-release.sh` - each refusal (a ref that is not an rc tag must not reach GitHub at all), a commit on its line and on another, the tag existing or unknowable, and missing inputs.

## The tag rules

Every tag this repository uses has one shape and one place, checked by `.github/scripts/tag-rules.py` - by the [pre-push hook](#the-signed-local-check-report) before a tag leaves my machine, and by both release runs' guards again ([#171](https://github.com/dmartsapp/shint/issues/171)):

| Tag | Goes on | Made by |
|---|---|---|
| `vX.Y.Z-rc.N` | the stamped release commit of `release/vX.Y`: `main.go`'s `Version` is `X.Y.Z` and `CHANGELOG.md`'s newest section is `## vX.Y.Z - <date>` | `make release`; starts the rc run |
| `vX.Y.Z` | the commit of its newest rc, `vX.Y.Z-rc.N` | `make release`, after asking; starts the final run |
| `dev-vX.Y.Z-<label>` | a commit of a `dev/vX.Y.Z/<topic>` branch | by hand, to mark a point of work; starts nothing |

Any other tag is refused. A `v*` tag the Go module proxy has seen stays known to it even if deleted, so the hook says so when one is deleted. The rules have their own tests: `python3 .github/scripts/test_tag_rules.py`.

## The approval gates

Two jobs wait for me - one in each run - each in a GitHub **environment** with a **required reviewer**. An environment like that holds any job that names it until that person approves it, so the run stops, shows **Review deployments**, and waits - up to 30 days.

| | Gate 1: `rc-gate` (the rc run) | Gate 2: `approve` (the final run) |
|---|---|---|
| Environment | `rc` | `release` |
| Its name in the run | *Gate 1 (rc): publish v{{version}}-rc.N as a pre-release* | *Gate 2 (final): release v{{version}} from v{{version}}-rc.N* |
| Waits for | every build job | the final run's guard: the tag `vX.Y.Z` on the newest rc's commit, whose run passed Gate 1 - `make release` pushes it once the rc's assurance report is on the pre-release, to read first (whatever it found, the gate asks) |
| Links to (the environment's `url`) | the rc's draft | the rc's pre-release |
| Approve | the draft is published as the pre-release `vX.Y.Z-rc.N` (not marked latest) | `publish` and everything after it run; once the release is out, the rc's pre-release is deleted (its tag stays) |
| Reject, or leave it | nothing is published: the draft and the untagged images stay unseen | the rc stays a pre-release, announced on its own (`vX.Y.Z-rc.N pre-release`, with its assurance report); the tag `vX.Y.Z` stays, with no release on it - delete it before the next rc (`git push origin :refs/tags/vX.Y.Z`) |

What is ready at Gate 1: the draft with all its files (the binaries and packages with their checksums, and [four files with the rest](#the-release-files): `SHA256SUMS`, every attestation in `shint.intoto.jsonl`, every SBOM in `shint.sboms.zip`, and in `shint.reports.zip` the govulncheck report, the images' reports and the logs - `make check`'s whole output, which the signed report was built from, and every build job's log with an index of their results), and the two images pushed by digest and attested; the run's summary lists the images' digests. A rejection at either gate is not a failure: no failure issue is opened, and Slack says the rc was built but not published, or published as a pre-release but not released. `make release` takes the release commit off, and the next run pushes the next rc.

**Which rc a gate is for** is in its name, the run's name (*Release candidate v{{version}}-rc.N*) and the draft's title (*v{{version}}-rc.N - release candidate for v{{version}}*), because two rcs of one version can wait side by side - each has its own run, draft and pre-release. And the final run's guard takes only the newest rc of the version, so an older rc cannot be released by mistake.

| | Build (before the gates) | Publish (after) |
|---|---|---|
| Jobs | the rc run: `verify-tag`, `lint`, `vulncheck`, `hadolint`, `binaries`, `github-release`, `docker-hub`, `ghcr`, `linux-packages`, `release-files`, `gate-outputs` | the rc run: `rc-gate` (the pre-release) and `assure-rc` (its report); the final run, after Gate 2: `publish`, `assure`, `docker-hub-tags`, `ghcr-tags`, `homebrew`, `package-repo`, `winget`, `readme-row` |
| Visible to users | nothing: a draft, and images by digest only | the rc's pre-release; then the release, its tag, the image tags, the tap, the package repository, winget |
| A failure | Fix it and run again - `make release` pushes the next rc, which builds again | Re-run the failed job of the final run (**Re-run failed jobs**); it reads what the rc run made, and nothing is built again |

**The release is the rc's files.** The tag `vX.Y.Z` is on the commit the rc built, and `publish` creates the release on it from the rc's own assets, downloaded and uploaded unchanged - what was tested as the rc is what is released, byte for byte. Then the rc's pre-release is deleted, so the releases page shows the release and not a copy of it; the rc's tag stays, the record of what Gate 1 approved. An rc that was not released - rejected at Gate 2, or replaced by a newer rc - stays a pre-release.

**Why the gates are in GitHub, not in `make release`.** The approval is recorded where the release is: each environment's page lists every rc or release it let through, who approved it and when, next to the run that built it. And it holds whoever pushes a tag, by hand or by mistake: a run can build, but cannot publish on its own.

**The environments** (once, by me): Settings > Environments > **New environment** `rc` and `release` > **Required reviewers**: me (`farhansabbir`); **Deployment branches and tags**: *Selected*, with the tag rule `v*-rc.*` for `rc` and `v*.*.*` for `release` (a tag-triggered job deploys from the tag; since #171 Gate 2 runs on the final tag). Without them, the gates would run straight through - so a rehearsal repository has its own ([Rehearsing a change to the release flow](tech-release.md#rehearsing-a-change-to-the-release-flow)).

**Held by `make check`.** The [trigger rule](#the-workflow-trigger-rule) refuses a `release.yaml` without `rc-gate` in the environment `rc`, or with any publishing job or publishing secret at all; and a `final.yaml` without `approve` in `release`, a publishing job that does not wait for `approve`, a publishing job without its own `if:`, or a publishing secret used before it - so a gate cannot be dropped from either run by accident.

**Every publishing job states its own `if:`** - `!cancelled()` and the success of the job it waits for (`needs.approve.result == 'success'` for `publish`, `needs.publish.result == 'success'` after it). Without one, GitHub's implied `success()` looks at every job further up the chain, not just the ones named in `needs:`, so a job skipped on purpose - Docker Hub outside dmartsapp/shint - quietly skips the publish after an approval that passed, and the run still ends green. The second rehearsal found exactly that; `make release` now also refuses to call a release out unless the run made its tag and the release is published.

## The workflow trigger rule

**Only a tag, a pull request into a release line and two schedules run actions.** Nothing a branch can start may run a workflow, the things a person may start - the two release runs and the daily check - are held to rules of their own, and so are the pull request checks, the one workflow someone outside the project can start. That rule covers every workflow, including ones not yet written, so it is checked rather than remembered: `python3 .github/scripts/check-workflow-triggers.py`, run by `make workflows` and so by `make check`, reads the `on:` block of every file in `.github/workflows/` and fails on anything else.

| A workflow may be started by | Only in this shape |
|---|---|
| A release-candidate tag (**`release.yaml` only**: the rc run) | `push: tags: ['v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+']`, and nothing else; the file must have an `rc-gate` job with `environment:` `name: rc`, and no publishing job (`approve`, `publish`, `docker-hub-tags`, `ghcr-tags`, `homebrew`, `package-repo`, `winget`, `readme-row`) and no publishing secret (`HOMEBREW_TAP_DEPLOY_KEY`, `PACKAGES_DEPLOY_KEY`, `WINGET_TOKEN`) at all |
| A release tag (**`final.yaml` only**: the final run) | `push: tags: ['v[0-9]+.[0-9]+.[0-9]+']`, and nothing else; the file must have an `approve` job with `environment:` `name: release`, every publishing job must wait for it and have its own `if:` with `!cancelled()` and its predecessor's success, and the publishing secrets may appear only in jobs that wait for it |
| A merge to `main` | `push: branches: [main]` **with** `paths-ignore: ['.github/**']` (none uses it since v4.6.1: nothing runs on `main`) |
| Another workflow | `workflow_call` alone (a reusable workflow; none is used today) |
| A pull request into a release line (**one file only**: `pull-request.yaml`) | `pull_request: branches: ['release/v[0-9]+.[0-9]+']` and nothing else - no other key, no other event, never `pull_request_target`; and the file must have a top-level `permissions:` where every value is `read` or `none`, no `write` or `write-all` anywhere (so no job can ask for more), no secret at all, an `environment:` only in the job `approve` and only `name: pull-request`, a job `guard` that every other job waits for and an `approve` job that waits for every other job, and `github.head_ref` and `github.event.pull_request.*` (but its `number`) only as the whole value of an environment variable |
| The clock, or a person (**one file only**: `vulncheck-daily.yaml`) | `schedule:` with a single `- cron:` line, and `workflow_dispatch:` with no inputs - nothing else; and the file must have a top-level `permissions:` that is `read` for everything but `issues` and `discussions`, and use no secret but `GITHUB_TOKEN` and `SLACK_WEBHOOK_URL` |

Everything else - a tag trigger in any other file, `pull_request`, `schedule` or `workflow_dispatch` in any other file, `pull_request_target` anywhere, `workflow_run`, other branches, a bare `push:` - is refused, and so is any form the checker cannot read (it fails closed: the `on:` block must be written in block style). The check has its own tests (`python3 .github/scripts/test_check_workflow_triggers.py`), including one that runs it over the real workflow files. Today [the rc run](#the-release-workflow) uses the first shape, [the final run](#the-final-run) the second, [the pull request checks](#the-checks-of-a-pull-request) the fifth and the [daily vulnerability check](#the-daily-vulnerability-check) the last.

**Why a release is started by an rc tag.** A pushed `vX.Y.Z` tag started the release until v4.6.0, which made the final tag the first thing to exist and the last thing anyone could take back: a failure after it left the version used up and the release half-published. An rc tag costs nothing to use up - a failed or rejected rc is followed by the next - and the final tag is made last, only on an rc that passed its build and Gate 1, and the release follows only Gate 2 ([The approval gates](#the-approval-gates)). For v4.6.0 the release was briefly started by hand (`workflow_dispatch` on `main`); the rc tag replaced that before it was released, so the run builds the release branch's commit before `main` moves, and `main` only moves to a commit that was released.

**Why the one exception.** A vulnerability published between two releases would otherwise wait for the next `make check` or release to be found - the Go 1.27.4 advisories ([#119](https://github.com/dmartsapp/shint/issues/119)) were found a month late that way. The exception keeps the rule's point: a schedule always runs `main`'s own copy of the file, so no branch can change what it does, and the checker holds that file to permissions and secrets that let it open issues and comment, and nothing else - it builds and publishes nothing.

The GitHub-managed automation listed [below](#automation-github-manages) is not defined by workflow files, so this check cannot see it. Its default setups (CodeQL, Pages) have no path filter, so a merge that only touches `.github/` still redeploys the site and rescans; neither builds or publishes anything.

## Check after a merge to main

There is none since v4.6.1 ([#171](https://github.com/dmartsapp/shint/issues/171)). `.github/workflows/check.yaml` ran `make check` after every push to `main`; now no work is merged to `main` - it takes each newest line's release and the README rows - and a line is checked where its work goes in: [by every pull request](#the-checks-of-a-pull-request), and on its rc by `make attest` and the [rc run's guard](#the-release-guard). The anchor stays for old links.

### Getting work into a line: a practical checklist

Since v4.6.1 ([#171](https://github.com/dmartsapp/shint/issues/171)) work goes into a release line, never into `main`, and only by a pull request. Merging it builds and publishes nothing; a release is separate, made from the line by `make release` (see [Releases and tagging](tech-release.md)).

1. **Branch from the line, named for its open version**: `git switch -c dev/v4.7.0/<topic> origin/release/v4.7` - the open version is the line's first `## vX.Y.Z - unreleased` heading. The guard refuses any other name, or a branch for another line.
2. **Leave `README.md` alone**: it is edited on `main`, and the guard refuses a pull request that changes it.
3. **`make check` passes** on the branch, and the commits carry no attribution trailers (`make release-check` enforces that on release day; the habit starts here).
4. **Open the pull request against the line** (`gh pr create --base release/v4.7`). Its checks run ([below](#the-checks-of-a-pull-request)); when they pass, `Approve` waits for me.
5. **Approve, then merge** with a merge commit (`gh pr merge <n> --merge`), and delete the branch.

```bash
git fetch origin
git switch -c dev/v4.7.0/web origin/release/v4.7
make check
git push -u origin dev/v4.7.0/web
gh pr create --base release/v4.7 --fill
gh pr checks --watch                     # then approve the Approve job on the run
gh pr merge --merge --delete-branch
```

A fix needed on two lines is two pull requests, one into each line, each from a branch named for that line's open version.

### The signed local check report

The whole of `make check` takes about three and a half minutes on a runner (roughly: tools to install 1 minute, `go vet` for four operating systems and a 32-bit architecture (linux/arm) 50 s, the race-detector tests 70 s, the battery 50 s). I run it anyway, on the commit, before merging - so CI does not have to repeat all of it, provided it can **check** that the run happened and **cannot be given a forgery**.

1. `make attest` (`.github/scripts/attest.sh`) runs the whole `make check` on a clean tree, builds a **report** from what it printed (`.github/scripts/check-report.py build`: the tree and commit, the time, the machine and tool versions, every stage with its result, the battery's counts, a hash of the log), **signs the report's exact bytes with an SSH key** (`ssh-keygen -Y sign`, namespace `shint-check`), and attaches report plus signature to the commit as a **git note** in `refs/notes/checks`. The whole output is kept too: gzipped, as a second note in `refs/notes/check-logs` (`git notes --ref=check-logs show <commit> | gunzip`), and the report's `log_sha256` is the SHA-256 of exactly those bytes, so `check-report.py verify --log` can tell it is the log the signed report came from. Both refs are pushed. When the check fails, nothing is signed, and its output is kept in `.git/check-logs/` to read. A note is used rather than a file in the repository because a committed report would change the tree it certifies and conflict on every merge; a note is tied to the commit id and travels beside the code.
2. A fast-forward merge keeps commit ids, so the note on the branch tip is the note on the commit pushed to `main`.
3. `check` (`.github/scripts/verify-local-check.sh`) fetches the note and `check-report.py verify` accepts it only if **all** of these hold: the signing key is in `.github/allowed_signers` - **as it was on the commit before this push**, so a push cannot approve itself by adding its own key (a push that introduces the file gets the whole suite); the signature matches the report byte for byte and was made for this purpose (the namespace); the report is for **the tree that was checked out**; it lists **every stage** of `make check`, all ok, result `pass`; and it is **recent** (14 days) and not from the future. Anything else - no note, another tree, a forged, edited or stale one, a key that is not allowed, an API error - means *no report*, and the whole suite runs. A missing report costs time, never coverage.
4. With a valid report, `make check-quick` runs what is cheap, what can differ on Linux, and what goes stale: `gofmt`, `go vet` for the runner, `go test` for the CLI tests and `lib`, the black-box battery's command-line groups (A to D), the documentation checks, and **`govulncheck` fresh** (the vulnerability database changes daily, so a report is no substitute; the CI run always asks it again). Left to the report: the race detector, the `lib/handlers` tests, the rest of the battery, `golangci-lint` (the Release workflow's `lint` job runs it again), the other operating systems' `go vet`, and the workflow tests. The job summary says which path ran and why.

**Setting it up.** Your public key goes in `.github/allowed_signers` (one line, namespace `shint-check`); the key that signs is `$SHINT_SIGNING_KEY`, else git's `user.signingkey`, else `~/.ssh/id_ed25519`, used through `ssh-keygen`, so a passphrase is asked for or taken from `ssh-agent`. A key used only for this is better than a login key. `make hooks` installs a `pre-push` hook that runs `make attest` when you push `main` or a release tag without a valid report; it is a convenience (a hook lives on one machine and `--no-verify` skips it), and `SHINT_SKIP_ATTEST=1` skips it on purpose. The gate is CI, not the hook: the Release workflow's guard checks the same report on the rc's commit, so a release cannot be built from a commit without one.

**What a signature proves, honestly.** That the holder of the key stands behind this report for this tree - not that the tests were run honestly: `make attest` is what runs them, and anyone holding the key could sign a report they made up. It is my word, made checkable and unforgeable by anyone else, not a proof. And Linux is then covered only by the short subset. That matters: the first runs of `make check` on a runner found two problems a Mac never shows (a battery case whose 500 KB argument Linux refuses, and shellcheck findings). So a direct push to `main`, or any commit without a valid report, still gets the full run.

## The checks of a pull request

`.github/workflows/pull-request.yaml`

`on: pull_request: branches: ['release/v[0-9]+.[0-9]+']`: it runs when a pull request into a release line - `release/v4.6`, `release/v4.7` - is opened, and again for every push to it (a new push cancels the run of the one before). Nothing else starts it; a pull request into `main` comes only from `docs`, and it and the pull requests into `docs` have the docs' checks instead ([This documentation](tech-docs.md#lines-and-going-live)): `main` takes the README, each newest line's release and the documentation, and nothing else ([#171](https://github.com/dmartsapp/shint/issues/171)). Its result shows on the pull request, as checks, and nowhere else: it opens no issue, posts nothing and publishes nothing.

| Job | What it does |
|---|---|
| `Branch and files` (`guard`) | First, in seconds, and every other job waits for it (`.github/scripts/pr-guard.py`): the line takes a pull request from **`dev/vX.Y.Z/<topic>`** - the same X.Y as `release/vX.Y`, and Z its open version, the first `## vX.Y.Z - unreleased` heading in the line's own `CHANGELOG.md` (the merge commit's first parent, so the pull request cannot change it) - or Dependabot's own (author `dependabot[bot]`, branch `dependabot/...`); and nothing that changes `README.md`, which is edited on `main`. So work for v4.7.0 cannot go into `release/v4.6`, and a fix for v4.6.2 waits until v4.6.1 is out. Each reason it says no is an annotation on the pull request with what to do: *open it against `release/v4.7`*, *rename the branch `dev/v4.6.1/web`*. The branch name comes from whoever opened the pull request, so it reaches the script only as an environment variable, and is printed escaped. |
| `make check` | Installs the tools `make check` wants - `golangci-lint` v2.15.0, `govulncheck`, `actionlint`, the packaging tools and Hadolint - and runs the whole **`make check`** on Linux: the tests with the race detector, the black-box battery, lint with gosec for every operating system shint builds for, `govulncheck`, the documentation and workflow checks. Before it, one step lets the runner's user open ping sockets (`sysctl net.ipv4.ping_group_range`): since v4.7.0 shint offers `ping` only to a process that can ([#151](https://github.com/dmartsapp/shint/issues/151)), and the ping tests would otherwise find it refused. There is no quick path: a pull request has no signed local report. |
| `govulncheck` | [`golang/govulncheck-action`](https://github.com/golang/govulncheck-action) on its own, as in the Release workflow, so a vulnerability is a check of its own on the pull request and not one line in `make check`'s log. |
| `go test (windows-latest)` | `go test ./...` on Windows, which `make check` - on Linux - cannot run. Not on macOS: every release is made on a Mac, where `make attest` runs the whole `make check`, and GitHub's macOS runners were too often not there to run it at all (twice in a row on 2026-12-26). |
| `Approve` (`approve`) | Last, once every other job passed: waits for my approval in the environment `pull-request` (a required reviewer, and no branch rule, since a pull request's run is on its merge ref). It does nothing else - no secret, no permission but `contents: read`. The ruleset on `release/**` requires it, so a pull request is merged only once I approved its checks. |

**What it may do.** Since a pull request can come from anyone, the file is held to a rule of its own by the [trigger check](#the-workflow-trigger-rule): `pull_request` into a release line and never `pull_request_target` (which runs with this repository's token and secrets, whatever the pull request contains), `permissions: contents: read` at the top and in every job, no secret, a `guard` job every other job waits for, an environment only for the last job, `approve`, which waits for every other job, and what the opener chose (`github.head_ref`, `github.event.pull_request.*`) only as the whole value of an environment variable - never written into a script, where a branch named `` x`curl ...` `` would run. Checkout keeps no credential (`persist-credentials: false`).

**What a pull request can change.** For `pull_request`, GitHub runs the workflow files *of the pull request's own merge commit*: a pull request can change what its checks run, or add a workflow of its own. That is GitHub's design, and it is why the limits come from GitHub and not from this file: a pull request from a fork gets a **read-only token and no secrets** whatever its files say, and its runs wait for my approval (Settings > Actions > General > *Approval for running fork pull request workflows*, set to every outside contributor). A branch of this repository itself can only be pushed by someone with write access, who could push anything already. The trigger check keeps the file on `main` honest; reading the pull request's changes to `.github/` before approving its run is my part.

**It does not replace a release's checks.** A green pull request is merged into a line that is checked again on release day, by `make attest` and the rc run.

## Failure issues

A failed check opens an issue, labels `bug` and `ci-failure`, assigned to the person who pushed:

- **Check** files "CI Failure: make check". Its body is written by `.github/scripts/write-ci-failure-issue.sh` from values the workflow passes in, so it names the branch, the commit and - the point of doing it this way - the **real URL of the failed run**. (Earlier issues used a template file, and GitHub expands `${{ }}` expressions only inside workflow files, so they showed the raw expression text; #6 to #10 are the examples.) The script has its own test, `.github/scripts/test-write-ci-failure-issue.sh`, part of `make workflows`.
- **Release** files one issue for a failed release, "CI Failure: Release vX.Y.Z", from its `report-failure` job: a table of **every part with its result**, the job and step each failure happened in (each failed binary build, by platform), why each skipped part was skipped (the part it needs did not pass), what was published anyway, and the run's URL. See [The outcome](#the-outcome-the-failure-issue-and-the-announcement).

## Moving to a new Go release

`go.mod`'s `go` line (now {{go}}) chooses the Go release for everything: every workflow sets up that Go (`go-version-file: go.mod`), the `Dockerfile`'s builder image must name the same one (`toolchain_test.go` fails otherwise), and the documentation fills it in (`\{{go}}`). shint's whole networking stack is the standard library, so **a Go patch release is often a security fix for shint**: when `govulncheck` reports a standard-library advisory, the fix is a newer Go, not a change to shint's code - v4.2.4 moved from Go 1.27.1 to 1.27.3 for exactly that, as a security patch (see the [changelog](changelog.md)).

1. Install the new Go locally and check `go version`.
2. `go mod edit -go=X.Y.Z`, and move any `golang.org/x/...` module `govulncheck` names (`go get golang.org/x/net@vA.B.C`, then `go mod tidy`). Check the module's own `go` line first: it must not ask for a newer Go than the one you are moving to.
3. `Dockerfile`: `FROM golang:X.Y.Z-alpine@sha256:<digest>`, once Docker Hub has that tag - the image is pinned to its digest, found as described in [Pinned actions and images](#pinned-actions-and-images).
4. `make lint`. If golangci-lint fails on every package with `export data version N is greater than maximum supported version M`, the new Go writes compiled packages in a format the pinned golangci-lint cannot read: move the pin to a golangci-lint whose `golang.org/x/tools` can (check its `go.mod`, and x/tools' `internal/pkgbits/version.go`) - in `Makefile` (`GOLANGCI_LINT_VERSION`), the `check` job of `pull-request.yaml`, and the `lint` job of `release.yaml` - and install it: `go install github.com/golangci/golangci-lint/v2/cmd/golangci-lint@vX.Y.Z`. A newer golangci-lint can find new problems; fix them in the same change. Clear its cache (`golangci-lint cache clean`) before believing a clean run: cached results can hide the failure.
5. `make check` - `govulncheck` must say *No vulnerabilities found* - and a changelog entry naming the advisories.

Binaries already published keep the Go they were built with; only the next release carries the fix, so a serious advisory can be a reason for a patch release.

## Pinned actions and images

Every action a workflow uses is named by a **full commit SHA**, with its version as a comment, and both base images in the `Dockerfile` by **digest**:

```yaml
- uses: actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09 # v5.1.0
```

```dockerfile
FROM golang:{{go}}-alpine@sha256:<digest> AS builder
```

A tag can be moved: whoever controls an action's repository, or an image's, could otherwise change what the release pipeline runs - and it holds the registry tokens and makes the attestations. A SHA or a digest cannot be moved. `make workflows` (in `make check`) runs `.github/scripts/check-pins.py`, which refuses a `uses:` that is not a commit SHA - a local action (`./...`) or an image by digest excepted - and a `FROM` without a digest.

Pins do not move by themselves. **Dependabot** (`.github/dependabot.yml`, since v4.6.0) says when one could: once a week at most it opens a pull request per kind - the actions, the base images, the Go modules - for releases at least **14 days old** (its `cooldown`, the same rule as by hand). Its pull requests are notices, never merged into `main` (which moves only at a release): carry the update into the release branch the way below, and the pull request closes by itself once `main` has it. Likewise for the Check workflow's tools: `go install` of `govulncheck` and `actionlint` names a version, and `check-pins.py` refuses `@latest` (or `@master`, `@main`) in any workflow. **To move one** - a newer release of an action, or a rebuilt base image:

1. **An action:** find the release and its commit - `gh api repos/OWNER/REPO/releases/latest --jq .tag_name`, then `gh api repos/OWNER/REPO/git/ref/tags/vX.Y.Z --jq .object` (for an annotated tag, `object.type` is `tag`: one more `gh api repos/OWNER/REPO/git/tags/<sha> --jq .object.sha` gives the commit). Read the release's notes - a new major can change inputs - and check the runtime it declares: `gh api "repos/OWNER/REPO/contents/action.yml?ref=<sha>" --jq .content | base64 -d | grep using:` must say `node24` (or `composite`, whose inner actions are checked the same way). GitHub runs Node.js 20 actions on Node.js 24 with a deprecation warning; v4.6.0 moved every action off Node.js 20 (`setup-go` v7, `upload-artifact` v7, `download-artifact` v8, `build-push-action` v7, `login-action` v4, `setup-buildx-action` v4, `golangci-lint-action` v9, `create-issue-from-file` v6), keeping the rule that a new pin is a release at least two weeks old.
2. **An image:** its index digest, which covers every platform - `docker buildx imagetools inspect golang:{{go}}-alpine` (the `Digest:` line), or Docker Hub's `https://hub.docker.com/v2/repositories/library/golang/tags/{{go}}-alpine` (`digest`).
3. Replace the SHA and the comment (or the digest) everywhere it appears, run `make check`, and land it on `main` like any CI change.

## The release workflow

`.github/workflows/release.yaml` - the rc run: everything a release builds, as jobs of one workflow, up to Gate 1 and the rc's assurance report. The final run is [below](#the-final-run).

| Job | Needs | What it does | Hands on |
|---|---|---|---|
| `verify-tag` | - | The [guard](#the-release-guard). | `rc`, `tag`, `version`, `minor`, `major` |
| `lint` | `verify-tag` | `make lint`: `golangci-lint` with the default linters and gosec, for each system shint is built for. | - |
| `vulncheck` | `verify-tag` | `govulncheck`, its report in the run's summary (status, count, checked modules, details) - after a failure too, since the report is what says why. | `vulnerabilities`; the report, as the artifact `govulncheck-report` |
| `hadolint` | `verify-tag` | Hadolint on the `Dockerfile` (`--failure-threshold error`: an error-level finding fails, warnings are printed). | - |
| `binaries` | the checks | One job per platform, 18 in all: build, attest, checksum, SBOMs, attest those, the attestations to a file ([below](#the-binaries-and-the-github-release)). | each platform's files, as the artifact `binary-for-<os>-<arch>` |
| `github-release` | `vulncheck`, `binaries` | Writes the release notes and creates the rc's GitHub release (`vX.Y.Z-rc.N`, titled *vX.Y.Z-rc.N - release candidate for vX.Y.Z*) **as a draft** with every binary and its checksum, deleting an earlier run's draft of the same rc first. Runs only when **every** binary built. | `url` (the draft's), `assets`; the notes, as the artifact `release-notes` |
| `docker-hub`, `ghcr` | `verify-tag`, `binaries` | The multi-arch image for each registry - the release's own Linux binaries, copied in - **pushed by digest, with no tag**; its SBOMs, reports and attestations ([below](#the-container-images)). Docker Hub runs only in `dmartsapp/shint` (or where the variable `DOCKER_HUB` is `on`). | `digest` (and `image` from `ghcr`: Docker Hub's name holds a secret, [below](#what-a-job-hands-on-and-how-a-failure-shows)); the SBOMs and reports, as the artifacts `image-sboms-<registry>` |
| `linux-packages` | `github-release` | Builds the [deb and rpm packages](#the-deb-and-rpm-packages) from the Linux binaries and attaches them, with their checksums, to the draft. | the packages, as the artifact `linux-packages`; their attestation, as `packages-attestation` |
| `release-files` | `github-release`, `linux-packages`, `docker-hub`, `ghcr` | Once every build job has finished - after a failure too, as long as the draft exists - collects each job's log (the latest attempt) with an index of their results (`.github/scripts/build-logs.sh`), makes [the release's four other files](#the-release-files) from everything the build handed on, checks every binary and package against `shint.intoto.jsonl`, and attaches the four to the draft. GitHub deletes a run's logs after 90 days; the release keeps them. | - |
| `gate-outputs` | every build job | Before Gate 1 can ask: every output a job after the gate reads from a build job is there, and GitHub dropped none ([below](#what-a-job-hands-on-and-how-a-failure-shows)); then writes the build record for the final run. | the artifact `build-record` (`build.json`: `sha`, `rc`, `tag`, `docker_hub`, `docker_hub_digest`, `ghcr_digest`, `ghcr_image`) |
| `rc-gate` | every build job, `gate-outputs` | **[Gate 1](#the-approval-gates)**: waits for my approval in the environment `rc`, then publishes the draft as a pre-release. Only when every build part passed. | `url` (the pre-release's) |
| `assure-rc` | `rc-gate` | The rc's [release assurance report](tech-release.md#release-assurance), the moment the pre-release is out (`.github/scripts/assure-release.sh`): the pre-release checked from the outside, the report put on it (`shint-vX.Y.Z-rc.N-assurance.md` and `.json`) and in the run's summary. FAIL turns the job red; INCOMPLETE is a warning. | `result` (`PASS`, `FAIL`, `INCOMPLETE`) |
| `report-failure` | every job above | Only when one of them failed: the [failure issue](#failure-issues). | `issue` |
| `announce` | every job above, and `report-failure` | Always: the [Slack notification](#slack-notification) - the rc out, or what stopped it. It announces nothing: the final run does. | - |

### The final run

`.github/workflows/final.yaml`, started by the tag `vX.Y.Z` that `make release` pushes on the newest rc's commit. It builds nothing: it publishes what the rc run built, from that run's artifacts.

| Job | Needs | What it does | Hands on |
|---|---|---|---|
| `verify-tag` | - | The final guard (`.github/scripts/verify-final.py`): the tag is `vX.Y.Z` and on the commit of its newest rc ([the tag rules](#the-tag-rules)); that rc's run passed Gate 1; its build record names this commit and rc and holds the images' digests (`sha256:` and 64 hex digits; Docker Hub's only where it ran); the rc is out as a pre-release - or `vX.Y.Z` is already published, for a re-run. And whether this is the **newest line**: no published release of a higher X.Y. | `tag`, `rc`, `version`, `minor`, `major`, `newest`, `rc_run`, `docker_hub_digest`, `ghcr_digest`, `ghcr_image` |
| `approve` | `verify-tag` | **[Gate 2](#the-approval-gates)**: waits for my approval in the environment `release`. | - |
| `publish` | `approve` | Creates the release on the tag from the rc's files (but not the rc's assurance report) and the notes the rc run wrote (its artifact `release-notes`), marked Latest only for the newest line, and deletes the rc's pre-release (its tag stays). | `url` |
| `assure` | `publish` | The release's own assurance report, the moment it is published - the same checks on the release itself - on the release (`shint-vX.Y.Z-assurance.md` and `.json`). | `result` |
| `docker-hub-tags`, `ghcr-tags` | `publish` | Tags each image on the digest the build record holds, and checks each tag resolves to it (`.github/scripts/image-tags.sh`): `v{{version}}`, `{{version}}`, `{{minor}}` - and, for the newest line, `{{major}}` and `latest`. `docker-hub-tags` names the image from the secret `DOCKERHUB_USERNAME` itself, and is skipped where the rc run pushed no Docker Hub image. | - |
| `homebrew` | `publish` | Newest line only: writes the [Homebrew formula](#the-homebrew-tap) for the release and pushes it to the tap. | `formula` |
| `package-repo` | `publish` | Puts the packages (the rc run's artifact `linux-packages`) in the [apt and dnf repository](#the-deb-and-rpm-packages). | `repo` |
| `winget` | `publish` | Newest line only: submits the release to [winget](#winget). | `state`, `pr` |
| `readme-row` | `publish` | Replaces the line's row of `main`'s README with the new version and date ([below](#the-readme)). | - |
| `report-failure` | every job above | Only when one of them failed: the [failure issue](#failure-issues). | `issue` |
| `announce` | every job above, and `report-failure` | Always: the [Slack notification](#slack-notification) and, for a published release, the announcement - or, for an rc whose Gate 2 was rejected, its own - with the assurance report as a comment under it. | - |

Artifacts cross the two runs with `actions/download-artifact`'s `run-id` (the rc run's id, from the guard) and the run's token (`actions: read`). GitHub keeps them 90 days: an rc older than that cannot be released - make the next one.

**The checks run once, and nothing is published unless all three passed.** The binaries need `lint`, `vulncheck` and `hadolint`, and both images need the binaries. Since v4.6.0 (#131) an image is the release's Linux binaries copied onto the distroless base, so an image job takes about a minute after the binaries; before, each image compiled shint again for both architectures, arm64 under QEMU emulation, and took six to seven minutes. And before the release was one workflow, each of the binary and image workflows ran its own copy of the checks, and Lint and Vulnerability Check ran them again: golangci-lint and govulncheck ran four times a release.

### What a job hands on, and how a failure shows

The rule for this workflow: every part's success or failure is captured where the parts after it, and whoever reads the run, can see it.

- **Outputs, not guesses.** A job that a later one depends on publishes what it produced as job outputs - `verify-tag` the tag and version every job names, `github-release` the draft's URL and file count, `publish` the release's URL, the image jobs their digests, `vulncheck` its count - and files as artifacts (the binaries, the packages and their attestation, the govulncheck report, the images' SBOMs and reports). The later job reads `needs.<job>.outputs` and downloads the artifacts; nothing is recomputed or polled for.
- **An output never holds a secret.** GitHub drops a job output whose value contains a secret, and says so only as a warning on the job ("Skip output 'image' since it may contain secret"), not in its log: the job stays green and the job that reads the output gets an empty string. v4.6.0's Docker Hub image name is how that was found - it holds the account name, the secret `DOCKERHUB_USERNAME`, so `docker-hub-tags` had no image and failed after the release was out (#162). So a job hands on only what holds no secret (Docker Hub's digest, not its name), and a job that needs a secret reads it itself. Two checks hold it: `make workflows` runs `.github/scripts/job-outputs.py check`, which refuses an output made from `secrets.` - directly, or written to `GITHUB_OUTPUT` from an environment variable that holds one - and requires `gate-outputs`; and in the run, `gate-outputs` (`job-outputs.py gate`) reads every `needs.<job>.outputs.<name>` the jobs after the gates use, and fails before Gate 1 can ask if one from a build job that passed is empty or has a "Skip output" warning, naming the job and the output. A dropped output then costs an rc, not a release.
- **Every result reaches the end.** `report-failure` and `announce` `need` every other job and run `if: always()`, so they run whatever happened, and get each job's `result` (`success`, `failure`, `cancelled`, `skipped`) and outputs as JSON (`toJSON(needs)`) - plus the run's jobs from GitHub's API, for durations and the step each failed job failed in. A skipped job is explained by the job it needs: `GitHub release (draft): skipped - Binaries did not pass`.
- **A job that must run after a failure says what it could not do.** `release-files` runs once the draft exists, whatever the images and packages did (`always() && needs.github-release.result == 'success'`): it makes and attaches the four files from what there is - the logs of a failed run above all - and fails, naming each file that is missing (an image that was not pushed, packages that were not built), so the gap is in the run's result, not hidden, and the gate does not open. A Docker Hub image that did not run (a rehearsal repository, a fork) is not missing.
- **One result, with the detail beside it.** The run is red when any job failed. Which job, which step, what was published anyway and what was held up is in the run's graph, the summary `announce` writes (a table of every part), the Slack message and the failure issue.

Re-running: **Re-run failed jobs** on the run (or `gh run rerun <id> --failed`) starts the failed jobs again and the ones that were skipped because of them; the jobs that passed are not run again. In the rc run a new run is just as good - `make release` pushes the next rc. In the final run, re-run the failed job: it publishes from the same rc run's artifacts.

### The binaries and the GitHub release

`binaries` is a matrix of 8 operating systems x 2 architectures, minus two exclusions (Solaris has no arm64 port; Android/amd64 needs cgo), plus four additions (AIX and illumos, `ppc64`/amd64 only and not part of the 8; `linux/arm` at `GOARM=6` and `linux/ppc64le`, a third and fourth Linux architecture), giving **18 binaries**. Each builds with `CGO_ENABLED=0 -buildvcs=true -trimpath -ldflags "-s -w -X main.Version=<tag>/<sha>/<time>"`, then **attests** the binary (`actions/attest@v4`: a signed SLSA build-provenance statement, keyless through Sigstore), then writes its **`.sha256` file** (`.github/scripts/write-checksums.sh`, which verifies it straight away), then its **SBOMs**, `<binary>.cdx.json` (CycloneDX 1.6) and `<binary>.spdx.json` (SPDX 2.3) (`.github/scripts/sbom.py`, which reads the build information with `go version -m -json` - no third-party SBOM tool), **attests each** (`actions/attest@v4` with `sbom-path`), writes the three attestations' Sigstore bundles (each `actions/attest` step's `bundle-path`) to `<binary>.intoto.jsonl` and checks the binary against it with `gh attestation verify --bundle` for each predicate type, and hands all five files on as a `binary-for-<os>-<arch>` artifact. `fail-fast` is off so one bad platform does not hide the others - the failure issue names each one that failed.

`github-release` downloads the binaries' artifacts, writes the release notes, and creates the rc's GitHub release **as a draft** (`gh release create vX.Y.Z-rc.N --draft --prerelease --verify-tag`) with each binary and its `.sha256` attached - the SBOMs and attestations go into `release-files`' zips and bundle: only maintainers see a draft. A draft of the same rc left by an earlier run is deleted first - drafts only; a published release is never touched. It needs `contents: write`. Gate 1 publishes the draft as a pre-release; after Gate 2, `publish` makes the release `vX.Y.Z` from the same files.

#### Verifying a release

Every binary and package has a `<file>.sha256` next to it (a line in the format `sha256sum -c` and `shasum -a 256 -c` read) and an attestation that `gh attestation verify <file> --repo dmartsapp/shint` checks; each binary also has its two SBOMs, each attested too (`--predicate-type https://cyclonedx.org/bom`, or `https://spdx.dev/Document/v2.3`). The attestation is created in the same job as the binary, before the checksum file is added, so it covers exactly the bytes that are uploaded; the workflow needs no key or certificate of its own. Users' instructions are on the [Install page](install.md#verify-your-download).

#### The release files

A release page lists what people download, and the rest in four files - from v4.6.0 (owner's call, 2026-12-16: over a hundred loose files were a haystack). **56 assets** when it is published, and **58** a few minutes later, with its assurance report:

| Files | How many | What |
|---|---|---|
| `shint.<os>.<arch>`, each with its `.sha256` | 36 | the 18 binaries |
| `shint_X.Y.Z_<arch>.deb`, `shint-X.Y.Z-1.<arch>.rpm`, each with its `.sha256` | 16 | the eight [Linux packages](#the-deb-and-rpm-packages) |
| `SHA256SUMS` | 1 | the SHA-256 of every binary and package and of the three files below: `sha256sum -c --ignore-missing SHA256SUMS` checks whatever was downloaded |
| `shint.intoto.jsonl` | 1 | every attestation, one Sigstore bundle a line: each binary's three (provenance and both SBOMs), then the packages' provenance (55); `gh attestation verify <file> --bundle shint.intoto.jsonl` checks any of them without GitHub's attestation store, and `*.intoto.jsonl` is the name OpenSSF Scorecard's Signed-Releases check looks for |
| `shint.sboms.zip` | 1 | `binaries/`: each binary's CycloneDX and SPDX SBOM (36); `images/`: each registry's and platform's image SBOMs (8) |
| `shint-vX.Y.Z-assurance.md`, `.json` | 2 | the [release assurance report](tech-release.md#release-assurance), for people and for tools, put on the release by `assure` the moment it is published (an rc's pre-release gets its own from `assure-rc`) |
| `shint.reports.zip` | 1 | `govulncheck.txt`; `images/`: each image's Grype report and Dockle check (8); `logs/make-check.log.gz`, `make check`'s whole output, whose SHA-256 the signed check report carries; `logs/build/`, every job's log with `INDEX.tsv` |

Inside each zip everything is under one folder (`shint-vX.Y.Z-sboms/`, `shint-vX.Y.Z-reports/`) with a `README.txt`, the entries sorted and dated by the release commit, so the same build makes the same zip. `.github/scripts/release-files.py` makes them, in `release-files`: it checks every `.sha256` against its file and that every attestation line is a Sigstore bundle, and refuses a release that lacks a binary or package `.github/scripts/downloads.py` names - the list the Downloads tables are made from, which `test_downloads.py` holds to the build matrix, the Makefile and the package architectures. The job then checks every binary (three predicate types) and package against `shint.intoto.jsonl` with `gh attestation verify --bundle`, the way users will.

`make release` checks the published release: every binary has its checksum, every package of the version is there with its checksum, the four files are there, there are as many binaries as in the release before, and this machine's binary matches its `.sha256` and its line in `SHA256SUMS` and verifies against GitHub's attestation and against `shint.intoto.jsonl`.

**Earlier releases** keep the files they were published with: v4.3.0 to v4.5.2 have each binary's SBOMs next to it, the images' SBOMs and reports, `govulncheck.txt` and the logs as separate files, and no `.intoto.jsonl` (their attestations are on GitHub only); v4.2.1 to v4.2.4 had 36 before their SBOMs were added afterwards (see [Software bill of materials](security.md#software-bill-of-materials)).

#### Release notes

The notes are assembled by `github-release`, for the draft, and contain, in order:

1. **Downloads**: a table with a row per system - each architecture's binary linked - and one each for the `.deb` and `.rpm` packages, then the four files with the rest (`.github/scripts/downloads.py markdown`). An rc's page links the rc's own files.
2. **What's new**: the changelog's section for the tag (`.github/scripts/changelog-section.sh`); the tagged commit's message only when the changelog has no section for it. For a patch (vX.Y.Z with Z above 0), an **Also in this release: what's new in vX.Y** section follows, with the changelog's sections of the earlier vX.Y releases, newest first (`.github/scripts/changelog-minor.sh`). See [Releases and tagging](tech-release.md).
3. A **Verify your download** paragraph with the checksum and `gh attestation verify` commands, the SBOMs and the reports.
4. A **compare link** from the previous tag, and a `git diff --stat` summary (limited to 60,000 characters, to stay under GitHub's release-body size limit).

**A release candidate's page** has the same notes with two parts in place of What's new (`.github/scripts/rc-notes.py`; owner's rule, 2026-12-16):

- **What's new in vX.Y.Z-rc.N**: the changelog entries the rc before it did not have, the ones changed since (*Updated since rc.N-1*) and any it dropped, with a compare link to the code since that rc.
- **Everything in vX.Y.Z so far, by release candidate**: every entry of the release, under the rc that first brought it, newest rc first, each marked *(updated in rc.K)* when a later rc changed it.

Each earlier rc's changelog is read from its tag (`git show vX.Y.Z-rc.K:CHANGELOG.md`) - every rc that was pushed, a rejected one too. An entry stays the same entry across rcs while it links the same issue or keeps its bold title, so rewording it is an update, not a new entry. rc.1 has no rc before it: its page says so and lists the section once. The final release's page has the release's What's new, as before.

(Until v4.4.0 a build status table followed What's new, a row per platform. It could only ever say "Success": the release is not created unless every platform built. The failure issue is where a failed platform shows now.)

:::note A note on script injection
The commit message is free text written by a person, so it is passed to the shell through an environment variable (`COMMIT_MSG`) and never interpolated into the script. Interpolating `${{ github.event.head_commit.message }}` directly would let a backtick in a commit message run as a command. This is GitHub's own documented footgun, and a test (`test_notify_slack.py`) checks that event text reaches a step only through `env`.
:::

### The container images

`docker-hub` and `ghcr` are the same job for two registries. They are two jobs rather than a matrix so that each holds only its own credentials: Docker Hub's secrets, or GHCR's `packages: write`.

| Step | Detail |
|---|---|
| The Linux binaries | `actions/download-artifact` brings the `binaries` job's `binary-for-linux-*` artifacts; `.github/scripts/image-binaries.sh prepare` checks `shint.linux.amd64` and `shint.linux.arm64` against their `.sha256` and copies the two - and nothing else - into the build context, `image-context/`. A binary that is missing or does not match fails the job before anything is built. |
| Buildx | `docker/setup-buildx-action@v4`. No QEMU: the release stage runs nothing, it only copies a file, so the arm64 image needs no emulation. |
| Login | Docker Hub uses the repository secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`. GHCR uses the workflow's own `GITHUB_TOKEN` (needs `packages: write`). |
| The image's name | `docker.io/<DOCKERHUB_USERNAME>/shint` or `ghcr.io/dmartsapp/shint`. |
| Build and push, by digest | `docker/build-push-action@v7` with `outputs: type=image,push-by-digest=true,...` and no tags - the image is in the registry, but no name points at it until after the final gate - context `image-context/`, the `Dockerfile`'s `release` stage (`target: release`: `COPY shint.linux.${TARGETARCH} /shint` onto the same distroless base), platforms `linux/amd64,linux/arm64`, and OCI labels for version, revision and source; `sbom: true` and `provenance: mode=max` put Docker's own attestations in the image index beside each platform's image - an SBOM made by BuildKit's scanner, and the build's full provenance - which Docker Scout (on Docker Hub) and `docker buildx imagetools inspect` read. Its digest - the index's - is the job's `digest` output. |
| Check the images | `image-binaries.sh check`: for each platform, `/shint` is copied out of the pushed image (by the index digest, with `docker create --platform` and `docker cp`, nothing run) and must match the published `shint.linux.<arch>.sha256`. So the image holds the bytes that were built, attested and published, and the job fails if not. |
| Syft, Grype and Dockle | `.github/scripts/install-tools.sh` downloads them at the versions pinned in it, and checks each download against the SHA-256 pinned beside the version before anything in it runs. |
| SBOMs and vulnerability reports | `.github/scripts/image-sboms.py`: for each platform in the pushed image index (the build's attestation manifests skipped), by that platform's own digest, Syft writes the image's SBOM - `image.<registry>.linux.<arch>.cdx.json` and `.spdx.json` - Grype scans it into `image.<registry>.linux.<arch>.grype.json`, and Dockle checks the image (pulled by its digest and saved as an archive, whatever the runner's own platform) against the CIS Docker Benchmark into `image.<registry>.linux.<arch>.dockle.json`; the step summary gets a table of Grype's matches by severity and Dockle's findings by level. Grype and Dockle **report and do not gate**: govulncheck gates the release. |
| Attest | Each SBOM, with `actions/attest@v4` (`subject-name` the image, `subject-digest` its platform's digest, `sbom-path`). GHCR's attestations are also pushed to the registry, as referrers of the image (`push-to-registry: true`); Docker Hub's stay on GitHub, where `gh attestation verify` finds them by digest. |
| Hand on | The eight files, as the artifact `image-sboms-<registry>`; `release-files` puts the SBOMs in `shint.sboms.zip` and the reports in `shint.reports.zip`. |

**The tags come after the final gate.** `docker-hub-tags` and `ghcr-tags` point `v{{version}}`, `{{version}}`, `{{minor}}`, `{{major}}` and `latest` at the digest the build pushed (`docker buildx imagetools create`, through `.github/scripts/image-tags.sh`), and check that each tag resolves to that digest. Nothing is rebuilt or copied, so the digest - and every attestation made for it - is the same: what was checked before the approval is what the tags name. A failed tag job is re-run on its own.

Images get Syft rather than `sbom.py` because an image holds more than shint's binary: the distroless base's Debian packages (CA certificates, time zones, the user and group files), which Syft reads from the image's package database. The shint binary in the image is the one on the release page (checked, above), so Syft's view of it matches the binary's own SBOMs; the base's packages are what the image's SBOMs add.

The images build after the binaries, not beside them, so a failed binary build - any of the 18 - stops them too. Until the final gate they are pushed by digest only, so a run that fails anywhere publishes no image anyone can pull by name. The Slack message and the failure issue say what was published.

`docker build .` (no `--target`) still builds from source - the `Dockerfile`'s last stage compiles shint in `golang:{{go}}-alpine` - for anyone building an image from a clone.

**A new Syft, Grype, Dockle or Hadolint** is a new pin in `install-tools.sh`: a release at least two weeks old, and the SHA-256 of its linux/amd64 download from the project's own checksums file on that release. `test-install-tools.sh` checks the script against archives served from `file://`; the tools themselves first run on a release tag.

Image names: `docker.io/<DOCKERHUB_USERNAME>/shint` and `ghcr.io/dmartsapp/shint`. The Dockerfile is described in the [Source reference](tech-source.md#build-and-packaging).

### The README

Since v4.6.1 (#171) the README lives on `main` alone - a line never changes it (the pull request guard refuses it), and `make release` keeps `main`'s copy when it merges a line in. It has one row per live line, each marked with `<!-- line vX.Y -->`. The final run's `readme-row` job (`.github/scripts/readme-row.py`) replaces that row in place, through GitHub's API, as a commit on `main`: the version becomes the new tag and the date today's. It is the last word, not a gate: a README without the line's row, or a failed write, is a warning on the job and the release stands. Its test: `python3 .github/scripts/test_readme_row.py`. Until v4.6.0 a `readme` job proposed a README change after every release; `make readme-reconcile TAG=vX.Y.Z` still brings a README in line with the tags, the changelog and the milestones by hand, on a branch of its own.

### The Homebrew tap

`brew install dmartsapp/tap/shint` installs shint on macOS and Linux from the tap, [github.com/dmartsapp/homebrew-tap](https://github.com/dmartsapp/homebrew-tap). Its formula installs the release's own binaries (macOS and Linux, arm64 and amd64), checked against the release's `.sha256` files, and adds the bash, zsh and fish completions. Nobody edits it by hand: the `homebrew` job writes it for every release and pushes it there.

| | |
|---|---|
| Writes | `.github/scripts/homebrew-formula.py TAG DIR` - the formula, from the release's four `.sha256` files |
| Pushes | `.github/scripts/homebrew-tap.sh` - downloads those files from the published release, writes `Formula/shint.rb` in a clone of the tap, commits `shint X.Y.Z` and pushes. The same release again changes nothing; an **older** one (a re-run of an old tag) leaves the tap alone, so `brew install` never goes back a version |
| Credential | The secret `HOMEBREW_TAP_DEPLOY_KEY`: the private half of an SSH deploy key that may write to the tap and to nothing else - not a token for the account. GitHub's host keys come from its API (`gh api meta`), never trusted on first use. Without the secret - a fork - the job says so and succeeds |
| Permissions | `contents: read`, to download the release's files |
| After the push | The tap's own workflow installs and tests the formula on macOS and Linux (`brew style`, `brew audit --strict --online`, install, `brew test`: `shint --version` and an offline `cidr`) |
| A failure | Reported like any other part; the release itself was already published |

**Replacing the key**, on any machine with `gh`, without the key ever touching a file outside a temporary directory:

```bash
d=$(mktemp -d) && ssh-keygen -q -t ed25519 -N '' -C 'shint release -> homebrew-tap' -f "$d/key" &&
gh repo deploy-key add "$d/key.pub" --repo dmartsapp/homebrew-tap --allow-write --title 'shint release workflow' &&
gh secret set HOMEBREW_TAP_DEPLOY_KEY --repo dmartsapp/shint < "$d/key"; rm -rf "$d"
```

then delete the old key under the tap's *Settings > Deploy keys*. **By hand**, for a published release: `gh release download vX.Y.Z -p 'shint.darwin.*.sha256' -p 'shint.linux.*.sha256' -D sums && python3 .github/scripts/homebrew-formula.py vX.Y.Z sums > Formula/shint.rb` in a clone of the tap, then commit and push.

### The deb and rpm packages

`apt install shint` and `dnf install shint` install shint on Linux from the package repository at [pkg.dmarts.app](https://pkg.dmarts.app) ([github.com/dmartsapp/packages](https://github.com/dmartsapp/packages), served by GitHub Pages), once it is added ([Install](install.md#debian-and-ubuntu-apt)). The packages hold the release's own Linux binaries - amd64, arm64, 32-bit arm (`armhf`, `armv7hl`) and ppc64le - packed as they are, with the bash, zsh and fish completions and the licence; they run no scripts on install or removal. Nobody edits the repository by hand: the `linux-packages` job rewrites it for every release.

| | |
|---|---|
| Builds | `.github/scripts/linux-packages.sh BINARIES OUT` - checks each binary against its `.sha256` file, then builds `shint_X.Y.Z_<arch>.deb` (`dpkg-deb`, xz) and `shint-X.Y.Z-1.<arch>.rpm` (`rpmbuild`, xz, SHA-256 digests), and signs each `.rpm` (`rpmsign`). The distributions' own tools, from the runner's Ubuntu: nothing downloaded to pin |
| Attaches | Every package, with a `.sha256` file and a build attestation (`gh attestation verify shint_4.5.0_amd64.deb --repo dmartsapp/shint`), to the release - for installing one without the repository |
| Publishes | `.github/scripts/package-repo.sh OUT` - in a clone of the repository: an apt repository under `/apt` (suite `stable`, component `main`; `apt-ftparchive`; `InRelease` and `Release.gpg` signed) and a dnf repository under `/rpm` (`createrepo_c`, gzip metadata; `repomd.xml.asc` signed; `dmarts.repo` for `/etc/yum.repos.d`), the public key as `/dmarts.gpg` and `/dmarts.asc`, and a page listing the versions. It keeps the **newest five versions** - a re-run of an old release adds it back only if it is among them, and apt and dnf install the highest version anyway - and pushes the site as **one commit with no history**, so the repository stays far below GitHub Pages' 1 GB however many releases there are |
| Credentials | The secret `PACKAGES_GPG_KEY`: the signing key (OpenPGP, RSA 4096, no passphrase - the secret store protects it), armoured. The secret `PACKAGES_DEPLOY_KEY`: an SSH deploy key that may write to the repository and nothing else. GitHub's host keys come from its API. Without the signing key - a fork - the packages are attached unsigned; without either, the repository is left as it is. Both say so and succeed |
| Permissions | `contents: write`, to attach the packages; `id-token: write` and `attestations: write`, for their attestations |
| Tests | `test-linux-packages.sh` and `test-package-repo.sh` in `make workflows`, against stand-in binaries, a throw-away key and a local repository (Check installs `rpm` and `createrepo-c`; a Mac skips the build and says so). Before v4.5.0, the packages of v4.4.0 were installed, upgraded and removed from a test copy of the repository, signatures checked, on Debian 12 and 13, Ubuntu 22.04 and 24.04, Fedora and Rocky 8 and 9 |
| A failure | Reported like any other part; the release itself was already published |

**Making the keys** (once, or to replace them), on a machine with `gpg` and `gh`, without either key leaving a temporary directory:

```bash
d=$(mktemp -d) && export GNUPGHOME="$d/gnupg" && mkdir -m 700 "$GNUPGHOME" &&
gpg --batch --passphrase '' --quick-gen-key 'dmarts.app packages (https://pkg.dmarts.app)' rsa4096 sign never &&
gpg --batch --armor --export-secret-keys | gh secret set PACKAGES_GPG_KEY --repo dmartsapp/shint &&
ssh-keygen -q -t ed25519 -N '' -C 'shint release -> packages' -f "$d/key" &&
gh repo deploy-key add "$d/key.pub" --repo dmartsapp/packages --allow-write --title 'shint release workflow' &&
gh secret set PACKAGES_DEPLOY_KEY --repo dmartsapp/shint < "$d/key"; unset GNUPGHOME; rm -rf "$d"
```

A new signing key means everyone who added the repository fetches the key again (the Install page's first lines), so replace it only when it must be. **By hand**, for a published release: download its four Linux binaries and their `.sha256` files into `bin/`, then `TAG=vX.Y.Z GPG_KEY="$(cat key.asc)" bash .github/scripts/linux-packages.sh bin dist` and `TAG=vX.Y.Z REPO_KEY="$(cat deploy-key)" GPG_KEY="$(cat key.asc)" bash .github/scripts/package-repo.sh dist` on Debian or Ubuntu with `rpm` and `createrepo-c` installed.

### winget

`winget install dmartsapp.shint` installs shint on Windows, once Microsoft has accepted the version. winget's packages live in [microsoft/winget-pkgs](https://github.com/microsoft/winget-pkgs), one pull request per version, and Microsoft's validation decides: it checks the manifest, downloads the installers and checks their SHA-256, scans them for malware and installs them in a test machine, and then merges. The installers are the release's own `shint.windows.amd64.exe` and `shint.windows.arm64.exe`, as winget's *portable* type: winget puts `shint` on the PATH, and `winget upgrade` moves it to a new release.

| | |
|---|---|
| The first version | Submitted **by hand**, once ([#123](https://github.com/dmartsapp/shint/issues/123)): three manifest files under `manifests/d/dmartsapp/shint/<version>/` in a pull request to `microsoft/winget-pkgs`, from the owner's account (Microsoft's bot asks for its contributor licence agreement on the first one). Done: 4.4.0, accepted on 2026-12-31 ([#504260](https://github.com/microsoft/winget-pkgs/pull/504260)) |
| Every release after | The `winget` job: [komac](https://github.com/russellbanks/Komac) (a fixed version, checked against its SHA-256 before it runs) copies the previous version's manifests with the new installers and their SHA-256, forks `winget-pkgs` under the token's account and opens the pull request (`.github/scripts/winget-submit.sh`) |
| Left alone | No token (a fork); the package not in `winget-pkgs` yet; the version already there, or a pull request for it already open (a re-run); winget has a newer version (an old tag) - each a notice, and the job succeeds |
| Credential | The secret `WINGET_TOKEN`: a **classic** token with only the `public_repo` scope - a fine-grained token cannot open a pull request on a repository its owner does not own. It acts as its owner's account, so give it an expiry and renew it: `gh secret set WINGET_TOKEN --repo dmartsapp/shint` and paste the new one |
| The fork | komac starts its branch from `winget-pkgs`' newest commit. While the account's fork is behind and Microsoft has changed a workflow file since, GitHub refuses that to a token without the `workflow` scope, and the job fails with "does not have the correct permissions to execute `CreateRef`". Press **Sync fork** on the fork's page before a release; after such a failure, sync and re-run the job - nothing else has to run again |
| Hands on | `state` (`submitted`, `open`, `present`, `older`, `not-yet`, `skipped`) and `pr`, the pull request: the Slack message names it |
| After the job | The release is on winget when Microsoft merges the pull request - from hours to days later. A failure in their validation shows on the pull request, not in this run |

### The outcome: the failure issue and the announcement

`report-failure` and `announce` both run `.github/scripts/notify-slack.py`, with `NEEDS` (every job's result and outputs) and the run's id.

#### Slack notification

`announce` is the last word on each run. It posts **one message** to Slack with the result - the rc run's or the final run's, told apart by their jobs:

| Part | What it shows |
|---|---|
| Headline and colour | Each names the rc it is about. The rc run: `shint v{{version}}-rc.N is out as a pre-release` on green once Gate 1 published it. The final run: `shint v{{version}} is released from v{{version}}-rc.N` on green when every part passed - on an older line, Homebrew and winget skipped count as passed. On amber `shint v{{version}}-rc.N was built but not published` (Gate 1 rejected) or `shint v{{version}} was not released - v{{version}}-rc.N is a pre-release` (Gate 2 rejected); `shint v{{version}} is released from v{{version}}-rc.N - not everything went out: Docker Hub tags` on amber when the release is published and a part after it - an image's tags, the tap, the package repository, winget - did not pass (re-run that job once fixed); `the release failed` on red, with what was published anyway (`published: Docker Hub image, GHCR image`); `the release was refused` on red when `verify-tag` failed |
| One line per part | The guard, golangci-lint, govulncheck, Hadolint, the binaries, the rc's draft, each image, the images' reports, the packages, both gates, the release and each channel - each with its result, what it handed on (the version, the vulnerability count, the number of files, the image digest), its duration, and a link to its job |
| What failed | For a failed part, each failed job and the step it failed in (`Build linux/arm64 › Build the binary`); for a skipped part, the part it needed that did not pass |
| Footer | The rc tag, the commit (linked) and its subject, and who pushed the tag |
| Buttons | The release notes (when published), the run, and the failure issue (when one was opened) |

It writes the same table, a row per part, to the run's summary.

**When the release was published, it is announced too**, for the people who use shint rather than the ones who build it:

- **A second Slack post**, right after the result: `shint v{{version}} is out`, the release's one-line summary (the `Summary:` line of `releases/vX.Y.Z.md`), the headline of each changelog entry for the version (its leading bold sentence; "Release process" entries are left out, and after eight the rest are counted), how to get it (the release, `docker pull`, `go install`), and buttons for the release notes, the changelog and the documentation.
- **A discussion** in the repository's *Announcements* category, titled `vX.Y.Z released`, with the same content in Markdown and every highlight. It is made once: a re-run that finds a discussion with that title leaves it alone. This is why the job has `discussions: write`.
- **The release's assurance report**, as a comment under that discussion (below).

**A release that is out is announced even when a part after it did not pass** (#162): the release itself - its page, binaries, checksums and attestations - is out, and saying nothing about it helps no one. The Slack announcement then ends with *Not out yet:* and what did not go out, in the words of the people who use it (`Homebrew (brew upgrade shint)`, the Docker Hub image's version tags), and the discussion gets a comment saying the same. A re-run that puts it out finds that comment and changes it to *Everything is out now*; the Slack result and announcement are posted again, as on every re-run.

**An rc that went out and was not released is announced on its own** (owner's call, 2026-12-18: nothing said an rc was out): when Gate 1 published it and the final run's Gate 2 was rejected, or the run was cancelled there, a discussion titled `vX.Y.Z-rc.N pre-release` says it is a release candidate to test, not the release, with what is new in vX.Y.Z, where to download it and `go install ...@vX.Y.Z-rc.N` (the images, packages and tap come with the release). **An rc that became the release is not announced**: the release is.

**The assurance report goes under the announcement**, as a comment: the [release assurance report](tech-release.md#release-assurance) the assurance job made the moment the release - or the rc - went live, whole, with links to its `.md` and `.json` on the release (a report too long for a comment, 65,536 characters, is cut at a section, with a link to the rest). A re-run updates the comment rather than adding another. No report - its assurance job failed before writing one - no comment.

A release that was not published, and an rc that was not published, is never announced. The body goes to `gh` as a raw field (`-f`), so its text is never read as a file name - the mistake that once posted a file path as eight announcements' text.

**It cannot hurt a release.** It publishes nothing and changes nothing: if it fails, or Slack is down, the release is exactly as it was. Until v4.4.0 it was a workflow of its own that polled the release workflows every 20 seconds for up to 50 minutes, because workflows cannot `need` each other; as a job it needs no waiting at all.

**The webhook is a credential.** It is the repository secret `SLACK_WEBHOOK_URL` (Settings, Secrets and variables, Actions), read into an environment variable by `announce` alone and used only by `notify-slack.py`, which never prints it - not in the log, not in an error. Nothing in the repository contains it, and a test fails `make workflows` if a Slack webhook URL is ever committed. Without the secret (a fork, or it was removed) the job says so and succeeds. To point the messages somewhere else, create a new incoming webhook in Slack, replace the secret (`gh secret set SLACK_WEBHOOK_URL`) and revoke the old one.

**Keeping it right.** The script's lists of parts, and of what each part needs - one for each run - are checked against `release.yaml` and `final.yaml` by a test: a job added to the workflow without being listed there, or a `needs:` that changed, fails `make workflows`. The rest of `test_notify_slack.py` covers the results (published, failed, refused; why a part was skipped; what was published anyway), the message, the failure issue, and the posting (against a local server: success, a refusal that is not retried, a server error that is, the URL never in the output).

## The daily vulnerability check

`.github/workflows/vulncheck-daily.yaml` runs every day at 06:47 UTC, and whenever it is started by hand (the Actions tab, or `gh workflow run vulncheck-daily.yaml -R dmartsapp/shint`). It runs [`govulncheck`](https://go.dev/doc/security/vuln/) over:

- **`main`**, with the Go of `go.mod`;
- **every release line** (`release/vX.Y`) - the next release of each, before it ships;
- **the latest release's `shint.linux.amd64`** - the release GitHub marks *Latest*, what people install - in binary mode: the dependencies and the Go actually built into what people run - and the same file of **each line's newest release**, as an older line is still supported;
- **the newest release candidate's `shint.linux.amd64`**, when one is out after that release (`vX.Y.Z-rc.N`, a pre-release): its files become the next release.

And it reads **go-net's own daily check** (in [dmartsapp/go-net](https://github.com/dmartsapp/go-net), half an hour earlier), from the report that run keeps as its artifact, into the same report - saying so if that report is missing or more than 36 hours old.

A vulnerability counts when shint's code calls the vulnerable function; one only imported is listed but needs nothing. Then:

- **each vulnerability shint calls gets an issue**, assigned to the owner, labelled `bug`, `security` and `priority-HIGH`, on the open milestone due soonest - one per vulnerability (the title names it), not one a day;
- **the report is added to the Discussion [Security status](https://github.com/dmartsapp/shint/discussions/136)** (Announcements) as a comment, opening with *Status changed* when it has, so watching that discussion tells you; open issues whose vulnerability is no longer found are listed there, to be closed by hand;
- **the report goes to Slack**, passed or failed: green when shint and go-net are clean, amber when shint is clean but go-net is not (or its report is missing), red when shint itself calls a vulnerability;
- **the run fails** when shint calls a vulnerability or a scan could not run, so it shows red in the Actions list.

**What is waiting for me** opens the Slack message and the run's page (`.github/scripts/waiting.py`): open pull requests, each with what it waits for - its checks, my approval or the merge; runs waiting at a gate, and runs left behind by a closed pull request; changes merged into a line and not released; workflows whose latest run on `main` failed, GitHub's Pages build included; merged branches not deleted; and actions behind their newest version once that is 14 days old, on `main`, `docs` and every line. It only reads, it stays out of the public Discussion, and it never fails the run.

`make vulncheck-daily` runs the same check locally and prints the report, touching nothing on GitHub. The script's tests run in `make workflows`.

## OpenSSF Scorecard

**Scorecard** (`.github/workflows/scorecard.yaml`, since v4.6.0) runs [OpenSSF Scorecard](https://scorecard.dev) after every merge to `main` - the push-to-main shape of [the trigger rule](#the-workflow-trigger-rule), so in practice once a release - publishes the result to scorecard.dev, where the [viewer](https://scorecard.dev/viewer/?uri=github.com/dmartsapp/shint) shows every check, what it found and how to fix it, and keeps it as the run's artifact (`scorecard.json`, 90 days). The README's badge reads the published score. It builds nothing, has no secret and grants `id-token: write` (to sign the result it sends) and `contents: read`, nothing at the top.

**Scorecard's API refuses a result from a workflow that breaks its rules**, so keep the file as it is: no top-level `env:` or `defaults:`, no write permission at the top, `id-token: write` only in the job that runs `scorecard-action`, an Ubuntu runner, and no step but `actions/checkout`, `actions/upload-artifact`, `github/codeql-action/upload-sarif`, `step-security/harden-runner` and `ossf/scorecard-action`.

**Where it stands.** Measured on 2026-12-17, before the workflow's first run on `main`: Scorecard v5.7.0 on a throwaway public copy of v4.6.0's files, for the checks that read the files, and on `dmartsapp/shint` itself for the checks that read the repository - its age, rules, releases and history. Together, about **7.2 of 10**. From v4.6.0's release the badge shows the live score, and the [viewer](https://scorecard.dev/viewer/?uri=github.com/dmartsapp/shint) every check's findings.

| Check | Score | Why | Next |
|---|:-:|---|---|
| Dangerous-Workflow, Token-Permissions, Pinned-Dependencies, Binary-Artifacts | 10 | Every action by SHA, every image by digest, every `go install` by version; nothing granted at the top of a workflow; no binaries in the repository | - |
| Vulnerabilities, Security-Policy, License, Dependency-Update-Tool | 10 | No open advisories; `SECURITY.md`; MIT; `.github/dependabot.yml` | - |
| Fuzzing | 10 | The [fuzz tests](tech-testing.md#fuzz-tests) | - |
| Maintained, Packaging | 10 | Commits and issues every week; the release workflow publishes packages and images | - |
| Signed-Releases | 2 | Of the last five releases, pre-releases included, only v4.6.0-rc.4 has provenance (`shint.intoto.jsonl`); from v4.6.0 every release has it, so it rises with each one | [#144](https://github.com/dmartsapp/shint/issues/144), waiting (the pipeline is frozen): confirm, and immutable releases |
| SAST | 0 | CodeQL runs as GitHub's default setup, which Scorecard cannot see: it looks for a code-scanning workflow file, or checks on merged pull requests | [#143](https://github.com/dmartsapp/shint/issues/143), waiting (the pipeline is frozen): CodeQL from a workflow file |
| CII-Best-Practices | 0 | No [OpenSSF Best Practices](https://www.bestpractices.dev) badge yet - a questionnaire I fill in | [#145](https://github.com/dmartsapp/shint/issues/145), waiting (the pipeline is frozen): the passing level |
| Branch-Protection | 3 | `main` refuses force-pushes and deletion; the next tier wants every change approved in a pull request | None: I maintain shint alone |
| Code-Review | 0 | Changes reach `main` without a second person's approval | None: I maintain shint alone |
| Contributors | 0 | Counts the organisations contributors come from | None |
| CI-Tests | - | Not scored: there are no pull requests to look at | - |

The three v4.7.0 issues would add about 1.2 together, to about 8.4; Branch-Protection and Code-Review stay where they are while I maintain the project alone.

## Automation GitHub manages

A few more things run that are **not defined by files in this repository**; they are switched on in the repository settings. None of them builds or publishes a release, and none is started by a `release/**` branch:

| Name | What it is |
|---|---|
| CodeQL | GitHub's "default setup" code scanning of the workflow files, the Go code and the Python scripts (Go and Python since 2026-12-14); it appears in the Actions list as a dynamic workflow on pushes to `main`, on pull requests to it and on a weekly schedule. Its threat model is **remote**, GitHub's default: the threat model "remote and local" counts every command-line argument, environment variable and file as an attacker's, and so flagged 57 places where shint and its scripts do what the person running them asked, with that person's own permissions - shint never asks for more. With **remote**, two were left, both dismissed with their reasons: `tls` skipping verification in the handshake (on purpose: it shows an untrusted certificate, then verifies the chain itself) and the trigger check printing a secret's name (never a value). A finding is reviewed and fixed or dismissed with its reason, in the repository's Security tab. |
| pages-build-deployment | Publishes the [documentation site](tech-docs.md) from `main` after a push. |
| Graph update | Keeps GitHub's dependency graph current after a push to `main`. |
| Dependabot security updates | Opens a pull request when a Go module shint uses has a published vulnerability (branches named `dependabot/go_modules/...`). The weekly version updates are this repository's own, in `.github/dependabot.yml` ([Pinned actions and images](#pinned-actions-and-images)). |

## Watching a release

`make release` pushes the rc tag, which starts the rc run, and follows it: it says when the build is done and the run is waiting at Gate 1 - with the draft's link and where to approve - and when the rc is a pre-release with its report. Then it asks, pushes the tag `vX.Y.Z`, which starts the final run, says when that run is waiting at Gate 2, and prints every job's result at the end. The result arrives in Slack when the run's last job finishes (see [Slack notification](#slack-notification)). To follow it from the terminal yourself, use the GitHub CLI:

```bash
git push origin v{{version}}-rc.1                     # start the rc run (make release does this)
gh run list --workflow release.yaml --limit 3    # the rc runs, named after their rc; "waiting" is Gate 1
gh run list --workflow final.yaml --limit 3      # the final runs; "waiting" is Gate 2
gh run watch <run-id> --exit-status              # every job, live, until the run finishes
gh run view <run-id>                             # the jobs and their results
gh run view <run-id> --log-failed                # only the failing steps' logs
gh run rerun <run-id> --failed                   # the failed jobs again, and the ones they held up
gh release view v{{version}}-rc.1                      # the rc's draft or pre-release
gh release view v{{version}}                           # the release and its assets
```

Typical durations (from v4.4.0's runs): the guard a few seconds, the three checks under a minute each, the 18 binaries about a minute side by side, the release half a minute, the two image builds six to seven minutes - about eight minutes from the tag to the announcement. From v4.6.0 the images copy the release's binaries instead of compiling (#131): about a minute each, after the binaries; the build reaches Gate 1 about five minutes after the run starts, and the publish phase takes about two minutes after the approval (the 2026-12-12 rehearsal).

## Reproducing the checks locally

```bash
make check         # gofmt, go vet, go test -race, golangci-lint, Hadolint, govulncheck, docs and workflow checks, the battery
make test-full     # the same, plus the live smoke test - before a release
```

The Makefile is the single place these are defined; see [Testing](tech-testing.md#running-the-tests) for what each target does and which tools it needs. The lint version is checked against the one CI pins.

## What CI does not do

- **It does not run the tests for a branch.** The Release workflow lints, checks vulnerabilities and builds; it does not run `go test`. [The pull request checks](#the-checks-of-a-pull-request) run the whole suite for a pull request into a release line, and `make attest` before every rc; a branch pushed without a pull request runs nothing. Run `make check` locally first ([Testing](tech-testing.md#running-the-tests)).
- **It does not run on branches**, so without a pull request problems surface at tag time. (A workflow file on a branch does nothing until it is merged - except in a pull request into a release line, whose checks run the pull request's own copy of the workflows, read-only; see [What a pull request can change](#the-checks-of-a-pull-request). Only an rc tag starts a release's build, only the release tag its publishing, and for the daily vulnerability check alone, its schedule.)
- **It does not release just any run.** A run started by anything but an rc tag, on a commit not stamped, not attested or not on top of `main`, or on a version already released is refused by the [guard](#the-release-guard) before anything is built.
- **It does not publish on its own.** Nothing is published until I approve the draft, and nothing but the rc's pre-release until the second approval ([The approval gates](#the-approval-gates)); a build that fails publishes nothing.
- **It cannot un-publish.** A publish step that fails after the approval leaves the rest of the publish phase to re-run (the release itself is already out); see [Releases and tagging](tech-release.md#when-a-release-goes-wrong).

## Backup mirror

The repository is mirrored to a second, currently private git host, kept in sync automatically and independently of anything in this document - no workflow here pushes to it, and nothing about the CI/CD pipeline above depends on it existing. It exists purely so the source and its full history survive an outage or loss of access to the primary repository; it is not a second place to file issues, open pull requests, or expect any of the automation described on this page.
