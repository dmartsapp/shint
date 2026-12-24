---
title: Limitations
lead: What shint cannot do, where it has not been tested, and what is still broken. Said plainly, so nothing surprises you on a machine that matters.
description: shint's limitations - the platforms it is built for but not tested on, the commands that differ by platform, what it deliberately does not do, and the bugs still open - and how you can help test it.
section: Reference
order: 2
nav: Limitations
---

## Where shint is tested, and where it is not

shint is built for 18 platforms. Every release ships all of them. But only two are tested regularly, and that is the biggest limitation there is.

<!-- generated: tested - make readme writes the "Last run" column from test/platforms/results/; the rest is written by hand -->
| Platform | Binaries | Last run | Notes |
|---|---|---|---|
| macOS on Apple silicon | `shint.darwin.arm64` | **Every change**: `make check` on the maintainer's Mac | The unit and command-line tests, a battery of more than 500 black-box cases, lint and the vulnerability check. A live smoke test against real hosts runs before each release. |
| Linux on amd64 | `shint.linux.amd64` | **Every merge**: `make check` on GitHub's Ubuntu runners | The same test suite. `ss` was also checked against a real Linux host when it was written. |
| Linux on arm64, 32-bit arm and ppc64le; macOS on Intel | `shint.linux.arm64`, `shint.linux.arm`, `shint.linux.ppc64le`, `shint.darwin.amd64` | `linux/arm64`: ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/linux-arm64.txt), Linux 6.12.122+deb13-arm64, Debian GNU/Linux 13 (trixie), as a normal user: 36 passed; the others: no run committed. | The code is the same as on their tested siblings, so problems are unlikely, but nobody checks. |
| Windows on amd64 | `shint.windows.amd64.exe` | ✅ [a dev build of 2026-12-22](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/windows-amd64.txt), Microsoft Windows 10 Pro 10.0.19045, as a normal user: 36 passed; ✅ [a dev build of 2026-12-22](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/windows-amd64.root.txt), Microsoft Windows 10 Pro 10.0.19045, as an administrator: 36 passed | Run for v4.4.0 and v4.5.0, before results were committed, on Windows 10 (22H2), as a normal user and as an administrator: all 34 checks of its [platform test](#testers-wanted) passed every time. Stopping a run with `Ctrl+C` has not been tried. |
| FreeBSD on amd64 | `shint.freebsd.amd64` | ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/freebsd-amd64.txt), FreeBSD 14.4-RELEASE-p13, as a normal user: 35 passed, 1 skipped; ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/freebsd-amd64.root.txt), FreeBSD 14.4-RELEASE-p13, as root: 35 passed, 1 skipped | Run for v4.4.0 and v4.5.0, before results were committed, on FreeBSD 14.4. For v4.5.0, 31 checks passed and one was skipped (`ntp`: pool.ntp.org did not answer from that machine), and root can `ping` ([#112](https://github.com/dmartsapp/shint/issues/112)). For v4.4.0, `ip arp` saw no neighbours, fixed before the release. |
| NetBSD on amd64 | `shint.netbsd.amd64` | ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/netbsd-amd64.txt), NetBSD 11.1, as a normal user: 35 passed, 1 skipped; ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/netbsd-amd64.root.txt), NetBSD 11.1, as root: 36 passed | Run for v4.4.0 and v4.5.0, before results were committed, on NetBSD 11.1: all 32 checks passed both times, and for v4.5.0 root can `ping` ([#112](https://github.com/dmartsapp/shint/issues/112)). `ip route` and `ip arp` (IPv4 and IPv6 neighbours) matched `netstat -rn`, `arp -an` and `ndp -an`. |
| OpenBSD on amd64 | `shint.openbsd.amd64` | ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/openbsd-amd64.txt), OpenBSD 8.0, as a normal user: 36 passed; ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/openbsd-amd64.root.txt), OpenBSD 8.0, as root: 36 passed | Run for v4.4.0 and v4.5.0, before results were committed, on OpenBSD 8.0: all 32 checks passed both times, and for v4.5.0 root can `ping` ([#112](https://github.com/dmartsapp/shint/issues/112)). For v4.4.0 the platform test itself had to be fixed first (OpenBSD's shell could not parse it), and `ip route` had to leave out the subnet's broadcast entry (fixed); `ip arp` matched `arp -an`. |
| Solaris 11.4 on amd64 | `shint.solaris.amd64` | ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/solaris-amd64.txt), SunOS 5.11, 11.4.90.212.0, as a normal user: 33 passed; ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/solaris-amd64.root.txt), SunOS 5.11, 11.4.90.212.0, as root: 33 passed | Run for v4.4.0 and v4.5.0, before results were committed, on Solaris 11.4: all 31 checks passed both times, and for v4.5.0 root can `ping` ([#112](https://github.com/dmartsapp/shint/issues/112)). The platform test uses the POSIX tools in `/usr/xpg4/bin` (Solaris's own `grep` has no `-E`); `--interface net0` includes the addresses on `net0:1` and its other logical interfaces (fixed for v4.4.0); `ip route` and `ip arp` say they are not supported yet. |
| illumos on amd64 | `shint.illumos.amd64` | ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/illumos-amd64.txt), SunOS 5.11, omnios-r151060-2e15464a57b, as a normal user: 33 passed; ✅ [a dev build of 2026-12-21](https://github.com/dmartsapp/shint/blob/main/test/platforms/results/illumos-amd64.root.txt), SunOS 5.11, omnios-r151060-2e15464a57b, as root: 33 passed | Run on OmniOS r151060 since v4.6.0, as a normal user and as root, and profiled from v4.2.1 on ([Performance](tech-performance.md)). The platform test uses the POSIX tools in `/usr/xpg4/bin`, as on Solaris; `ip route` and `ip arp` say they are not supported yet. |
| FreeBSD, NetBSD, OpenBSD and Windows on arm64, Android, AIX | `shint.freebsd.arm64`, `shint.netbsd.arm64`, `shint.openbsd.arm64`, `shint.windows.arm64.exe`, `shint.android.arm64`, `shint.aix.ppc64` | **No run committed.** | Never run by the project. |
<!-- end generated: tested -->

So on everything below the first two rows, **you are the testing**. If shint misbehaves there, an issue with what you ran and what it printed is the only way anyone finds out.

### Testers wanted

Windows, the BSDs, Solaris, illumos, Android and AIX need people who use them. You do not need to know Go: every release binary has a test script of its own in [`test/platforms/`](https://github.com/dmartsapp/shint/tree/main/test/platforms) - a shell script, or PowerShell for Windows. It runs about 30 checks in a minute: it starts shint's own listeners on `127.0.0.1` and checks them, reads the machine's interfaces, routes and sockets, and, when example.com answers, tries a few checks over the internet. It changes nothing and needs no root. It knows what your platform should do, so `ss` saying "not supported yet" on FreeBSD counts as a pass.

Download your platform's binary and its script, from the same release. On FreeBSD, for example (`fetch` or `wget` work too):

```bash
curl -LO https://github.com/dmartsapp/shint/releases/download/v{{version}}/shint.freebsd.amd64
curl -LO https://raw.githubusercontent.com/dmartsapp/shint/v{{version}}/test/platforms/freebsd-amd64.sh
chmod +x shint.freebsd.amd64
sh freebsd-amd64.sh ./shint.freebsd.amd64
```

On Windows, in PowerShell:

```powershell
Invoke-WebRequest -OutFile shint.windows.amd64.exe https://github.com/dmartsapp/shint/releases/download/v{{version}}/shint.windows.amd64.exe
Invoke-WebRequest -OutFile windows-amd64.ps1 https://raw.githubusercontent.com/dmartsapp/shint/v{{version}}/test/platforms/windows-amd64.ps1
powershell -ExecutionPolicy Bypass -File .\windows-amd64.ps1 .\shint.windows.amd64.exe
```

The script writes `results/freebsd-amd64.txt` (`results\windows-amd64.txt`), or `freebsd-amd64.root.txt` when you run it as root (an administrator on Windows) - worth a second run on the BSDs and Solaris, where only root can `ping`: which release you tested and the binary's SHA-256, the system and its version, how many checks passed, and the error lines of any that failed - never the machine's name or its addresses. [Open an issue](https://github.com/dmartsapp/shint/issues/new) and attach it: a check that fails on your system is exactly what we need to know. Results that come in are kept in [`test/platforms/results/`](https://github.com/dmartsapp/shint/tree/main/test/platforms/results), one file per platform, and each one is checked against the SHA-256 published with its release.

If you have Go and Python, `make check` runs the whole test suite, which tells us far more.

### Machines and hardware wanted

Some systems and hardware cannot be run at home: AIX on IBM Power, Solaris and illumos, the other CPUs in the table above, Fibre Channel HBAs and SAN storage, SAS with two paths and NVMe over FC or RDMA, which `multipath` waits for (v4.7.0 reads iSCSI and NVMe over TCP), and NICs and a switch with LACP for bonds. You can help without writing code. Lend a machine (an ordinary user account is enough, since shint never asks for root), lend or give hardware, or fund it with [GitHub Sponsors](https://github.com/sponsors/dmartsapp) or [PayPal](https://www.paypal.com/paypalme/farhanssiddique); the money goes to test hardware and machine time. Test results are published only after you have seen them, with host names, addresses, WWNs and serial numbers taken out. The same goes for [go-net](https://github.com/dmartsapp/go-net), the library shint is built on. Details in the wiki's [Help wanted](https://github.com/dmartsapp/shint/wiki/Help-wanted); write to farhansabbir@dmarts.app, and never post access details in an issue or a discussion.

## Commands that differ by platform

- **`ss` works on Linux, Windows, FreeBSD, NetBSD and OpenBSD.** On macOS, Solaris and illumos shint does not offer it yet - typed anyway, it says so in one line and exits `2`; macOS ([#152](https://github.com/dmartsapp/shint/issues/152)), Solaris 11 ([#113](https://github.com/dmartsapp/shint/issues/113)) and illumos ([#114](https://github.com/dmartsapp/shint/issues/114)) are planned for v4.7.0. **The AIX binary has no `ss` at all.** AIX has no way to list its sockets, with the process holding each, without root. Its own tools read kernel memory as root, and shint never asks for root. So the command is left out of that binary rather than shipped as one that can never work. See [ss](ss.md#platforms).
- **`ip route` and `ip arp` work on Linux, macOS, the BSDs and Windows.** On Solaris, illumos and AIX shint does not offer them yet - typed anyway, they say so in one line and exit `2`; `ip` itself works everywhere. On Windows they, and `ss`, first ran for v4.4.0 (Windows 10, as a normal user).
- **`ping` needs an unprivileged ICMP socket, which few systems have.** macOS and Windows have one (on Windows a raw ICMP socket, which a normal user may open there). Linux allows it only to the groups in `net.ipv4.ping_group_range`: most desktop distributions allow everyone, a hardened server may not (see [troubleshooting](troubleshooting.md)). **FreeBSD, NetBSD, OpenBSD, DragonFly, Solaris, illumos and AIX have none, so there only root can `ping`**, through a raw socket as their own `ping` does ([#112](https://github.com/dmartsapp/shint/issues/112)). From v4.7.0 shint offers `ping` only to a process that can open the socket: a normal user there does not see it, and typed anyway it says it needs root, exit `2` ([What shint offers](usage.md#what-shint-offers)).
- **`disk` uses direct I/O everywhere but OpenBSD**, which has none for files: there directory runs are buffered (a raw device such as `/dev/rsd0c` is still read directly), with an `fsync` after every write and a `WARN` saying reads may come from memory. Reading a raw device takes whatever the system asks of any program - usually root - and shint never asks for it. See [disk](disk.md#direct-i-o-per-system).
- **`listen --bind ::` accepting IPv4 too** has been verified on macOS and Linux only.
- **Some systems get no binary at all**, because Go, which shint is written in, does not build for them: HP-UX, Solaris on SPARC, and AIX on anything but IBM POWER.

## What shint does not do

These are choices, not gaps waiting to be filled. Each one keeps shint simple, safe to run anywhere, and free of root.

- **It is for networks you run.** A sweep of public addresses warns before it starts and is paced by `--delay` (1 s per probe by default), so a public `/24` takes minutes, not seconds. Set `--delay` for your own networks. See [Responsible use](security.md#responsible-use).
- **It never asks for root.** So there is nothing that needs raw packets: no SYN or UDP port scans, no OS or version detection, no packet capture, and no traceroute ([#67](https://github.com/dmartsapp/shint/issues/67) explores whether one can be done without privileges). Your platform and your privileges can open up more than everyone gets; from v4.7.0 shint shows only the commands and switches that work on your system, for you ([#151](https://github.com/dmartsapp/shint/issues/151), see [Never root](tech-design.md#never-root)).
- **`nmap` is a TCP connect scan.** Each open port's `service=` is the service usually found on that port number. It is a guess: nothing is read from the port.
- **TCP and UDP cannot tell "nothing there" from "a firewall dropped it".** A port that does not answer, and a UDP probe with no reply (`open|filtered`), mean exactly that and no more.
- **`web` never uses a proxy.** `HTTP_PROXY` and friends are ignored, on purpose: it measures the path from this machine to the server, not to a proxy.
- **It changes nothing.** No command adds an address, closes a socket, stops a process or alters a setting. `disk` writes only its own files, in a directory of its own inside the one you name, and removes them; it only reads a raw device.
- **`speed` needs shint at both ends.** It talks to `shint listen speed` only - not to an iperf3 server, and there is no public server: it measures the path between two machines you run shint on, not your internet connection. See [speed](speed.md).
- **No banner grabbing, no iSCSI checks.** Both were planned and dropped; the reasons are on the [design page](tech-design.md#what-shint-does-not-do-and-why).

## Bugs still open

The open issues labelled `bug` when this page was last written - each release writes it again. The [issue tracker](https://github.com/dmartsapp/shint/issues?q=is%3Aissue+is%3Aopen+label%3Abug) always has the current list.

<!-- generated: bugs - make readme writes this from the open issues labelled bug -->
- [#141](https://github.com/dmartsapp/shint/issues/141): udp and dns on Windows: a closed UDP port reads as open|filtered
- [#153](https://github.com/dmartsapp/shint/issues/153): ping: without an ICMP socket, it waits --delay between requests before saying so
- [#155](https://github.com/dmartsapp/shint/issues/155): make check leaves temp folders behind
- [#159](https://github.com/dmartsapp/shint/issues/159): web: take go-net web v0.3.2 - BytesSent could read 0 for a request that was sent
<!-- end generated: bugs -->

## Quirks kept on purpose

A few things in the JSON output are odd, and stay that way so that scripts written against them keep working: `timeout_ms` holds seconds, and `ping`'s `from_port`/`to_port` hold `7` and mean nothing. They are listed in [Output](output.md#inputparams).
