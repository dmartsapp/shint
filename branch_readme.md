# shint v4.6.0 - work in progress

Summary: `speed` - the throughput between two of your machines; `disk` - how fast a disk reads and writes; and `ss` on FreeBSD, NetBSD and OpenBSD
Includes:

> The working page for `release/v4.6.0`: what the release is meant to deliver, the bugs it fixes, what changed, and what is left to do - kept up to date as the branch moves. **`Summary:`** is the one plain-language line main's README roadmap will show for this release; **`Includes:`** names releases folded into this one (like `v4.4.0`), if any. `make release` reads both, refuses to publish while anything under **To do** is unchecked, and moves this file to `releases/v4.6.0.md` in the release commit, where it stays on `main` as the release's record. Main's roadmap row links here in the meantime.

| | |
|---|---|
| Milestone | [v4.6.0](https://github.com/dmartsapp/shint/milestone/12) - due 2027-01-03 |
| Built on | `main`, after the v4.5.2 tag |
| Everything that differs from main | [main...release/v4.6.0](https://github.com/dmartsapp/shint/compare/main...release/v4.6.0) |

## To do

- [ ] every target and bug below is done, or moved to a later milestone
- [ ] the changelog has an entry for every change a user would notice
- [ ] `Summary:` above says what this release is, in plain language
- [ ] go-net's new `speed` module tagged, its docs and an Example for every exported name on go-net.dmarts.app, and `go.mod` on the tag
- [ ] `speed` run between two real machines (Linux and macOS at least), its numbers compared with `iperf3` on the same path
- [ ] `ss` tried on FreeBSD, NetBSD and OpenBSD, as a normal user and as root, each kernel layout checked against the system's own `sockstat`/`fstat`
- [ ] `disk` tried on real disks on Linux, macOS and Windows, and on a Linux loop device for raw-device reads (the loop device made by the maintainer as root)
- [ ] every platform test run for this release has its results file committed in `test/platforms/results/` (`.root.txt` for a run as root), and `make readme` has written the README and the Limitations page from them
- [ ] the test binaries tried on FreeBSD, NetBSD, OpenBSD, Solaris and Windows, and profiled on each of them, with the runs filed under `.profiling/v4.6.0/` ([#132](https://github.com/dmartsapp/shint/issues/132))

## Targets

Scope settled on 2026-12-12 (owner's decisions): all seven issues stay (#134, README automation, and #135, the daily vulnerability check, added the same day). `speed`'s network code goes into go-net as a new module, like `ping` and `telnet`, and shint adds the commands. `disk` ships directory runs and raw-device **reads**; raw-device writes move to [#133](https://github.com/dmartsapp/shint/issues/133). `ss` covers OpenBSD too.

Order of work (owner's decision, 2026-12-12: `disk` before `speed`): the release items first - #51, #131, #128, rehearsed together in a throw-away repository, then #134 and #132 - then `disk`, then `ss` on the BSDs, then `speed`. If the date gets tight, `speed` moves to v4.7.0.

| Target | Issue | State |
|---|---|---|
| Release images built from the release's own Linux binaries: no second compile under QEMU, built once for both registries, the image's binary byte-identical to the published one | [#131](https://github.com/dmartsapp/shint/issues/131) | Done - the `Dockerfile`'s `release` stage, `image-binaries.sh` (checks before and after the push); still two jobs, one per registry, each now a copy of seconds rather than a compile. Rehearsed 2026-12-12 in a throw-away repository: build and push 23 s, both platforms' `/shint` matched the published checksums |
| The Performance page shows every platform the release was tested on: `make profile-import` files a platform's run under the release, and the working page's To do asks for them | [#132](https://github.com/dmartsapp/shint/issues/132) | Built - `make profile-import RUN=<dir> TAG=vX.Y.Z` (`6bb4417`) files a test build's run under the release, refused unless the binary's commit has the same code as the tree; `make release` lists every machine the release was profiled on; `disk` and `disk-jobs8` scenarios added. v4.5.2's FreeBSD, NetBSD and OpenBSD runs imported 2026-12-13: the Performance page shows five machines. To do: the v4.6.0 runs on the final build (under To do) |
| Security posture: a daily vulnerability check of `main`, the release being built and the latest release binary, with go-net's own daily check - an issue per vulnerability, the Security status discussion, Slack; the one scheduled workflow, held in by the trigger check; documented on the Security page, in SECURITY.md and the README | [#135](https://github.com/dmartsapp/shint/issues/135) | Done - the check on `main` via branch `ci/vulncheck-daily` (`f714854`, merged here); documentation on this branch |
| README and Limitations generated from their sources - the committed platform results, the milestones, the open bugs, the install channels - and `make check` failing when they drift | [#134](https://github.com/dmartsapp/shint/issues/134) | Done - `readme-generate.py` (`make readme`): the README's platform grid and the Limitations page's "Last run" column from the committed results (`.root.txt` for a run as root, checked by `platforms.py`), the open bugs, the planned rows from the milestones (`readme-reconcile.py --plans`; v4.7.0 and v5.0.0 got `Summary:` lines); the install channels checked; `make check` fails on drift; `make release` writes it all and `release-check` accepts the regions. To do: the owner pushes `docs/readme-generated-markers` to `main` (it only adds the markers), then main is merged here |
| shellcheck back on in `make workflows`, its findings in the workflow scripts fixed | [#51](https://github.com/dmartsapp/shint/issues/51) | Done - the findings were in the workflows #117 replaced: actionlint with shellcheck 0.10.0 finds nothing in today's; `make workflows` runs it again, `make tools` requires it, and Check installs it by name |
| Release approval gate (owner's decision, 2026-12-12): the run builds everything first - the release as a draft, the images by digest - waits for the owner's approval in GitHub's environment `release`, then publishes from what was built; the tag is made by the run, after the approval, so it only exists for a release that went out; started by `make release` (`workflow_dispatch`, held by the trigger rule), not by a tag. A throw-away rehearsal repository is used only when the release flow itself changes. (The docs site still deploys from `main`, which has the release commit before the run.) | [#128](https://github.com/dmartsapp/shint/issues/128) | Built - `release.yaml` in two phases, `verify-release.sh`, `release-tag.sh`, `image-tags.sh`, `release.py`, the trigger rule, docs (tech-ci: The approval gate; tech-release: Rehearsing a change to the release flow). Environment `release` created on dmartsapp/shint 2026-12-12 (required reviewer: the owner; `main` only). Rehearsed 2026-12-12 in farhansabbir/shint-rehearsal-gate: run 1 found the publish jobs skipped after the approval (fixed, held by the trigger rule); run 2 published whole after one re-run of GHCR tags (an exit 255 not reproduced; logged better now). To do: the owner deletes the rehearsal repository and its GHCR package |
| `speed`: `shint listen speed <port>` and `shint speed <host> <port>` - TCP goodput per stream and in total, UDP loss and jitter, `--reverse` and `--bidir`; shint's own small protocol, the listener only ever sending to its control connection's address; the network code in go-net's new `speed` module | [#118](https://github.com/dmartsapp/shint/issues/118) | To do |
| `ss` on FreeBSD, NetBSD and OpenBSD: sockets and their owners from the kernel's `sysctl` tables, without privileges; an unknown table layout refused, never guessed | [#105](https://github.com/dmartsapp/shint/issues/105) | To do |
| `disk <dir\|device>`: sequential and random reads and writes on a directory (shint's own files, cleaned up), and reads on a raw device - IOPS, throughput and latency percentiles, direct I/O, random data a storage array can't shrink; never asks for privileges | [#85](https://github.com/dmartsapp/shint/issues/85) | Built - `lib/handlers/disk` (direct I/O per system: `O_DIRECT`, `F_NOCACHE`, unbuffered on Windows, buffered with fsync and a WARN where refused; a 1% latency histogram; blocks stamped so none repeat; files filled before measuring; the 10% free-space rule), `main_disk.go`, Go tests, battery cases (`cases_disk.py`, group U), the [disk](https://shint.dmarts.app/docs/disk.html) page. Defaults (owner's decisions, 2026-12-12): a directory is written then read, `--jobs 1`, `--size` is the working set (1G, or all of a device), 10 s a phase. a WARN for a directory on a filesystem in memory (`tmpfs`, `ramfs`, `mfs`: Linux 6.6+ accepts `O_DIRECT` on tmpfs and ignores it) and on ZFS (its ARC answers 4K reads whatever shint asks: 2.4 µs on FreeBSD 14.4); the directory's filesystem named on the `start` line and in `--json`, and a network filesystem (NFS, SMB, sshfs, a Windows network drive) said to be what the run measures (owner's request, 2026-12-13). Several directories or devices measured at the same time, `--jobs` and `--size` for each, a total line; `--rate` (I/Os a second per job, no catch-up bursts), `--randombs MIN-MAX`, and `--smallfiles` (create with fsync, read, delete; 4K files by default, `--size` up to 1M; creating stops at the 10% rule) (owner's request, 2026-12-13; 54 battery cases now). Tried on macOS (APFS), Linux (jh2, Debian 13: ext4 direct; `/tmp` and `/dev/shm` on tmpfs warned), FreeBSD 14.4 (ZFS), NetBSD 11.1 (FFS direct; tmpfs `/tmp` warned) and OpenBSD 8.0 (FFS, buffered with its WARN), as a normal user (raw-device reads refused with the right group named), and as root: platform tests 34/34 on all three, raw-device random 4K reads on FreeBSD (`/dev/ada0`, 357 IOPS) and NetBSD (`/dev/rwd0d`, 1434 IOPS); OpenBSD (`/dev/rsd0c`, 1579 IOPS: its size now read from the disklabel, and a raw character device reported as direct I/O). To do: the real-disk runs under To do |
| `disk`: writes to a raw device | [#133](https://github.com/dmartsapp/shint/issues/133) | Moved to v4.7.0 |

## Bugs

| Issue | State |
|---|---|

## Other changes

- Coverage of the Go tests measured at every release: `make coverage`, the [Test coverage](https://shint.dmarts.app/docs/tech-coverage.html) page, a coverage badge and a pkg.go.dev badge on the README (`1213d3d`)
- A patch release's notes and announcements carry what's new in its minor version (`changelog-minor.sh`, `721d438`), after v4.5.2's page read as an apt and dnf fix only
- Battery on a one-CPU OpenBSD: the 100-connection and 150-connection cases overflowed its listen queue (128) and waited out a 6 s SYN retry; the 100-connection cases now allow 10 s, and the 150-connection listen case sends on each connection as it opens - not a shint bug
- Secret scanning and push protection turned on for the repository (2026-12-13)
