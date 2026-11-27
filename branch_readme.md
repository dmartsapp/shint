# shint v4.5.0 - work in progress

Summary:
Includes:

> The working page for `release/v4.5.0`: what the release is meant to deliver, the bugs it fixes, what changed, and what is left to do - kept up to date as the branch moves. **`Summary:`** is the one plain-language line main's README roadmap will show for this release; **`Includes:`** names releases folded into this one (like `v4.4.0`), if any. `make release` reads both, refuses to publish while anything under **To do** is unchecked, and moves this file to `releases/v4.5.0.md` in the release commit, where it stays on `main` as the release's record. Main's roadmap row links here in the meantime.

| | |
|---|---|
| Milestone | [v4.5.0](https://github.com/dmartsapp/shint/milestone/5) - due 2026-12-13 |
| Built on | `main`, after the v4.4.0 tag |
| Everything that differs from main | [main...release/v4.5.0](https://github.com/dmartsapp/shint/compare/main...release/v4.5.0) |

## To do

- [ ] every target and bug below is done, or moved to a later milestone
- [ ] the changelog has an entry for every change a user would notice
- [ ] `Summary:` above says what this release is, in plain language

## Targets

| Target | Issue | State |
|---|---|---|
| `speed`: throughput between two of your machines, both running shint - TCP goodput per stream and in total, UDP loss and jitter, both directions | [#118](https://github.com/dmartsapp/shint/issues/118) | Not started |
| `disk`: sequential and random I/O on a directory or a raw device - direct I/O, never writing to a disk that is in use or not blank | [#85](https://github.com/dmartsapp/shint/issues/85) | Not started |
| `fc`: Fibre Channel path checks - the remote port logged in and online, its LUNs running - without privileges | [#81](https://github.com/dmartsapp/shint/issues/81) | Not started |
| `ipinfo`: who owns an address and where it is registered, answered offline from data in the binary | [#104](https://github.com/dmartsapp/shint/issues/104) | Not started - the name, the data's sources and its size are still to decide |
| One Release workflow instead of seven - jobs that depend on each other, every result passed on | [#117](https://github.com/dmartsapp/shint/issues/117) | Done on `main` - [`351f9dc`](https://github.com/dmartsapp/shint/commit/351f9dc), and [`8efe1c8`](https://github.com/dmartsapp/shint/commit/8efe1c8) after two rehearsals in a scratch repository; this release is its first real run |
| `ss` on FreeBSD and NetBSD, on Solaris 11, and on illumos | [#105](https://github.com/dmartsapp/shint/issues/105), [#113](https://github.com/dmartsapp/shint/issues/113), [#114](https://github.com/dmartsapp/shint/issues/114) | Moved to v4.6.0 (2026-11-26), to keep this release to `speed`, `disk`, `fc` and `ipinfo` |

## Bugs

| Issue | State |
|---|---|

## Other changes
