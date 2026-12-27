---
title: Architecture
lead: How shint is put together - the layers, the life of a command, the dependencies and the concurrency model.
description: Technical overview of shint - repository layout, layers, request lifecycle, dependencies and concurrency.
section: Technical
order: 1
nav: Architecture
---

## Goals

The design follows from a few goals, and most decisions in the code can be traced back to one of them:

- **One static binary.** No runtime, no config files, no helper programs. Everything is built with `CGO_ENABLED=0`, so a release is a single file per platform.
- **One way of working.** Every command takes a target, shares the same flags, prints the same line grammar and offers the same JSON skeleton.
- **Testable without a network.** Every check can be pointed at a listener the tests start themselves (`127.0.0.1` or `::1`); the `listen` commands exist partly for this reason.
- **No privileges.** Nothing requires root: ICMP uses unprivileged sockets, and there is no raw-socket scanning.
- **Honest measurement.** Timeouts bound the operation they are named for, and byte counts are taken on the wire. See [Design notes](tech-design.md).

## Repository layout

```plain
shint/
├── main.go                 Version, handed to cmd.Execute: the module's only root Go file
├── cmd/                    command line: cobra commands, flags, validation, exit status
│   ├── root.go             the commands, the shared flags, the exit status
│   ├── ss.go               the ss command, built for every platform but AIX
│   └── root_test.go        end-to-end tests: real exit statuses via the test binary
├── lib/
│   ├── lib.go              shared helpers: DNS, dialing, validation, statistics
│   ├── source.go           --interface: the address the checks send from
│   ├── output.go           JSON output types and the text log format
│   ├── tlsconf/            the TLS client configuration web and tls share
│   ├── clock/              a fine clock for short times (the performance counter on Windows)
│   ├── internal/testutil/  what the tests share
│   └── handlers/           a package per command (telnet/, web/, ip/, ss/, ...), with per-platform
│                           files (_linux, _windows, ...), and internal/ (pace, term, wire)
├── test/
│   ├── battery/            the black-box battery (make test-battery)
│   ├── live/               the live-internet smoke test (make test-live)
│   └── platforms/          a test script per release binary, and each one's results (make platform-tests)
├── docs/                   this documentation site: Markdown in src/, the built pages, assets/, build.py
├── releases/               each release's record (its working page, moved there on release day)
├── .profiling/             each release's performance profile (make profile)
├── .github/workflows/      the CI/CD workflows: Release (everything a tag starts) and Check
├── .github/scripts/        release, reconcile, notification and check scripts, and their tests
├── Makefile                cross-compilation for every platform, and every check (make check)
├── Dockerfile              multi-arch container image
├── CHANGELOG.md            release history
├── ROADMAP.md              every milestone and release
├── LIMITATIONS.md          what shint does not do, and which builds have been run
├── SECURITY.md             the security policy
├── branch_readme.md        the release branch's working page (only on release/vX.Y.Z)
├── index.html              the site's front door: sends visitors to docs/
└── readme.md               the short introduction
```

The full, file-by-file description is in the [Source reference](tech-source.md).

## Layers

:::html
<div class="diagram">
<svg viewBox="0 0 660 372" role="img" aria-label="shint architecture: command line, handlers, shared library, Go standard library">
  <defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z"/></marker></defs>
  <rect class="box accent" x="110" y="14" width="440" height="62" rx="10"/>
  <text class="h" x="330" y="41" text-anchor="middle">cmd - the command line</text>
  <text class="sub" x="330" y="61" text-anchor="middle">cobra commands · flags · validation · exit status</text>
  <path class="arrow" d="M330 76V108"/>
  <rect class="box" x="110" y="108" width="300" height="70" rx="10"/>
  <text class="h" x="260" y="135" text-anchor="middle">lib/handlers - a package per command</text>
  <text class="sub" x="260" y="155" text-anchor="middle">telnet · icmp · web · tls · nmap · udp · ntp · wol · rdns · dns · cidr · ip · ss · listen</text>
  <text class="sub" x="260" y="170" text-anchor="middle">concurrency, output (text or JSON), result</text>
  <rect class="box" x="440" y="108" width="110" height="70" rx="10"/>
  <text class="h" x="495" y="135" text-anchor="middle">go-net/ping</text>
  <text class="sub" x="495" y="155" text-anchor="middle">ICMP echo</text>
  <path class="arrow" d="M410 143H440"/>
  <path class="arrow" d="M260 178V210"/>
  <rect class="box" x="110" y="210" width="300" height="64" rx="10"/>
  <text class="h" x="260" y="236" text-anchor="middle">lib - shared building blocks</text>
  <text class="sub" x="260" y="256" text-anchor="middle">DNS · dialing · validation · log lines · JSON types</text>
  <path class="arrow" d="M260 274V306"/>
  <rect class="box" x="110" y="306" width="440" height="52" rx="10"/>
  <text class="h" x="330" y="330" text-anchor="middle">Go standard library</text>
  <text class="sub" x="330" y="347" text-anchor="middle">net · net/http · crypto/tls · context → the operating system's network stack</text>
</svg>
</div>
:::

- **`cmd`** owns everything about *invoking* shint: it defines the commands and flags, validates arguments, and turns a handler's result into the process exit status. It contains no networking.
- **`lib/handlers`** owns everything about *running* a check: the concurrency, the timing, the choice between text and JSON output, and the decision of whether every check passed. Each handler takes plain values (not cobra types), which is what makes it directly testable.
- **`lib`** holds the pieces shared by more than one handler: name resolution, the single-port dial, argument validators, the statistics helpers, and the output types and log formatting that keep every command consistent.

The dependency direction is strictly downward: `main` → `cmd` → `handlers` → `lib`. The root's `main.go` only holds `Version` and calls `cmd.Execute`.

## Life of a command

Following `shint telnet example.com 443 --count 2`:

1. `main()` hands `Version` to `cmd.Execute`, which adds the commands to the root command and runs cobra. cobra parses the arguments into the package-level flag variables and calls `telnetCmd.Run`.
2. `Run` validates the port and the numeric flags. A bad value calls `usage(...)`, which prints to stderr and records exit status `2`; nothing else runs.
3. `Run` calls `telnet.Run` (`lib/handlers/telnet`), which resolves the name with `lib.ResolveName` (both A and AAAA records), bounded by `--timeout`.
4. For each iteration and each address it waits `--delay`, then starts a goroutine that calls `lib.IsPortUp` - a `net.Dialer` with the per-attempt timeout - and records the result under a mutex.
5. Once every goroutine is done, the handler prints the statistics block (text) or marshals the JSON document, and returns `true` only if every attempt succeeded.
6. `Run` passes that to `finish(ok)`, which records exit status `1` if it was `false`; `main` then exits with the recorded status.

The other commands follow the same six steps; only step 4 differs.

## Dependencies

| Module | Version | Used for |
|---|---|---|
| Go | {{go}} (`go.mod`) | The toolchain, and the whole networking stack (`net`, `net/http`, `crypto/tls`) - so a Go patch release is often a security fix for shint itself; see [Moving to a new Go release](tech-ci.md#moving-to-a-new-go-release) |
| `github.com/spf13/cobra` | v1.10.2 | Commands, flags, help, shell completion |
| `github.com/dmartsapp/go-net/ping` | v0.3.2 | ICMP echo over IPv4 and IPv6: unprivileged where the system allows, a raw socket for root elsewhere (`ping`) |
| `github.com/dmartsapp/go-net/telnet` | v0.3.1 | TCP connection checks and their pacing (`telnet`, `nmap`'s port checks) |
| `github.com/dmartsapp/go-net/udp` | v0.3.1 | UDP probes and their pacing (`udp`) |
| `github.com/dmartsapp/go-net/web` | v0.3.1 | HTTP/1.1 requests with per-hop timings, never through a proxy (`web`) |
| `github.com/dmartsapp/go-net/dns` | v0.3.2 | DNS questions to a server (`dns`), reverse lookups (`rdns`), the system's servers |
| `github.com/dmartsapp/go-net/route` | v0.3.2 | The routing table, and which way traffic to an address goes (`ip route`) |
| `github.com/dmartsapp/go-net/neigh` | v0.3.2 | The neighbour table, ARP and NDP (`ip arp`) |
| `github.com/dmartsapp/go-net/iface` | v0.3.4 | Finding the interface `--interface` names, and its addresses |
| `github.com/dmartsapp/go-net/speed` | v0.3.1 | Throughput tests, TCP and UDP, client and listener, with shint's own small protocol (`speed`, `listen speed`) |
| `github.com/dmartsapp/go-net/netlink` | indirect | Linux's netlink, under `neigh` and `iface` |
| `github.com/spf13/pflag`, `mousetrap` | indirect | cobra's flag parsing and Windows support |
| `golang.org/x/net` | v0.65.0 | DNS messages (`dns/dnsmessage`) for `dns` and the authoritative-servers lookup; go-net uses it too |
| `golang.org/x/sys` | v0.51.0 | System calls the standard library lacks: direct I/O, free space and filesystem names (`disk`), the BSDs' and Windows' socket tables (`ss`), the Windows performance counter (`lib/clock`); go-net and x/net use it too |

The go-net modules are this project's own network library, built on the standard library; everything else - name lookups, TLS, NTP, JSON, signal handling - is the standard library itself. There is no HTTP framework, no logging library and no configuration library.

## Concurrency model

| Command | How the work is spread |
|---|---|
| `tls`, `ntp`, `rdns`, `dns`, `wol` | Attempts run one after another in the command's own loop, paced by `pace.Gap`: the first at once, then `--delay` from the end of one attempt to the start of the next, as go-net does for `telnet`, `web` and `udp` with any delay but 0: they are quick request/response (or send-only) exchanges, and measuring a clock offset is best done without other traffic of our own in the way. |
| `cidr`, `ip`, `ss` | Nothing to spread: pure computation, or one read of the interface table or the socket tables. |
| `telnet`, `web`, `udp` | go-net's `Checker.Run` / `Prober.Run`, paced by `pace.Of` (#86): with `--delay 0` the attempts overlap, at most 500 at once (`pace.MaxInFlight`; fewer under a low descriptor limit), so `--count 3000 --delay 0` waits its turn instead of opening 3000 sockets; with any other delay, or `--throttle`, one at a time (`FromEnd`). Each result comes back through `OnResult` on the caller's goroutine, so no locking is needed. |
| `ping` | go-net's `Pinger.Run` sends a round to every address each `--delay`, on one ICMP socket per family, and calls `OnReply` as each request finishes; shint prints the line there, on the caller's goroutine, so no locking is needed. |
| `nmap` | A launcher loop starts one goroutine per port, but a channel used as a semaphore keeps at most **500** in flight (fewer where the process may open fewer files: half of its descriptor limit, `lib.InFlightLimit`). A separate goroutine prints progress from a ticker. |
| `listen tcp` | An accept loop starts one goroutine per connection. |
| `listen udp` | A single read loop. |
| `listen http` | Go's `net/http` server; each connection is wrapped so its bytes can be counted and reported when it closes. |
| `disk` | One goroutine per job (`--jobs`) per target, all targets in a phase at once; each keeps its own latency histogram, merged when the phase ends. A ticker prints progress. |
| `speed`, `listen speed` | go-net's `speed` module: a goroutine per stream and direction, paced by its own pacer; the listener runs one test at a time. |

Cancellation is by `context`. `nmap`, `telnet`, `web`, `tls`, `udp`, `ntp`, `rdns`, `wol`, `disk`, `speed` and the listeners cancel on `Ctrl+C` (`SIGINT`/`SIGTERM`); no command imposes a run-wide deadline, because `--timeout` bounds single operations only. A cancelled repeating check stops launching attempts, interrupts its `--delay` pause and any attempt in flight (which is dropped, not counted as a failure), then ends as usual - statistics, `done` line, complete JSON - with an `interrupted` line and exit status `1` (`lib/handlers/internal/pace`). A second `Ctrl+C` is not caught: `interruptContext` removes the handler after the first.

## Cross-cutting concerns

| Concern | Where it lives |
|---|---|
| Text vs JSON output | Each handler checks its `jsonoutput` flag; both modes are produced from the same measurements. |
| Log grammar | `lib.LogWithTimestamp`, `lib.Fields`, `lib.LogStats` in `lib/output.go`. |
| JSON schema | The structs in `lib/output.go`; field tags are the contract. |
| Dual-stack | `lib.NetworkType = "ip"` makes every lookup return A and AAAA records; handlers test each address separately. |
| Byte counting | `lib/handlers/internal/wire`, shared by `web` and `listen http`. |
| Timing short intervals | `lib/clock`: Go's clock on Windows moves only every 0.5 to 15.6 ms, so lookups, handshakes and disk I/Os are timed with the performance counter there (go-net's modules do the same inside). |
| Exit status | `exitCode`, `usage()` and `finish()` in `cmd/root.go`; handlers only report success or failure. |

## Where to change what

| To change... | Look in |
|---|---|
| A flag, a default, a help text | `cmd/root.go` (`disk`, `speed`, `ss`: their own files in `cmd/`) |
| What a command does | its package in `lib/handlers/<command>/` |
| A log line's wording | the handler that prints it (and its test) |
| A JSON field | `lib/output.go` (and update [Output formats](output.md)) |
| How addresses are resolved or dialed | `lib/lib.go` |
| The release build | `.github/workflows/release.yaml`, `Makefile`, `Dockerfile` |
