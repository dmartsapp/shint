# shint v4.7.0 - work in progress

Summary: `inspect`, one command that checks a URL or host layer by layer and says where it breaks; the paths to SAN storage with `multipath`; bonds in `ip`; who owns an address with `ipinfo`; `ss` on macOS, Solaris and illumos; `disk` writes to a raw device; and every command shows only what it can do, on your system, as you
Includes:

> The working page for `release/v4.7.0`: what the release is meant to deliver, the bugs it fixes, what changed, and what is left to do - kept up to date as the branch moves. **`Summary:`** is the one plain-language line main's roadmap (`ROADMAP.md`) will show for this release; **`Includes:`** names releases folded into this one (like `v4.4.0`), if any. `make release` reads both, refuses to publish while anything under **To do** is unchecked, and moves this file to `releases/v4.7.0.md` in the release commit, where it stays on `main` as the release's record. Main's roadmap row links here in the meantime.

| | |
|---|---|
| Milestone | [v4.7.0](https://github.com/dmartsapp/shint/milestone/14) - due 2027-03-31 |
| Built on | `main`, after the v4.6.0 tag |
| Everything that differs from main | [main...release/v4.7.0](https://github.com/dmartsapp/shint/compare/main...release/v4.7.0) |

## To do

- [ ] every target and bug below is done, or moved to a later milestone
- [ ] the changelog has an entry for every change a user would notice
- [ ] `Summary:` above says what this release is, in plain language
- [ ] every platform test run for this release has its results file committed in `test/platforms/results/` (`.root.txt` for a run as root), and `make readme` has written `LIMITATIONS.md` and the Limitations page from them
- [ ] `pretasks/` is gone: each item taken into its issue's work, or dropped
- [ ] #151 run on a real BSD (FreeBSD or NetBSD): `ping` hidden from a normal user, offered with `sudo`
- [ ] the release-line flow of #171 is in place, and v4.6.1 went through it first
- [ ] every go-net module this release needs is tagged, and `go.mod` is on the tags, not on pseudo-versions
- [ ] the release pipeline is unchanged since v4.6.0, or changed only as [the freeze](https://shint.dmarts.app/docs/tech-release.html#the-release-pipeline-is-frozen) allows - a fix, a change GitHub forced, an update of a pinned action or tool, or an exception with its issue, listed here (`git diff --stat v4.6.0 -- .github Makefile Dockerfile` shows what changed)

## Dates

| | |
|---|---|
| Work starts | Jan 15, after the break (Dec 25 - Jan 15) |
| Features freeze | Mar 15 - a target not ready by then moves to v4.8.0 |
| Release | end of March (milestone due 2027-03-31): the first feature release on the three-month cadence |
| Backports | from v4.7.0, fixes go back to the previous minor, v4.6.x ([#147](https://github.com/dmartsapp/shint/issues/147), "Backports to the previous minor") |

Everything planned is built, on what we have: hardware we have no access to (Fibre Channel, SAS) waits, and the docs say so.

## Targets

### New commands and what they can do

| Target | Issue | go-net | State |
|---|---|---|---|
| `inspect`: one command that runs shint's checks against a URL or host - name, route, port, TLS, HTTP - and reports the layer where it breaks | [#110](https://github.com/dmartsapp/shint/issues/110) | - | Not started |
| Path diagnostics and DNS propagation for `inspect`: MTU, loss per hop, the hop that drops TCP or UDP, how far a DNS change has reached - without root | [#67](https://github.com/dmartsapp/shint/issues/67) | path diagnostics, DNS propagation (new) | Not started |
| `multipath`: the paths to SAN storage over iSCSI and NVMe over TCP - the devices on each path, which are the same device, offline paths, errors - without privileges; Linux binary only | [#81](https://github.com/dmartsapp/shint/issues/81) | multipath (go-net#2; v0.2.0 tagged, no FC/SAS) | go-net module tagged; shint command not started |
| `ip`: bonds and their members, with what is wrong; `--detailed` for interface hardware details (admin-only fields shown to root only, #151) | [#150](https://github.com/dmartsapp/shint/issues/150) | iface bonds (go-net#3) | Not started |
| `ipinfo`: who owns an address and where it is registered, answered offline from data in the binary | [#104](https://github.com/dmartsapp/shint/issues/104) | - | Not started |
| `disk` writes to a raw device (`--write --destroy-data`), refusing a device in use or not blank - validated on real devices | [#133](https://github.com/dmartsapp/shint/issues/133) | - | Not started |
| `shint man`: the manual page built into the binary, and installed by every package | [#157](https://github.com/dmartsapp/shint/issues/157) | - | `man/shint.1` and its test are in (held to `--help` and `mandoc -Tlint`); `shint man` and the packaging to do |

### Platforms

| Target | Issue | go-net | State |
|---|---|---|---|
| `ss` on macOS: sockets and their owners from the kernel's socket tables (`sysctl` pcblist_n), without privileges | [#152](https://github.com/dmartsapp/shint/issues/152) | - | Not started |
| `ss` on Solaris 11, from the kernel's MIB tables | [#113](https://github.com/dmartsapp/shint/issues/113) | - | Not started (Solaris VM: ask to boot it) |
| `ss` on illumos (OmniOS, OpenIndiana, SmartOS): the same MIB tables, owners through `/proc` | [#114](https://github.com/dmartsapp/shint/issues/114) | - | Not started (OmniOS VM) |
| Install with `pkg` and `pkg_add` on the BSDs: FreeBSD, OpenBSD and NetBSD repositories at pkg.dmarts.app, updated by every release | [#156](https://github.com/dmartsapp/shint/issues/156) | - | Not started (FreeBSD port submitted separately, bug 302374) |

### How shint behaves

| Target | Issue | go-net | State |
|---|---|---|---|
| Show only what works (#151) - relevance: every command declares the shared flags it uses, and its help and completion list only those; a command is offered only where it runs, as this user; a shared flag given anyway is named (`ignored=`, `params_ignored`) | [#151](https://github.com/dmartsapp/shint/issues/151) | ask before trying (go-net#4) - shint probes `ping` itself until it lands | Done on the branch - help, completion and the notice for every command; platform and privilege (each module decides; `ping` by trying its socket); a real FreeBSD run waits for the VMs |
| One shape for every command: a Module interface with shared run options and an output sink | [#47](https://github.com/dmartsapp/shint/issues/47) | - | Not started (#151's declarations are its first piece) |
| Source layout: the commands in a `cmd` package, one `main.go` at the root | [#148](https://github.com/dmartsapp/shint/issues/148) | - | Built 2026-12-27 on `dev/v4.7.0/cmd-package`: `cmd/` holds the commands, their flags and their tests (`root.go`, `disk.go`, `speed.go`, `ss.go`, ...); the root keeps one `main.go` with `Version`, handed to `cmd.Execute`; no behaviour change, the install command and every build path the same. The four pages that name the files (Source reference, Architecture, Command-line design, Testing) change on `docs`. Left for the rc: the guard, every binary, `make assurance` byte for byte |

### Release flow and checks (pipeline: exceptions to the freeze)

| Target | Issue | State |
|---|---|---|
| Release lines: the app releases alone - `release/vX.Y` for an x.y.0 and all its patches, `dev/vX.Y.Z/<topic>` branches by pull request, tag rules per branch; docs on `docs/vX.Y` with their own checks and a version dropdown, live only after their app version; the README static on `main` | [#171](https://github.com/dmartsapp/shint/issues/171) | Planned 2026-12-25; built from Jan 15, the separation when I say so; first run v4.6.1 |
| Release flow: to-dos as branches of the release branch, merged through an approval, the full tests and a merge queue; release branches build; `main` only verifies and publishes; backports to the previous minor | [#147](https://github.com/dmartsapp/shint/issues/147) | Rehearsed 2026-12-18/19 (`pretasks/147-release-flow/`); the plan is now #171 |
| Faster assurance, and a short summary - tests and attestation - in the Gate 2 approval | [#163](https://github.com/dmartsapp/shint/issues/163) | Not started (with #147) |
| Docs checks in `make check`, and the install content in one data file | [#154](https://github.com/dmartsapp/shint/issues/154) | Turned around by #171: docs checks leave `make check`; the validators move to the docs branches' checks |
| Fuzzing: long runs on a schedule, crashes become issues and seeds | [#165](https://github.com/dmartsapp/shint/issues/165) | Not started - a second scheduled workflow needs my OK first |
| Scorecard SAST: CodeQL from a workflow file, so Scorecard sees it | [#143](https://github.com/dmartsapp/shint/issues/143) | Not started |
| Scorecard Signed-Releases: every release's provenance counts; immutable releases considered | [#144](https://github.com/dmartsapp/shint/issues/144) | Not started (immutability tested 2026-12-18: kept off) |
| OpenSSF Best Practices badge, passing level | [#145](https://github.com/dmartsapp/shint/issues/145) | Not started |

### Measured and documented

| Target | Issue | State |
|---|---|---|
| Performance page: profile v4.7.0's final build on FreeBSD, NetBSD, OpenBSD, Solaris and Windows | [#142](https://github.com/dmartsapp/shint/issues/142) | At the end, on the final build |
| Platform tests: every binary's script run, results committed (the scripts now record the commands each binary offered) | - | At the end, on the release candidate |

## Bugs

| Issue | State |
|---|---|
| [#162](https://github.com/dmartsapp/shint/issues/162) Docker Hub tags job gets an empty image name: GitHub drops a job output that contains a secret (v4.6.0's tags were made by hand) - priority HIGH | Moved to v4.6.1 (#171's first run); must land on this line too - the workflow fix needs my OK |
| [#159](https://github.com/dmartsapp/shint/issues/159) `web`: take go-net web v0.3.2 - `BytesSent` could read 0 for a request that was sent | Moved to v4.6.1, after Jan 15; must land on this line too (it also made #168 and #170 red) |
| [#167](https://github.com/dmartsapp/shint/issues/167) `make release-start` leaves `docs/changelog.html` stale, so the new branch fails `make check` | Goes away with #171 (no committed HTML) |
| [#155](https://github.com/dmartsapp/shint/issues/155) `make check` leaves temp folders behind | Not started |

## Other changes

- `nmap --json` records `--delay` in `input_params.delay_ms` (it was always `0`); found by #151's tests.
- The v4.7.0 pre-tasks were merged in (ee19ff9): `man/shint.1` with `man_test.go`, and `pretasks/` (to go before the release).

## Not in v4.7.0

| Issue | Where |
|---|---|
| [#166](https://github.com/dmartsapp/shint/issues/166) Platform tests in CI, with the release's own binaries | v4.8.0 |
| [#48](https://github.com/dmartsapp/shint/issues/48) `listen tcp` runs `listen http` | v5.0.0 (v4.8.0 is the last release with `listen tcp`) |
| [#164](https://github.com/dmartsapp/shint/issues/164) An independent audit of shint and go-net | No milestone: get ready, then apply for a funded one |
