# Profiling history

How fast and how lean each shint release is, measured the same way every time, so the history shows what improved and where to look next. Written by `make profile` (`test/profile/profile.py`); how it works: [Profiling](https://shint.dmarts.app/docs/tech-testing.html#profiling).

```
.profiling/
  vX.Y.Z/<UTC time>/        one run: make release profiles every release and commits the run with it
    summary.json            the machine, the scenarios, binary sizes, test and battery times
    test-cpu-*.pprof        CPU and memory profiles of the lib and lib/handlers tests,
    test-mem-*.pprof        each with a .top.txt: the functions that took the most
    cmd-cpu-*.pprof         the binary's own profile in each scenario (from the `profiling`
    cmd-mem-*.pprof         build tag's hook, in releases that have it), also with .top.txt
  dev/                      your own runs (make profile without TAG); git ignores them

A run made on another platform - FreeBSD, NetBSD, OpenBSD, Solaris, Windows: `profile.py --binary`
on a test build - is filed under its release with `make profile-import RUN=<run folder> TAG=vX.Y.Z`,
which refuses unless the code it measured is this tree's; its summary.json says so (`imported`).
```

- **`kind`** in `summary.json`: `release` (made by `make release` on the release's own tree), or `backfill` (a release published before profiling existed, measured later from its published binary: scenarios and sizes only).
- **The machine** comes first in every run. Timings compare only between runs with the same `machine.id` (a hash of the hardware's identifier, not its name), and best on the same power source.
- **What is measured** is shint's own processes, from the operating system's accounting of each one: wall time, CPU time and peak memory. The operating system's own disk and network counters measure other things, and are not used.

```bash
make profile-history                       # this machine: every scenario across its builds, with a trend
make profile-machines                      # every machine that has measured something
make profile-compare A=v4.2.3 B=v4.3.0     # two builds, on the same machine
make profile-ab A=v4.2.3 B=HEAD            # head to head, now, interleaved - the fairest comparison
go tool pprof -http=: .profiling/v4.3.0/<time>/cmd-cpu-web.pprof
```

Drawn as charts on the docs site: [Performance](https://shint.dmarts.app/docs/tech-performance.html).
