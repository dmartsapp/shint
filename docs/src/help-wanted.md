---
title: Help wanted
lead: shint and its network library, go-net, are built for every system they ship on, but tested only where the project has machines.
description: shint and its network library, go-net, are built for every system they ship on, but tested only where the project has machines.
section: Project
order: 10
nav: Help wanted
---

shint and its network library, [go-net](https://github.com/dmartsapp/go-net), are built for every system they ship on, but tested only where the project has machines. macOS on Apple silicon and Linux on amd64 run every test with every change, and go-net's tests run on Windows too. Windows, FreeBSD, NetBSD, OpenBSD, Solaris and illumos on amd64 and Linux on arm64 run in virtual machines on my own hardware. For v4.6.0 the BSDs, Solaris, illumos and Linux on arm64 each ran the platform test as a normal user and as root, and were profiled against every v4 release. Some systems and hardware cannot be run at home. If you have them, you can help without writing a line of code.

## What is needed

| What | For | Today |
|---|---|---|
| **AIX** on IBM Power | shint's AIX binary, and the go-net code under it | Built with every release, never run |
| **Solaris 11.4 and illumos** beyond one virtual machine each: Solaris on real hardware, SmartOS, OpenIndiana | shint's binaries; `ss` on Solaris and illumos ([#113](https://github.com/dmartsapp/shint/issues/113), [#114](https://github.com/dmartsapp/shint/issues/114)) | Solaris 11.4.90 and OmniOS r151060 run in virtual machines on amd64 |
| **Other CPUs**: Linux on 32-bit arm and ppc64le; Windows and the BSDs on arm64; macOS on Intel; Android | shint's other binaries | Built with every release, never run (Linux on arm64 runs in a virtual machine on Apple silicon) |
| **Fibre Channel**: HBAs, a switch, storage with LUNs on two paths, a tape drive or changer | `multipath` in go-net, and in shint ([#81](https://github.com/dmartsapp/shint/issues/81)), which waits for it: v4.7.0 reads iSCSI and NVMe over TCP only | Tested on copies of `/sys` only, never on an HBA |
| **SAS** with two paths to the same disks; **NVMe over fabrics** over RDMA or FC | `multipath`, which waits for them too | iSCSI and NVMe over TCP can be simulated in virtual machines; these cannot |
| **NICs and a switch with LACP** (802.3ad), with their transceivers | Bonds and `--detailed` in `ip` ([#150](https://github.com/dmartsapp/shint/issues/150)), go-net's `iface` ([go-net#3](https://github.com/dmartsapp/go-net/issues/3)) | Virtual NICs only |

[Limitations](https://shint.dmarts.app/docs/limitations.html#where-shint-is-tested-and-where-it-is-not) shows which of shint's binaries have been run, and where.

## How you can help

**Lend a machine.** A virtual machine, an LPAR, a zone or a lab machine reachable over SSH, for a few hours or for good.

- An ordinary user account is enough: shint and go-net never ask for root. Root only if you agree to it, for a run as root (on the BSDs and Solaris only root can `ping`) or to set up a test such as a SAN lab.
- It is used to build the projects and run their tests, and for nothing else. Nothing leaves the machine but the test results.
- Results are published only after you have seen them, with host names, addresses, WWNs and serial numbers taken out. Credit by name, or none, as you prefer.
- You can take access back at any time. Nothing depends on it staying.

**Lend or give hardware.** An HBA, a switch, a disk shelf, a tape drive: it joins the project's lab and is used for the tests of each release.

**Run the tests yourself.** No access needed: every shint release binary has a test script of its own, which changes nothing and needs no root. Send its result ([Testers wanted](https://shint.dmarts.app/docs/limitations.html#testers-wanted)).

**Fund it.** [GitHub Sponsors](https://github.com/sponsors/dmartsapp) or [PayPal](https://www.paypal.com/paypalme/farhanssiddique). The money goes to test hardware, and to machine time on systems that cannot run at home, such as AIX on IBM Power.

## How to offer

Write to **farhansabbir@dmarts.app**, or start a discussion in [Ideas](https://github.com/dmartsapp/shint/discussions/categories/ideas) for anything that is not private.

**Never post passwords, keys or addresses in an issue or a discussion**: everything there is public. Access details go by email only.
