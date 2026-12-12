# shint v4.5.1 - work in progress

Summary: apt and dnf packages - `sudo apt install shint`, `sudo dnf install shint` - which v4.5.0's release failed to build
Includes:

> The working page for `release/v4.5.1`: what the release is meant to deliver, the bugs it fixes, what changed, and what is left to do - kept up to date as the branch moves. **`Summary:`** is the one plain-language line main's README roadmap will show for this release; **`Includes:`** names releases folded into this one (like `v4.4.0`), if any. `make release` reads both, refuses to publish while anything under **To do** is unchecked, and moves this file to `releases/v4.5.1.md` in the release commit, where it stays on `main` as the release's record. Main's roadmap row links here in the meantime.

| | |
|---|---|
| Milestone | [v4.5.1](https://github.com/dmartsapp/shint/milestone/15) - due 2026-12-13 |
| Built on | `main`, after the v4.5.0 tag |
| Everything that differs from main | [main...release/v4.5.1](https://github.com/dmartsapp/shint/compare/main...release/v4.5.1) |

## To do

- [x] every target and bug below is done, or moved to a later milestone
- [x] the changelog has an entry for every change a user would notice
- [x] `Summary:` above says what this release is, in plain language

## Targets

| Target | Issue | State |
|---|---|---|
| apt and dnf: the `.deb` and `.rpm` packages built, attached and put in [pkg.dmarts.app](https://pkg.dmarts.app) by the release - v4.5.0's job failed | [#124](https://github.com/dmartsapp/shint/issues/124) | Done - `14e6f26`; this release is the job's first successful run |

## Bugs

| Issue | State |
|---|---|
| [#126](https://github.com/dmartsapp/shint/issues/126) v4.5.0's deb and rpm job failed: the release runner moved to ubuntu-26.04, whose rpm 6 broke the signing command and signs v6 packages in a form the rpm of RHEL, Rocky and Alma 8 and 9 does not read | Fixed - `14e6f26`: rpm's own signing command with gpg's options in its `gpg.conf`, and v4 packages (`_rpmformat 4`); both package tests on ubuntu 24.04 and 26.04, and v4.5.0's binaries packaged on 26.04 into a signed repository that Debian 12/13, Ubuntu 22.04/24.04, Fedora and Rocky 8/9 install from with signature checks |

## Other changes
