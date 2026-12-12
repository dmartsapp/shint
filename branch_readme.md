# shint v4.5.2 - work in progress

Summary: the apt and dnf repository at pkg.dmarts.app - `sudo apt install shint`, `sudo dnf install shint` - which v4.5.1's release built the packages for but could not fill
Includes:

> The working page for `release/v4.5.2`: what the release is meant to deliver, the bugs it fixes, what changed, and what is left to do - kept up to date as the branch moves. **`Summary:`** is the one plain-language line main's README roadmap will show for this release; **`Includes:`** names releases folded into this one (like `v4.4.0`), if any. `make release` reads both, refuses to publish while anything under **To do** is unchecked, and moves this file to `releases/v4.5.2.md` in the release commit, where it stays on `main` as the release's record. Main's roadmap row links here in the meantime.

| | |
|---|---|
| Milestone | [v4.5.2](https://github.com/dmartsapp/shint/milestone/16) - no due date |
| Built on | `main`, after the v4.5.1 tag |
| Everything that differs from main | [main...release/v4.5.2](https://github.com/dmartsapp/shint/compare/main...release/v4.5.2) |

## To do

- [x] every target and bug below is done, or moved to a later milestone
- [x] the changelog has an entry for every change a user would notice
- [x] `Summary:` above says what this release is, in plain language

## Targets

| Target | Issue | State |
|---|---|---|
| apt and dnf: the release puts its `.deb` and `.rpm` packages in [pkg.dmarts.app](https://pkg.dmarts.app) - v4.5.1 built, signed and attached them, but the repository step failed | [#124](https://github.com/dmartsapp/shint/issues/124) | Fixed - `65cb26d`; this release is the repository step's first successful run |

## Bugs

| Issue | State |
|---|---|
| [#129](https://github.com/dmartsapp/shint/issues/129) v4.5.1's repository step failed with `apt-ftparchive is missing`: the ubuntu-26.04 runner image has no apt-utils, which ubuntu-24.04's had, and `make check` passed because the repository test skipped publishing when a tool was missing | Fixed - `65cb26d`: the release and check workflows install every packaging tool by name (rpm, createrepo-c, apt-utils, gnupg, git, openssh-client); `4df9923`: under GitHub Actions a missing tool fails the package tests instead of skipping them. Checked with the job's steps in a bare ubuntu:26.04 with only the workflow's install line, on v4.5.1's binaries: built, signed, and the apt and dnf repository written and pushed; without apt-utils the test now fails |

## Other changes
