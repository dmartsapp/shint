---
title: Performance
lead: How fast and how lean every shint release is, measured the same way each time, on the machine that measured it.
description: shint's performance history - wall time, CPU time and peak memory of every command scenario, the binary's size and the tests' times, release by release and machine by machine.
section: Technical
order: 8
nav: Performance
---

Every release is [profiled](tech-testing.md#profiling) before it is published, and the run is committed with it in `.profiling/`. This page draws that history. Pick a **machine** - timings only compare between runs on the same one - a **metric**, and two **builds** to compare; every scenario is charted below over all the builds that machine has measured. It opens on the Linux machine, an arm64 one that measures every release from v4.0.0 on.

:::performance
:::

## Reading it

- **Medians, with the spread.** Each scenario runs several times after an unmeasured warm-up; the line is the median, the band the fastest to the slowest run. A change smaller than the runs' own spread is marked `~` in the comparison: it is noise, not a result.
- **telnet and udp on the arm64 machine** take either about 2-3 ms or 15-35 ms from one run to the next, on every release alike, so their median jumps between releases; the wide band shows it. It is that machine - a virtual one, on Apple silicon - not shint: it stayed with nothing else running there, and the other machines show nothing like it.
- **The FreeBSD, NetBSD and OpenBSD machines** are small virtual ones (one core, 1 GiB) on the same host. Each measured every release from v4.0.0 to v4.5.2 in one interleaved run, on 2026-12-21, and v4.6.0's test build later that day. Where v4.6.0 looks slower there than v4.5.2 (dns and nmap on NetBSD, startup on OpenBSD), it is that second run: measured head to head with v4.5.2 (`make profile AB="..."`), every scenario was within the runs' own spread on all three.
- **nmap on the BSDs, Solaris and illumos** takes about 1 second up to v4.0.2 and about 4 seconds from v4.0.3 on. These systems limit how many resets they send for closed ports each second, so most of the 2000 ports wait out the one-second timeout. Up to v4.0.2, `--timeout` also cut the whole scan short after one second, which is why it looks faster: it scanned less. Linux sends every reset, so the scan takes about 70 ms there.
- **ping on the BSDs, Solaris and illumos fails**: a normal user gets no ICMP socket there, so the time is how long shint takes to say so. v4.5.0 to v4.5.2 took about 10 ms per request (95-190 ms for the 10), because the ping library waited its 10 ms flood interval between rounds even when every request of the round had ended at once. v4.6.0 says so at once again, in 4-20 ms. Up to v4.0.2 a failed check still exited `0`, so those releases' runs do not show the failure ([#153](https://github.com/dmartsapp/shint/issues/153)).
- **telnet on FreeBSD** has a few runs marked failed, in v4.6.0's and, when measured head to head, in v4.5.2's as well. FreeBSD queues at most 128 connections waiting to be accepted, and the measuring echo server, one Python process on one core, does not accept 100 at once fast enough. FreeBSD resets the rest (its `netstat -s` counts them as listen queue overflows). A failed run ends sooner, so its time is not comparable.
- **illumos** is an OmniOS r151060 virtual machine (one core, 2 GiB) on the same host, measured the same way on 2026-12-21, from v4.2.1, the first release with an illumos binary. Its telnet runs take either about 15 or about 30 ms, on every release alike, so their median jumps between releases. illumos does not report a process's peak memory, so it has none.
- **Solaris** is a Solaris 11.4.90 virtual machine (one core, 4 GiB) on the same host, measured the same way on 2026-12-21, from v4.0.0; the profiler needs Python 3.7 or later, which Solaris has from 11.4.90 on. The machine's clock ran about 18 hours fast, so the runs' times were corrected when they were filed. From v4.2.0 its 300 MB download (web-300mb) takes about 2.65 s instead of 2.25 s, and its telnet runs take either about 95 or about 145 ms, on every release alike.
- **What is measured** is shint's own process, from the operating system's accounting of it: from start to exit (wall time), the processor time it used (user plus system), and its peak memory. The operating system's own counters measure other things, at other points, and are not used.
- **Backfill** points (hollow) are releases published before profiling existed, measured later from their published binaries: the scenarios and the binary's size only.
- **Machines** are identified by a hash of their hardware's identifier, never by name. A machine's description - model, processor, cores, memory, system, Go - is what it reported in its latest run.

## The same from the command line

```bash
make profile HISTORY=1                       # this machine: every scenario across its builds, with a trend
make profile HISTORY=1 METRIC=rss LAST=6     # peak memory, the last six builds
make profile MACHINES=1                      # every machine that has measured something
make profile COMPARE="v4.2.2 v4.2.3"         # two builds, on the same machine when both have run on it
make profile AB="v4.2.3 HEAD"                # two builds head to head, now, interleaved - the one to trust
```

Runs from different days carry the machine's drift between them - see [interleaved, because a machine drifts](tech-testing.md#profiling). To judge a change, measure both builds together with `make profile AB="..."`.

A new run shows up here once it is committed and the site is rebuilt (`python3 docs/build.py`) - which `make release` does for every release.
