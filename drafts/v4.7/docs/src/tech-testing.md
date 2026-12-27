---
title: Testing
lead: How shint is tested, what the tests are built on, and which past bugs each regression test guards.
description: Testing strategy for shint - hermetic tests, helpers, test hooks, end-to-end exit-status tests, the smoke test, and how to run everything.
section: Technical
order: 7
nav: Testing
---

## Approach

- **Hermetic.** Unit and integration tests never leave the machine: each test starts its own listener on `127.0.0.1` or `::1` (port `0`, so the OS picks a free one) and points the code at it. No test needs the internet, DNS, or root - except where noted for ICMP.
- **Real sockets, not mocks.** The tests dial real listeners and run real TLS handshakes with a throw-away certificate authority. A mock would not catch a wrong timeout or a byte-count that is only wrong on the wire.
- **The race detector is on.** Handlers are concurrent; run `go test -race`.
- **Every bug gets a test that fails without the fix.** Each regression test below was checked against the broken behaviour before the fix was kept.

There are 394 top-level Go tests, and 18 [fuzz tests](#fuzz-tests): 310 in the command packages under `lib/handlers/` (and the shared `internal/` packages), 66 in `lib`, `lib/clock` and `lib/tlsconf`, and 18 in the `main` package's tests (one of which, `TestExitStatus`, runs 128 scenarios). Outside `go test`, `make check` also runs the [black-box battery](#the-black-box-battery) (713 cases), the tests of the release tooling - a shell test for the [release guard](tech-ci.md#the-release-guard) and Python tests for the [workflow trigger rule](tech-ci.md#the-workflow-trigger-rule) (43) among them - and the tests of the documentation generator (24).

## Running the tests

**The Makefile is the one place to build and test from.** Every check has a `make` target, and CI and the release checklist use those targets rather than their own copies of the commands:

| Command | What it runs | Needs |
|---|---|---|
| `make check` | Everything below except the live test: the tool check; then side by side `gofmt`, `go vet` (also for Windows, FreeBSD, Solaris and 32-bit Linux on ARM, so every test file compiles on every kind of target), `go test -race ./...`, `golangci-lint` (gosec included, for each of the eight systems shint is built for), Hadolint on the `Dockerfile` (skipped, saying so, where `hadolint` is not installed - Check on main and the release gates run it), `govulncheck`, the documentation tests and check, and the workflow checks; then the black-box battery on its own | the tools below; no network for the tests (`govulncheck` reads the vulnerability database) |
| `make test-live` | The [live smoke test](#the-live-smoke-test) | the internet and unprivileged ICMP |
| `make test-full` | `make check`, then `make test-live` - run this before a release | both |
| `make test` | The Go tests with the race detector, then the [black-box battery](#the-black-box-battery) | Go, python3 |
| `make test-go`, `make test-battery` | Each half of `make test` on its own | as above |
| `make fmt-check`, `vet`, `lint`, `dockerfile-lint`, `vuln`, `docs-check`, `workflows` | One step of `make check` on its own | as above |
| `make attest` | `make check`, then signs a report of it with your SSH key and attaches it to the commit as a git note, so the Check workflow on `main` runs the short subset instead of everything ([the signed local check report](tech-ci.md#the-signed-local-check-report)) | as above, an SSH key listed in `.github/allowed_signers` |
| `make hooks` | Installs the `pre-push` hook: pushing `main` or a release tag with no valid signed report runs `make attest` first | git |
| `make profile` | Runtime stats and profiles of this tree's build, and the machine they ran on ([Profiling](#profiling)); `make release` runs it for every release | Go, python3 |
| `make coverage` | The Go tests' coverage, in total and per package: the [Test coverage](tech-coverage.md) page and the README's coverage badge; `make release` runs it for every release | Go, python3 |
| `make fuzz` | Every [fuzz test](#fuzz-tests) on generated input, `FUZZTIME` each (default `30s`), one after another - `make check` runs them over their seeds only | Go |
| `make check-quick` | What CI runs when that receipt exists: `gofmt`, `go vet` (this OS only), `go test` for the CLI tests and `lib`, the battery's command-line groups A to D, `govulncheck`, the docs check | Go, python3 |

`make check` takes about two minutes on an 8-core laptop: about a minute for the stages side by side, then the battery's 50 s. `.github/scripts/parallel.py` runs the stages, and the workflow checks inside `make workflows`, as many at a time as there are CPUs; each one's output is held and printed whole, in the order the Makefile lists them, so the log reads as if they ran one after another - the [signed report](tech-ci.md#the-signed-local-check-report) is built from it. A failure is named again at the end, with its exit status. `PARALLEL_JOBS=1 make check` runs everything one at a time, as it did until v4.6.0 (about four and a half minutes). The battery runs after the rest, not beside it: its timing cases want the machine to themselves. The first thing it does is check that the tools are installed and prints the install command for any that are not: `golangci-lint` (it must be **v2.15.0**, the version CI pins - a different version is refused), `govulncheck`, `actionlint`, `shellcheck` (actionlint runs it over the workflows' scripts) and `python3`. Hadolint is optional: without it, `make check` skips the `Dockerfile` and says so. A tool that is not on `PATH` can be named: `make check GOLANGCI_LINT=/path/to/golangci-lint`.

For finer control, call `go test` directly:

```bash
go test -race -count=3 ./...                   # shake out flakiness
go test -run TestNmap -v ./lib/handlers/nmap/   # one command's tests, verbosely
```

`go test -race ./cmd` takes about 15 seconds because its tests start the CLI as subprocesses.

## Building blocks

| Helper | Where | What it gives you |
|---|---|---|
| `testutil.CaptureStdout(t, fn)` | `lib/internal/testutil` | Runs `fn` with `os.Stdout` redirected and returns what it printed. The pipe is drained by a goroutine *while* `fn` runs, so a handler that prints more than the pipe buffer cannot deadlock. |
| `testutil.RequireInterrupt`, `testutil.SendInterrupt` | `lib/internal/testutil` (`interrupt_unix.go`, `interrupt_windows.go`) | The Ctrl+C tests for the listeners: `SendInterrupt` delivers SIGINT to the test process itself. Windows has no `syscall.Kill`, so there `requireInterrupt` skips the test - which still compiles. |
| `testutil.FreeTCPPort`, `testutil.FreeUDPPort` | `lib/internal/testutil` | An unused port number, for tests that need to know it in advance. |
| `testutil.NewCA`, `testutil.IssueCert` | `lib/internal/testutil` | A self-signed CA plus server and client certificates written to a temp directory, for mutual-TLS tests. |
| `testutil.EchoListener` (+ IPv6 form), `testutil.WaitForListener` | `lib/internal/testutil` | A TCP listener that accepts and closes; waiting until a listener a test started accepts. |
| `testutil.CancelAfter`, `InterruptedCounts`, `RunWithin` | `lib/internal/testutil` | For the `Ctrl+C` tests each command package has (`<command>_cancel_test.go`): a context cancelled after a moment, the numbers on an `interrupted` line, a run that must end in time. |
| `rawServer` | `lib/handlers/web/wirebytes_test.go` | A bare TCP/TLS responder that knows exactly how many bytes each request occupied, to check `web`'s counts against ground truth. |
| `recordingListener` | `lib/handlers/web/wirebytes_test.go` | Wraps accepted connections in counters so a test can total what a real server read and wrote. |
| `runShint`, `TestMain` | `cmd/root_test.go` | Runs the *real CLI* as a subprocess and returns its exit status, stdout and stderr. |

### Hooks for testing

Two package-level variables exist only so tests can control time and slowness deterministically:

- `probePort` (`nmap.go`) - the single-port check. Tests swap in a slow or scripted probe instead of depending on a genuinely unresponsive host.
- `progressInterval` (`nmap.go`) - how often `nmap` prints progress. Tests shorten it to milliseconds.

### The CLI as a subprocess

`TestMain` checks `SHINT_TEST_RUN_MAIN=1`. When it is set, the test binary calls `Execute` - as `main` does, with the version `v0.0.0-test` - and exits with its status, so `os.Args[0]` *is* shint. `runShint` re-executes the test binary with that variable and a real argument list, and captures the true process exit status and both output streams. There is no build step and no dependence on a `shint` binary on `PATH`. This is how the exit-status rules are tested: what a shell script sees is exactly what is asserted.

## What guards what

| Test | The bug it prevents |
|---|---|
| `TestTelnetHandlerRunLongerThanTimeoutStillSucceeds` | `--timeout` used as a run-wide deadline: later attempts failed instantly with a bogus `i/o timeout`. |
| `TestNmapHandlerCoversWholeRangeEvenWhenItOutlastsPerPortTimeout`, `TestScanContextHasNoDeadline` | The same flaw in `nmap`: scans stopping partway through the range. |
| `TestTelnetHandlerInterrupted...`, `TestWebHandlerInterrupted...`, `TestUDPHandlerInterrupt...`, `TestNTPHandlerInterrupt...`, `TestRDNSHandlerInterrupted`, `TestWOLHandlerInterrupt...`, `TestPause...`, `TestWatchCancel...` | `Ctrl+C` ending a repeating check with nothing to show for it; a request in flight counted as a failure; a long `--delay` making `Ctrl+C` wait; a probe cut off mid-wait reported as `open|filtered`. |
| `TestCtrlCShowsTheSummary` | The same, end to end: a real `SIGINT` to the real CLI - the `interrupted` line, the statistics, the `done` line, exit status `1`. |
| `TestNmapHandlerReportsInterruptedScan` | A cut-short scan presented as complete; aborted dials recorded as "closed". |
| `TestNmapHandlerThrottleDelayIsInterruptible` | `Ctrl+C` having to wait out a random 10-second throttle delay. |
| `TestNmapHandlerReportsProgress`, `...FastScanPrintsNoProgress`, `...JSONHasNoProgressLines` | Progress output: present for slow scans, absent for quick ones, never in JSON. |
| `TestWebAndHTTPListenAgreeOnBytes` | Client and server disagreeing about bytes (0 B to 2 MB, including bodies over `net/http`'s discard limit). |
| `TestWebHandlerBytesIncludeHeaders`, `...CoverEveryRedirectHop`, `...ReusedConnectionCountsPerRequest` | Byte counts that were body-only, last-hop-only, or cumulative across a reused connection. |
| `TestHTTPListenHandlerIgnoresRequestHeaders` | The listener acting on conditional headers or emitting validators. |
| `TestExitStatus` (128 scenarios) | Failed checks or bad usage exiting `0`; the 404-is-a-response, completed-scan and `open|filtered` rules. |
| `TestUsageErrorsGoToStderrOnly` | Usage errors on stdout, or printed twice. |
| `TestFailuresUnderJSONAreStillJSON` | A stray text line in front of the JSON when a check fails. |
| `TestListenExitsZeroWhenDone` | A finished listener exiting non-zero. |
| `TestConfigurePingerAppliesTimeout` | `ping --timeout` being recorded but never applied: every echo request waited a fixed second. |
| `TestValidatePingPayload`, the `ping` cases of `TestExitStatus` | A `--payload` outside 0-1448 silently clamped, and `--timeout 0` accepted, instead of a usage error (exit `2`). |
| `TestIsLostPing` | A lost echo request logged at `OK` level while the run exited `1`. |
| `TestWithPayloadSize`, `TestHandleICMPShowsPayloadSize` | Reply lines without the payload size; `payload_size_bytes` in the JSON being `0`. |
| `TestPreviewBytes...` (4 tests) | Listener and `udp` previews printing raw bytes: binary garbling the terminal, escape sequences acting on it, a line break forging a log line, a character cut in half. |
| `TestFieldsEscapesWhatDoesNotPrint`, `TestEscapeIsIdempotent`, the escaped case of `TestReferenceIDs`, `TestHTTPListenerEscapesTheClientsPath` | A value a server, a client or a certificate chose - an NTP reference code, a certificate's name, a request's path - printed raw in a `key=value` field: an escape sequence acting on the terminal, a line break forging a log line; a value escaped twice. |
| `TestSubnetStats`, `TestSubnetStatsAgreeWithNetParseCIDR`, `TestParseSubnetsRejectsBadInput` | Wrong host counts (`/31`, `/32`), wildcard or last address; a prefix the standard library would read differently; bad input reaching the output. |
| `TestMagicPacketLayout`, `TestWOLHandlerSendsTheMagicPacket` | A magic packet of the wrong size or layout, or one that never reaches the wire. |
| `TestQueryNTPMeasuresTheOffset`, `TestQueryNTPSubtractsTheServersProcessingTime`, `TestParseNTPReplyRefusesWhatIsNotAnAnswer` | A wrong sign or size of the offset, server processing counted as network delay, and untrustworthy replies (spoofed, kiss-o'-death, unsynchronized) accepted as data. |
| `TestRDNSHandler...` | A missing PTR record reported as success, a hung lookup not bounded by `--timeout`, and `names` being `null` instead of `[]`. |
| `TestTimingRecorder...`, `TestWebTiming...` | Timing phases measured from the wrong moment; the TLS handshake missing (the dialer does it itself); a redirect losing its hop; `--timing` changing the redirect policy or appearing in output it was not asked for. |
| `TestFamilyHint`, `TestHostFamilyConflict`, `TestRestrictFamily`, `TestWebDialsOnlyTheRequestedFamily`, `TestFamilyFlagsRestrictWhatIsChecked` | `-4`/`-6` not restricting resolution, ping or the HTTP client's own dialing; a contradiction not being a usage error; a host without IPv6 producing a bare errno instead of a hint. |
| `TestUDPHelpDoesNotPromiseEscapes` | `udp --help` showing `\x00` escapes, which are never interpreted. |

## The black-box battery

`go test` calls the code; the battery runs **the shipped binary** the way a user does and attacks it from the outside. It is 713 cases in `test/battery`, started by `make test-battery` (part of `make test` and `make check`, about a minute) and needing only `python3` and `go`. Everything stays on the machine: the cases talk to servers the battery starts on loopback, and each server misbehaves in one particular way - an HTTP server with a path for a truncated body, a reset mid-body, a stall, a redirect loop, a 2 MB header, a 300 MB download, chunked and gzip and HTTP/1.0 replies, garbage instead of HTTP; TLS servers with a good and a wrong certificate; TCP servers that echo, close at once or say nothing; UDP servers that echo, stay silent or answer with more than a packet's worth; a closed TCP and UDP port.

| Group | What it throws at the tool |
|---|---|
| A, B | the command line: unknown commands and flags, flags before and after arguments, every numeric flag at zero, negative, huge and not-a-number, boolean forms |
| C, D | hosts and ports written every odd way: `127.1`, `0x7f000001`, `::ffff:127.0.0.1`, 300-character names, Unicode, trailing dots, ports 0, 65536, `+80`, `0x50`, Arabic digits |
| E | `telnet`: refused, silent and closing servers, a black-hole address, DNS failure, 100 fast attempts, file-descriptor pressure |
| F | `web`: URL forms, every method, header edge cases including CR/LF injection and 200 headers, hostile servers, TLS and mutual-TLS options, proxy variables |
| G, H, I | `nmap` (single ports, ranges, the whole port range, filtered targets, port lists, several targets, prefix sweeps and the targets it refuses), `udp` (payload sizes, closed and silent ports, big replies), `ping` (payload limits, unreachable, multicast, and a reply that belongs to another ping) |
| J | `listen`: 20 MB uploads, resets, binary data, idle timeouts, 150 concurrent connections, malformed and half-finished HTTP requests |
| K, L | signals and closed pipes (SIGINT, SIGTERM, `| head -1`), and memory use on a 300 MB response |
| M, P | `ip` and `ss`: listing this machine's interfaces and sockets, the filters, and the usage errors (`--ports 22;id`, `--pid 0`). On Linux, `ss` must find the battery's own TCP and UDP servers with their process and descriptor; elsewhere it must say plainly that it is not supported |
| N, O | `dns` against a loopback server that answers, refuses, lies, truncates and goes silent; `tls` against good, bad and mutual-TLS servers |
| U | `disk`: short write, read, mixed and sequential runs in a throw-away directory, two directories at once with their total, `--rate` pacing, `--randombs` sizes, `--smallfiles` create, read and delete (buffered for a size that is not whole 4K blocks), `--keep`, the clean-up, latency percentiles in order, every flag at its limits, and the targets it refuses (a regular file, a missing directory - the other directory still measured - a working set smaller than one block per job) |
| V | `speed` against `listen speed` on loopback: TCP up, down (`--reverse`) and both ways (`--bidir`), four streams (each stream's bytes adding up to the total), UDP up and down with its loss, order and jitter fields (lost = sent - received, the sender's rate within 20% of `--bitrate`), small datagrams, `--interval` with `--omit` (the kept intervals adding up to the total), paced TCP, the listener's `--json` lines; the listener's refusals - too long, too many streams, too fast, and a second test while one runs - on both sides, each with its reason and not counted by `--count`; nothing listening; `Ctrl+C` on the client (the listener carries on); and every usage error |
| Q, R, S, T | `ntp` against loopback servers that answer, run 10 s ahead, send a kiss-o'-death, report themselves unsynchronized or answer the wrong request; `rdns` from the hosts file; `wol`, with the magic packet checked byte for byte by a loopback sink; `cidr` (offline) - and for the first three, that the first attempt starts at once |

Each invocation is judged against rules that hold for every command - no panic, exit status 0, 1 or 2, `--json` prints one valid document, a usage error goes to stderr, exit 1 comes with an `ERROR` line and exit 0 without one, nothing hangs - plus what the case itself expects. Cases that open hundreds of connections, or time something, run after the parallel ones, in lanes: one lane per group (all the `ping` cases share one, as ICMP is one socket table), the lanes side by side - half as many at a time as there are CPUs - and the cases in a lane one at a time. `--lanes 1` runs them all one at a time, as before v4.6.0 (about 110 s instead of 50 s).

**Known issues.** The battery was written by hunting for bugs, so some cases fail because of bugs that are open on the issue tracker. Each is listed in `test/battery/known_issues.py` with its issue number and **must keep failing**: the run is green while the bug exists, and turns red when the case starts to pass, telling you to delete the line. Anything failing that is not listed fails the run. So a fix and its line in the list change in the same commit, and a new bug found by the battery is added to the list with its issue. Details for adding a case are in `test/battery/README.md`.

## Fuzz tests

**Every parser that reads what someone else wrote has a fuzz test**: a Go test, `func FuzzXxx(f *testing.F)`, that runs on input made up by Go's fuzzer, looking for what the hand-written cases did not think of. `go test` - and so `make check` - runs each one over its seeds, like any other test; `make fuzz` (`.github/scripts/fuzz.sh`) runs every one on generated input for `FUZZTIME` (default `30s`). An input that breaks one is saved in the package's `testdata/fuzz/<FuzzName>/`; committed with the fix, it is a seed from then on, so it is tested by every `make check` after.

They check more than "does not panic". Each asserts what its parser promises:

| Fuzz test | Reads | Asserts |
|---|---|---|
| `FuzzParseNTPReply` | An NTP server's 48-byte reply | No panic; the reference code and every error are printable (a stratum-1 server chooses those four bytes); an accepted reply is a synchronized server's: stratum 1-15, version 1-4, a transmit time |
| `FuzzParseProcNet`, `FuzzParseWinTable`, `FuzzParseFreeBSD`, `FuzzParseNetBSD`, `FuzzParseOpenBSD` | The kernel's socket tables (`ss`): `/proc/net` text, Windows' and the BSDs' binary records | No panic and no read past the end, whatever the bytes: a table whose layout moved is refused, not a crash |
| `FuzzEscape`, `FuzzFields`, `FuzzPreview` | Bytes from the network, as printed | The result is one printable line; escaping twice changes nothing; plain text is left as it is |
| `FuzzParseTargets`, `FuzzParseSubnets`, `FuzzParseURL`, `FuzzParseDNSServer` | `nmap` targets, `cidr` prefixes, `web` URLs, `dns @server` | Refusals are printable; what is accepted is what the command needs (a masked prefix, at most a /16 to sweep; an http(s) URL with a host; a host and a valid port, and a zone only when it is an interface here - the fuzzer's first find), and `cidr` can describe any prefix it accepts, `::/0` too |
| `FuzzParsePorts`, `FuzzParseHexPayload`, `FuzzParseMAC` | `--ports`, `udp --hex`, a MAC address | What is accepted reads back the same: ports written by `PortsText`, bytes written as hex, a MAC written as `aa:bb:cc:dd:ee:ff` |
| `FuzzParseByteSize`, `FuzzParseBitrate` | Sizes and rates (`--bs`, `--bitrate`) | An accepted value is in range and never negative - `--bitrate NaN` was accepted, and became 0 (no pacing) on arm64 and a negative rate on amd64 |

## The live smoke test

`make test-live` (which runs `test/live/basic_module_test.sh`) builds the binary and runs one check per command against real hosts (`google.com`, `httpbin.org`, `8.8.8.8`), asserting on exit status *and* an expected string in the output - including that `ping` shows its payload size. It needs the internet and ICMP, so it is not part of `make check` or `go test`; `make test-full` includes it, and it should pass before a release. It counts failures and continues rather than stopping at the first.

## Platform tests

Only two of the 18 release binaries run here: the rest are tested by the people who use those systems (see [Limitations](limitations.md#testers-wanted)). `test/platforms/` gives them a script per binary - `linux-amd64.sh`, `freebsd-arm64.sh`, `windows-amd64.ps1`, ... - and keeps what each one reports.

- **One template, many scripts.** The checks live in `template.sh` (POSIX `sh`, so it runs on dash, ksh, mksh and the BSDs' shells alike) and `template.ps1` (Windows PowerShell 5.1, which every Windows has). `platforms.py generate` (`make platform-tests`) writes each platform's script: the template with the platform's settings on top - its binary's name and what each platform-dependent command should do there. `ss` lists sockets on Linux, Android and Windows, says it is not supported yet elsewhere, and is not in the AIX binary at all; `ip route` and `ip arp` are not supported on AIX, Solaris and illumos; on Linux kernels a `ping` refused for lack of privileges is a skip, not a failure (`net.ipv4.ping_group_range`). The scripts are self-contained, so a tester downloads one file, and are never edited by hand: `make check` fails when one differs from what its template makes, and when the Makefile builds a platform that has no script.
- **The checks.** About 30, in a minute, with nothing needed but the binary: shint's own TCP, UDP and HTTP listeners on `127.0.0.1`, checked with `telnet` (including `--interface`), `nmap -p`, `udp`, `wol` (its magic packet must reach a listener) and `web` (`--json`, `--headers-only`); `ip`, `ip route`, `ip arp`, `ss` (which must find the TCP listener and its process), `cidr`, `dns` and `rdns` from the hosts file, `ping 127.0.0.1`; and, when example.com answers, `dns`, `web`, `tls` and `ntp` over the internet - which also tests that the system's certificates are found. A check depending on the network around the machine, like NTP through a firewall, is a skip when it fails. Every check asserts an exit status and a line of output.
- **The results file.** Each run writes `results/<os>-<arch>.txt`, or `results/<os>-<arch>.root.txt` when run as root (administrator on Windows), so a privileged run - `ping` on the BSDs and Solaris needs one - sits next to the normal one instead of replacing it. Either holds a `key: value` header - `release`, `commit` and `built` from `--version`, `binary_sha256`, `tested_at`, `os` (system and version; never the host name or addresses), `privileges`, `internet`, `passed`, `failed`, `skipped`, `result` - then a `PASS`, `FAIL` or `SKIP` line per check, a failure followed by its exit status and shint's error lines (never a table of sockets or neighbours). A platform nobody has tested has a blank file, `result: untested`. A file a tester sends replaces the platform's file in a commit, on the release branch: `LIMITATIONS.md`'s platform grid and the Limitations page's "Last run" column are [written from these files](tech-release.md#generated-parts-of-the-readme), and `make check` fails until `make readme` has written them.
- **Checking what comes in.** `make check` validates every results file: all the fields, the platform matching the file name, `privileges` matching the file (`root` or `administrator` only in a `.root.txt`), the counts matching the lines, `result` matching the failures. `make platform-summary` lists every platform's release, result, counts and date; with `VERIFY=1` it fetches the SHA-256 that release published for that binary, so a result is known to come from the release's own binary, and fails on a mismatch.

## Profiling

Tests say whether shint is right; profiling says how fast and how lean it is, **release after release**. `make profile` builds this tree's binary with the release flags and records, in `.profiling/`:

- **The machine it ran on**, first: the operating system and its version, the architecture, the CPU model and its cores (performance and efficiency cores on Apple silicon), memory, the hardware model, whether it ran on mains or battery power, the load before and after, the Go and Python versions, and an id. The id is a hash of the machine's own identifier (`IOPlatformUUID` on macOS, `/etc/machine-id` on Linux, `kern.hostuuid` or `hw.uuid` on the BSDs, the host id on Solaris and illumos, the `MachineGuid` on Windows), so runs can be grouped by machine without the public history naming it; set `SHINT_PROFILE_MACHINE` to add a label of your own.
- **Scenarios**: shint run as a user runs it, against the battery's loopback servers - startup, `--help`, 100 `telnet` connects (and with `--json`), 50 small `web` requests, one 300 MB download, 100 `udp` probes, a 2000-port `nmap`, 10 pings, 20 `dns` queries, `cidr`, `ip`, `listen http` serving 300 requests from 8 clients, and `disk` - random 4K writes then reads of 64 MB for a second each, with one job and with eight. For `disk` the wall time is mostly the `--duration` it was given; its CPU time and peak memory are what to watch. Each is run several times after an unmeasured warm-up, and records the process's wall time, CPU time (user and system) and peak memory - median, mean, minimum, maximum and spread.
- **The binary's size** for every release platform, built here with the release flags.
- **The tests' time**: each Go package and the slowest tests (`go test -json`, without the race detector), and the battery's time per group and its slowest cases.
- **Profiles** (`pprof`) of the `lib` and `lib/handlers/<command>` tests' CPU and memory - and, in a tree with the `profiling` build tag's hook, of the binary itself in each scenario. Each profile has a `.top.txt` next to it: the functions that took the most, readable without any tools. For the full picture, `go tool pprof -http=: <profile>`.

```bash
make profile                              # .profiling/dev/<git describe>/<time>/ - yours; git ignores it
make profile PROFILE_ARGS=--quick         # the machine, the scenarios and the binary size only (under a minute)
make profile TAG=v4.4.0                   # .profiling/v4.4.0/<time>/ - what make release runs
make profile-compare A=v4.3.0 B=v4.4.0    # two builds side by side, on the same machine (MACHINE=<id> to pick it)
make profile-history                      # every scenario across this machine's builds, with a trend (METRIC=cpu|rss, LAST=6)
make profile-machines                     # every machine that has measured something, and what it is
make profile-ab A=v4.2.3 B=HEAD           # two builds head to head, now, interleaved on this machine
```

**On the other systems**, `make profile` cannot run: it builds the tree with Go, and its timings come from `wait4`, which Windows lacks. `profile.py --binary` measures a binary as it is - a release's, or a test build - with nothing built: the machine, the scenarios, the binary's size and the battery's times (the battery skips its TLS cases without Go). It needs only Python 3 and this repository's `test/` folder, so it runs on FreeBSD, NetBSD, OpenBSD, Solaris and illumos as on Linux and macOS, and on Windows, which takes each run's CPU time and peak working set from the process's handle (`GetProcessTimes`, `GetProcessMemoryInfo`) and leaves the battery out, since it needs a Unix system. Solaris and illumos keep no peak memory for a process, so theirs shows as n/a.

```bash
python3 test/profile/profile.py --binary ./shint.freebsd.amd64               # .profiling/dev/<its version>/<time>/
python3 test/profile/profile.py --binary ./shint.freebsd.amd64 --tag v4.5.0  # .profiling/v4.5.0/<time>/ - that release's, for its commit
py test\profile\profile.py --binary .\shint.windows.amd64.exe --quick       # Windows (python.org's py launcher)
```

**Filing the run under the release.** A test build's run lands in `.profiling/dev/`, which the Performance page leaves out (dev runs are each person's own). Copy the run's folder back into a clone and file it under the release it measured:

```bash
make profile-import RUN=path/to/2026-12-13T071530Z TAG=v4.6.0   # -> .profiling/v4.6.0/2026-12-13T071530Z/
```

It is refused unless the binary was built from a commit whose code - the Go files, `go.mod` and `go.sum` - is the same as the tree's (a test build names its commit in its version, `4.6.0-test.8c43821`), so a profile is only ever filed under the release it measured. The run keeps where it came from in its `summary.json` (`imported`), and `make release` lists every machine the release was profiled on before it publishes; the working page's To do asks for every platform tested. Then commit it like any other run: the Performance page has that machine too. On Windows, `listen http` makes the firewall ask about shint the first time: the scenario only takes connections from the machine itself, so the answer does not matter.

**Interleaved, because a machine drifts.** Measured one after another, a machine slows down or speeds up over minutes - it warms up, other programs come and go - and the drift lands on whichever build ran later: a first backfill showed v4.2.3 30 to 45% slower than v4.0.6 on the short scenarios, which measured side by side are within 3%. So several builds are measured round by round, each round running every build once in a rotating order, and the drift falls on all of them alike. The backfill works this way, and so does `make profile-ab`, which takes two builds - a release tag (its published binary), `HEAD` (this tree, built) or a binary's path - and measures them head to head, now: the fairest comparison there is, and the one to trust for an optimization. A release's own run is necessarily measured on its own day, so comparing it with the history is a first look, not proof.

**The history, drawn:** the [Performance](tech-performance.md) page charts every scenario over the builds, for one machine at a time, and compares any two builds - with a change smaller than the runs' own spread marked as noise. `make profile-history` and `make profile-compare` print the same from the command line.

**Every release is profiled.** `make release` runs `make profile TAG=vX.Y.Z` on the stamped tree just before the release commit, and the run goes into that commit - a profile cannot be part of the commit it measured, so it measures the tree the commit is made from. It adds about five minutes, and `make release-check` refuses a release commit without it. Releases from v4.0.0 to v4.2.3 were measured after the fact from their published binaries (`profile.py --backfill`): scenarios and sizes only.

Two things to keep in mind when reading the history:

- **Only runs on the same machine are comparable**, and only roughly across operating-system updates or on battery power. `make profile-compare` says so when the machines differ; the binary sizes compare anywhere.
- **shint reports what it measured itself** - its own processes' time and memory, from the operating system's accounting of each one. It does not read the system's performance counters, which measure other things at other points.

**A quiet machine, and its load on record.** Other work competing for the processor makes every scenario slower, and the 1-minute load average also carries the minute before - a build, another program. So a run first waits (up to 90 seconds) for the load to fall to 30% of the cores, and records the load it started at; `make profile-history`, `make profile-compare` and the Performance page show it next to the timings, and a run that started on a busy machine says so. The run ends by waiting (up to 90 seconds) for the connections it closed to leave `TIME_WAIT`, so a check started straight after it - as `make release` does - does not run out of local ports.

## The release guards

The two release runs start only when a release is made, so a mistake in it would first show itself on release day. Three things stand in for that. `bash .github/scripts/test-verify-release.sh` runs the rc run's [guard](tech-ci.md#the-release-guard) in throw-away git repositories against a fake `gh` (no network) and checks: a run started by anything but an rc tag is refused **without** calling GitHub; an unstamped version or changelog is refused; a commit on its line passes, one on another line is refused; a version whose tag exists is refused; an API error refuses; a missing input is an error. The final run's guard has `test_verify_final.py` (the tag on its newest rc, that rc's run past Gate 1, its build record, the newest line), the [tag rules](tech-ci.md#the-tag-rules) `test_tag_rules.py`, the README row `test_readme_row.py`, and the scripts the publish phase runs - `image-tags.sh` (tags on the built digest, checked) - and the image check (`image-binaries.sh`) have tests of the same kind. And a change to the flow itself is rehearsed end to end in a throw-away repository first ([Rehearsing a change to the release flow](tech-release.md#rehearsing-a-change-to-the-release-flow)). The workflow files themselves are checked with [actionlint](https://github.com/rhysd/actionlint), which runs [shellcheck](https://www.shellcheck.net) over every `run:` script - `make tools` requires shellcheck, so a laptop and a runner check the same ([#51](https://github.com/dmartsapp/shint/issues/51)) - and by the [trigger-rule check](tech-ci.md#the-workflow-trigger-rule), which fails if any workflow could be started by anything but an rc run that publishes nothing past Gate 1, a final run, started by the release tag, that cannot publish without [Gate 2](tech-ci.md#the-approval-gates), a read-only check of a pull request into a release line that ends in its approval, or - for the daily vulnerability check alone - its schedule. These, and the tests for the release preflight (`release-check.sh`, in throw-away git repositories), the failure-issue script and the checksum script (`write-checksums.sh`: format, an independent SHA-256, the platform's own `-c` verifier, a tampered file), run as `make workflows`, part of `make check`.

The [Slack notifier](tech-ci.md#slack-notification) has its own tests, `test_notify_slack.py`: the message in every state, the waiting, the posting against a local server, and that no webhook URL is ever committed. They run as part of `make workflows` too.

[`make release`](tech-release.md#making-a-release) has its own tests, `test_release.py`, end to end in throw-away repositories - a bare origin, a clone of it, main's real README, the real `readme-reconcile.py` and `release-check.sh`, and a fake `gh`: `make release-start` (the branch, its page and `ROADMAP.md`'s row on `main` pointing at it, or an `In progress` row when there is none); a whole release (the page moved to `releases/`, the row linking to it, `main` moved only once the release is out); the preflight's refusals (no summary, an empty changelog section, a typed date, an unchecked to-do, an uncommitted change); a branch started before `branch_readme.md`; `main` having moved (merged in) and not merging cleanly (stops, nothing changed); a failing profile and failing checks (the stamping or the release commit undone, and a re-run carrying on); the run waiting at a gate and saying where to approve; an unapproved run, a failed run, a green run that made no tag, a release left as a draft and a release without its files - none of them called released; a re-run following the rc already pushed instead of pushing another; no terminal to confirm on (nothing pushed); a release already published (only checked again); a folded release; a later rc reusing the profile when the Go code is the same, and measuring again when it is not or when asked; a rehearsal that pushes nothing; and `make release VERSION=X.Y.Z` from another branch (switching, taking the branch from origin, catching up with it, keeping local commits, stopping when the two have diverged). With no arguments they run side by side, each test in its own process (`PARALLEL_JOBS=1` runs them one at a time). They run as part of `make workflows` too.

## Lint and vulnerability checks

`golangci-lint` (v2.15.0: the default linters and [gosec](https://github.com/securego/gosec), set in `.golangci.yml`, run once for each system shint is built for - a file built for one system only is linted only when `GOOS` is that system) and `govulncheck` gate every release in CI ([CI/CD workflows](tech-ci.md)). `make lint` and `make vuln` run them locally, as part of `make check`; a push to a release branch runs no CI, so the first run to see a problem there would be the rc's.

## Writing a good test here

- Start a real listener, and use port `0`.
- Keep durations short but assert on *behaviour*, not timing, where you can; where timing is the point (a run outlasting a timeout), make the margin generous.
- Never call `t.Fatal` from inside a `captureStdout` callback - it would leave stdout redirected.
- Add a test that fails without your fix, and confirm it does.
