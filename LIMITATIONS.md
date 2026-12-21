# Limitations

What shint deliberately does not do, what differs by platform, and which of its builds have been run.

- **Use it on networks you run, or have permission to test.** Its scans are ordinary connections that the target's firewall and services log, and it deliberately has nothing for scanning unnoticed. A sweep of public addresses warns before it starts and is paced by `--delay` (a probe a second by default).
- **It never asks for root**, so nothing that needs raw packets: no SYN scans, no packet capture, no traceroute. Your platform and your privileges can open up more than everyone gets; from v4.7.0 shint shows only the commands and switches that work on your system, for you ([#151](https://github.com/dmartsapp/shint/issues/151)).
- **Some commands differ by platform.** `ss` lists sockets on Linux, Windows, FreeBSD, NetBSD and OpenBSD (macOS, Solaris and illumos are planned for v4.7.0; the AIX binary has no `ss`). `ip route` and `ip arp` work on Linux, macOS, the BSDs and Windows. On FreeBSD, NetBSD, OpenBSD and Solaris only root can `ping`: they have no ICMP socket a normal user may open ([#112](https://github.com/dmartsapp/shint/issues/112)).
<!-- generated: platforms - make readme writes this from test/platforms/results/; edit those, not this -->
- **Not every build has been run.** Every release ships 18 binaries; the project has results for 9 of them:

| Platform | amd64 | arm64 | Other |
|---|:-:|:-:|:-:|
| macOS | ⬜ | ✅ every change | - |
| Linux | ✅ every change | ✅ a dev build of 2026-12-21 | ⬜ arm &nbsp; ⬜ ppc64le |
| Windows | ✅ a dev build of 2026-11-19 | ⬜ | - |
| FreeBSD | ✅ a dev build of 2026-12-21 | ⬜ | - |
| NetBSD | ✅ a dev build of 2026-12-21 | ⬜ | - |
| OpenBSD | ✅ a dev build of 2026-12-21 | ⬜ | - |
| Solaris | ✅ a dev build of 2026-12-21 | - | - |
| illumos | ✅ a dev build of 2026-12-21 | - | - |
| Android | - | ⬜ | - |
| AIX | - | - | ⬜ ppc64 |

✅ **every change**: the whole test suite runs on it. ✅ **vX.Y.Z**: its [platform test](test/platforms/) passed with that release's binary, as a normal user or as root - the [results](test/platforms/results/) are committed. ❌: its last run failed. ⬜ built for every release, with no run committed yet: if you use one, a run of its platform test is the most useful thing you can send ([Testers wanted](https://shint.dmarts.app/docs/limitations.html#testers-wanted)). A dash: there is no such build.
<!-- end generated: platforms -->
Everything else - what was tested where, what differs, the bugs still open - is on the [Limitations page](https://shint.dmarts.app/docs/limitations.html).

**Machines and hardware wanted.** AIX, Solaris, illumos, other CPUs, Fibre Channel or SAS storage, which `multipath` waits for, and NICs with LACP: if you can lend access, lend hardware or fund it, see [Help wanted](https://github.com/dmartsapp/shint/wiki/Help-wanted).

Back to the [README](readme.md).
