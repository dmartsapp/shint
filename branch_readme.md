# shint v4.5.0 - work in progress

Summary: shint moves onto go-net, its own network library - `ping` gains `--interface`, statistics on `Ctrl+C` and root on the BSDs and Solaris, and `--delay` now means at once (0) or strictly one at a time
Includes:

> The working page for `release/v4.5.0`: what the release is meant to deliver, the bugs it fixes, what changed, and what is left to do - kept up to date as the branch moves. **`Summary:`** is the one plain-language line main's README roadmap will show for this release; **`Includes:`** names releases folded into this one (like `v4.4.0`), if any. `make release` reads both, refuses to publish while anything under **To do** is unchecked, and moves this file to `releases/v4.5.0.md` in the release commit, where it stays on `main` as the release's record. Main's roadmap row links here in the meantime.

| | |
|---|---|
| Milestone | [v4.5.0](https://github.com/dmartsapp/shint/milestone/5) - due 2026-12-20 |
| Built on | `main`, after the v4.4.0 tag |
| Everything that differs from main | [main...release/v4.5.0](https://github.com/dmartsapp/shint/compare/main...release/v4.5.0) |

## To do

- [x] every target and bug below is done, or moved to a later milestone
- [x] the changelog has an entry for every change a user would notice
- [x] `Summary:` above says what this release is, in plain language
- [x] the test binaries tried on FreeBSD, NetBSD, Solaris and Windows, as a normal user and (on the BSDs and Solaris) as root for `ping` (#112)
- [x] go-net's modules tagged v0.2.0 (`80d0417`), and `go.mod` moved from the pre-release commit to the tags
- [x] go-net's latest tags (v0.3.0; `iface` and `neigh` v0.3.1), and `ip route`, `ip arp` and `--interface` on its `route`, `neigh` and `iface` modules in place of shint's own copies
- [x] the package repository's secrets `PACKAGES_GPG_KEY` and `PACKAGES_DEPLOY_KEY` set, and `pkg.dmarts.app` in DNS with HTTPS enforced on its Pages (#124)

## Targets

Changed on 2026-12-10 (owner's decision): v4.5.0 is shint's move onto go-net, this project's network library; `speed`, `disk`, `fc` and `ipinfo` move to later releases.

| Target | Issue | State |
|---|---|---|
| shint on go-net: `ping`, `telnet`, `nmap`'s port checks, `udp`, `web`, `rdns` and `dns`'s questions; go-ping removed | [#70](https://github.com/dmartsapp/shint/issues/70) | Done - `3eb834a`, `81cbd26`, `eec8345`, `2518ec3`, `fee4bdc`, `b88fdc1`, `9c3a37f`; battery 574/574 on Debian 13 (jh2) and 566/566 on macOS |
| `--delay 0` runs `telnet`, `web` and `udp` attempts at once, any other delay one at a time from the end of the last; the first attempt starts at once | [#86](https://github.com/dmartsapp/shint/issues/86) | Done - `eec8345`, `2518ec3`, `fee4bdc`; `tls`, `ntp`, `rdns`, `dns` and `wol` start their first attempt at once too, `ac0e138` |
| `--interface` on `ping` | [#70](https://github.com/dmartsapp/shint/issues/70) | Done - `3eb834a` |
| Homebrew: `brew install dmartsapp/tap/shint` on macOS and Linux; every release updates the tap, [dmartsapp/homebrew-tap](https://github.com/dmartsapp/homebrew-tap) | [#122](https://github.com/dmartsapp/shint/issues/122) | Done - the tap (with v4.4.0, tested on macOS and Linux); the release workflow's `homebrew` job on this branch. This release is the job's first real run |
| winget: every release submitted to microsoft/winget-pkgs as `dmartsapp.shint` (Microsoft validates each version) | [#123](https://github.com/dmartsapp/shint/issues/123) | Done - the release workflow's `winget` job on this branch; the first version (4.4.0) is submitted by hand, then the job takes over |
| apt and dnf: `apt install shint` and `dnf install shint` from a signed repository at [pkg.dmarts.app](https://pkg.dmarts.app) ([dmartsapp/packages](https://github.com/dmartsapp/packages)); every release builds the `.deb` and `.rpm` packages, attaches them and updates the repository | [#124](https://github.com/dmartsapp/shint/issues/124) | Done - the release workflow's `linux-packages` job on this branch; v4.4.0's binaries packaged and installed, upgraded and removed from a test copy on Debian 12/13, Ubuntu 22.04/24.04, Fedora and Rocky 8/9. This release is the job's first real run |
| One Release workflow instead of seven - jobs that depend on each other, every result passed on | [#117](https://github.com/dmartsapp/shint/issues/117) | Done on `main` - [`351f9dc`](https://github.com/dmartsapp/shint/commit/351f9dc), and [`8efe1c8`](https://github.com/dmartsapp/shint/commit/8efe1c8) after two rehearsals in a scratch repository; this release is its first real run |
| `speed` ([#118](https://github.com/dmartsapp/shint/issues/118)), `disk` ([#85](https://github.com/dmartsapp/shint/issues/85)), `ss` on more systems ([#105](https://github.com/dmartsapp/shint/issues/105), [#113](https://github.com/dmartsapp/shint/issues/113), [#114](https://github.com/dmartsapp/shint/issues/114)), [#51](https://github.com/dmartsapp/shint/issues/51) | | Moved to v4.6.0 |
| `fc` ([#81](https://github.com/dmartsapp/shint/issues/81)), `ipinfo` ([#104](https://github.com/dmartsapp/shint/issues/104)) | | Moved to v4.7.0 |

## Bugs

| Issue | State |
|---|---|
| [#14](https://github.com/dmartsapp/shint/issues/14) `ping --timeout` did not cover the name lookup | Fixed - `3eb834a` |
| [#25](https://github.com/dmartsapp/shint/issues/25) `Ctrl+C` ended `ping` with no statistics | Fixed - `3eb834a` |
| [#112](https://github.com/dmartsapp/shint/issues/112) `ping` did not work on the BSDs and Solaris, even as root | Fixed (raw socket for root) - `3eb834a`; tried on the systems themselves with the test build 85c280e on 2026-12-12: root pings on OpenBSD, NetBSD, Solaris 11.4 and FreeBSD 14.4, a normal user is told it cannot open an ICMP socket |
| [#119](https://github.com/dmartsapp/shint/issues/119) Go 1.27.4 standard library: GO-2026-7052, -7051, -7049, -7038 | Fixed - Go 1.27.5 and `golang.org/x/net` v0.64.0, `ad087cd`; advisory on the Security page, `52449eb` |
| [#125](https://github.com/dmartsapp/shint/issues/125) `listen tcp` ended (exit 0) when `accept` failed with too many open files - every release since v4.0.0; found on FreeBSD | Fixed - `80f9c01`; battery case that runs it out of descriptors, failing on the old build on macOS, Linux and FreeBSD, `f2bf839` |
| (no issue) A link-local address with its zone (`fe80::1%eth0`) always failed on `ping`, `telnet`, `udp`, `nmap`, `tls` and `ntp`; go-ping sent no more than 1000 requests whatever `--count` said | Fixed - `81cbd26`, and for `nmap`, `tls` and `ntp` `5c40a87` |

## Other changes
