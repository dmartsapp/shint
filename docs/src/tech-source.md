---
title: Source reference
lead: Every file in the repository - what it is for, what it contains, and how it connects to the rest.
description: File-by-file reference for the shint repository - Go sources, tests, build files, workflows and documentation.
section: Technical
order: 2
nav: Source reference
---

## Root

| File | Purpose |
|---|---|
| `main.go` | The command line. Defines the cobra commands (`telnet`, `ping`, `web`, `nmap`, `udp`, `ntp`, `wol`, `rdns`, `dns`, `cidr`, `ip`, `listen tcp|udp|http`), every flag, argument validation, the exit-status scheme, and `scanContext`. Holds the `Version` constant; `releaseVersion` reads the release out of whatever was stamped into it, for `userAgent`. |
| `main_ss.go` | The `ss` command and its flags, built for every platform but AIX (`//go:build !aix`). Its `init` adds it to `platformCommands`. See [No `ss` on AIX](tech-design.md#no-ss-on-aix). |
| `main_test.go` | End-to-end tests of the CLI. `TestMain` makes the test binary behave as `shint` when `SHINT_TEST_RUN_MAIN=1`, so tests run it as a subprocess and assert real exit statuses and stdout/stderr. |
| `go.mod`, `go.sum` | The module (`github.com/dmartsapp/shint/v4`), the Go version, and pinned dependencies. The `go` line ({{go}}) is the one place the Go release is chosen: see [Moving to a new Go release](tech-ci.md#moving-to-a-new-go-release). |
| `toolchain_test.go` | Fails when the `Dockerfile`'s builder image is not the Go `go.mod` names, so the container images and the release binaries are built with the same Go. |
| `Makefile` | The one place to build and test from: cross-compilation targets for every release platform, the version-string logic for local builds, and the checks (`make check`, `make test-live`, `make test-full`). |
| `Dockerfile` | The image: a `release` stage that copies a release's Linux binary onto distroless (what releases publish), and a source build - Go build stage, distroless final stage - as the default. |
| `.dockerignore`, `.gitignore` | What stays out of the Docker build context and out of git (`bin/`, `*.json`, `.DS_Store`). |
| `test/battery/` | The black-box battery: the real binary run against loopback servers that misbehave on purpose (`run.py`, its cases by group, `known_issues.py`). Run it with `make test-battery`; `make check` runs it. See [The black-box battery](tech-testing.md#the-black-box-battery). |
| `test/profile/` | `profile.py`, behind `make profile` and its companions: runtime stats and profiles of a build, kept in `.profiling/` as history ([Profiling](tech-testing.md#profiling)); tested by `test_profile.py`. |
| `test/live/basic_module_test.sh` | Live-internet smoke test: builds the binary and runs one check per command against real hosts. Run it with `make test-live`. |
| `test/platforms/` | Platform tests: `template.sh` and `template.ps1`, the script of each release binary that `platforms.py` makes from them (`make platform-tests`; never edited by hand), and `results/`, the latest results from each platform (`make platform-summary`). `test_platforms.py` tests `platforms.py`; `make check` checks the scripts are current and the results add up. See [Platform tests](tech-testing.md#platform-tests). |
| `CHANGELOG.md` | The release history; also rendered as the [Changelog](changelog.md) page. |
| `readme.md` | The short introduction that GitHub shows on the front page: what shint is, why, how to get it, and links to the rest; a release branch's copy is `main`'s (release branches up to v4.2.2 kept a working page of their own here) - see [Releases and tagging](tech-release.md#branches-and-cadence). |
| `ROADMAP.md` | Every milestone and release, one row each, and the next break: its rows are written by `make release-start`, `make release` and `make readme` ([README after a release](tech-release.md#readme-after-a-release)). A section of the README until v4.6.0. |
| `LIMITATIONS.md` | What shint deliberately does not do, what differs by platform, and which builds have been run - that grid written by `make readme` from the platform results. A section of the README until v4.6.0. |
| `SECURITY.md` | The security policy GitHub shows on the Security tab: privacy, supported versions, reporting a vulnerability, dependencies, the daily check, SBOMs and advisories. |
| `LICENSE` | MIT. |
| `index.html`, `.nojekyll` | Make GitHub Pages serve the site under `docs/` as plain static files (see [This documentation](tech-docs.md)). |

### main.go in detail

| Symbol | What it is |
|---|---|
| `Version` | The version string. `"{{version}}"` for a source build; overridden with `-ldflags "-X main.Version=..."` by the Makefile, the release workflow and the Dockerfile (see [Releases and tagging](tech-release.md#how-the-version-string-gets-into-the-binary)). |
| `versionLine()` | What `--version` and `-v` print: `Version`, then the Go toolchain and the platform the binary was built for, in brackets, as `go version` writes them (`runtime.Version()`, `GOOS/GOARCH`), then `projectURL`, the project's page - the same link as in `web`'s User-Agent. |
| flag variables (`iterations`, `timeout`, ...) | Package-level variables bound to flags in `init()`. Shared flags live on the root command as *persistent* flags. |
| `exitOK`, `exitFailure`, `exitUsage`, `exitCode` | The exit-status scheme (0 / 1 / 2) and the value `main` exits with. |
| `usage(msg)` | Prints a usage error to stderr and records status 2. |
| `finish(ok)` | Records status 1 when a handler reports failure. |
| `checkRunFlags(usesDelay)`, `checkListenFlags()` | The shared flag ranges, checked once for every command: `--count` at least 1, `--timeout` 1 to a day, `--delay` 0 to a day (`lib.RequireTimeout`, `RequireDelay`, ...); for `listen`, `--count` at least 0 and `--timeout` 0 to a day. |
| `unknownSubcommand` | The Run of `listen` and `completion`, which only group other commands: an argument they do not know is a usage error (exit 2), not the help page with exit 0. |
| `rootCmd`, `telnetCmd`, `pingCmd`, `webCmd`, `nmapCmd`, `udpCmd`, `ntpCmd`, `wolCmd`, `rdnsCmd`, `dnsCmd`, `cidrCmd`, `ipCmd`, `listenCmd` (+ `listenTCPCmd`, `listenUDPCmd`, `listenHTTPCmd`) | The commands. Each `Run` validates, calls one handler, and passes its result to `finish`. |
| `interruptContext()` | The context `nmap`, `telnet`, `web`, `udp`, `ntp`, `rdns` and `wol` run under: cancelled by `Ctrl+C`/`SIGTERM`, deliberately without any deadline, and un-registered after the first signal so a second `Ctrl+C` ends the process. |
| `init()` | Registers all flags. Note `listenCmd` re-declares `--count` (default `0`) and `webCmd` re-declares `--payload` (`-P`, the body), shadowing the root flags. |
| `main()` | Adds the commands - and `platformCommands`, the ones only some platforms build - runs cobra, exits with `exitUsage` if cobra returned an error, otherwise with `exitCode`. |

## lib - shared code

| File | Contents |
|---|---|
| `lib/lib.go` | Constants `DATETIMEFORMAT` (`time.UnixDate`), `NetworkType` (`"ip"`: A and AAAA) and `Protocol` (`"tcp"`). `ResolveName`, `ResolveNameToIPs` and `ResolveAddrs` (DNS; both `ResolveName` and `ResolveAddrs` keep an address with a zone as given - the system resolver drops it - and `ResolveAddrs` also keeps to `-4`/`-6` and refuses a zoneless link-local address without `--interface`), `AddrStrings`, `IsPortUp` (one TCP connection through go-net's `telnet.Checker.Check`, bounded by a per-attempt timeout *and* a context), `ValidatePort`, `RequirePositive`, `GetMinAvgMax` (latency statistics), `ConvertIPToStringSlice`, and `SortTimeDurationSlice` (currently exercised only by tests). |
| `lib/descriptors_unix.go`, `descriptors_other.go` | `descriptorLimit`: the process's soft `RLIMIT_NOFILE` on Unix (Go raises it to the hard limit at start), unknown elsewhere. `lib.InFlightLimit` turns it into a bound on simultaneous attempts: half the limit, at most the cap, at least 4. |
| `lib/family.go` | The address family a run uses: `NetworkType` (`"ip"`, `"ip4"`, `"ip6"`), `SetIPFamily` (the `-4`/`-6` flags), `FamilyAllows`, `HostFamilyConflict` (an address of the other family), and `FamilyHint`/`ExplainError` (the hint on an IPv6 failure that is really this machine's lack of IPv6). |
| `lib/output.go` | The JSON contract: `JSONOutput`, `InputParams`, `DNSLookup`, and the per-command stats types `TelnetStats`, `WebStats`, `NmapStats`, `ICMPStats`, `UDPStats`, `NTPStats`, `WOLStats`, `RDNSStats`, `CIDRStats`, `IPStats` and `IPAddress`, `SSStats` and `SSProcess`, `DNSStats` and `DNSRecord`, the `--timing` types `WebTiming` and `WebHopTiming`, `LocalJSONOutput` (the document of `wol`, `cidr`, `ip` and `ss`, which have no `dns_lookup`), `NmapJSONOutput` (`nmap`'s, whose `dns_lookup` is there only for one host name or address, with `dns_lookups` for several targets), plus the listener events `ListenEvent` and `HTTPListenEvent`. Also the text log: `LogWithTimestamp` (the `time: [module] OK|ERROR message` prefix), `Fields` (the `key=value` suffix, quoting values with spaces and escaping any value with something that does not print), `Escape` (untrusted bytes - a packet, a DNS record, a certificate's name, a process name - as one printable line; escaping twice changes nothing) and `LogStats` (the statistics banner). |
| `lib/source.go` | `--interface` (#69): `SetSourceInterface` resolves an interface name (any case) or an address of this machine to the addresses to send from - or says what is wrong, with `NoSuchInterface` listing the names that exist; `SourcePicker` is the same choice as a go-net `Source` function - for `ping`, `telnet`, `nmap` (`IsPortUp`), `web`, `udp`, `dns` and `rdns` - and `BindSource` sets a `net.Dialer`'s source address for the others (`tls`, `ntp`, `wol`): of the destination's family, link-local for link-local. |
| `lib/ports.go` | `ParsePorts` (`nmap --ports` and `ss --ports`: numbers and ranges, sorted, each once), `PortRange` (`--from`/`--to`) and `PortsText` (a sorted list written back with runs as ranges). |
| `lib/family_test.go` | The family logic and the hint, built from the exact error a host with IPv6 disabled reported. |
| `lib/ports_test.go` | What `ParsePorts` accepts and refuses (empty items, signs, words, out-of-range and backwards ranges), and `PortsText` round trips. |
| `lib/lib_test.go`, `lib/output_test.go` | Unit tests for the above: validators, statistics maths, DNS (loopback, IPv6 literal, dual-stack, invalid host), `IsPortUp` (open, closed, IPv6, context cancellation), log formatting. |

## lib/handlers - one package per command

Each command is a package of its own under `lib/handlers/`, holding its code, its per-platform files (`_linux.go`, `_windows.go`, ... where the systems differ) and its tests. `main.go` calls each package's entry point - `telnet.Run`, `ip.Routes`, `listen.HTTP` - and nothing else. A package depends on `lib`, on the shared packages in `lib/handlers/internal/` below, and - for the authoritative-server lookup every resolving command prints - on `dns`; no command imports another otherwise.

| Package | Files | What it holds, and what its tests cover |
|---|---|---|
| `telnet` | `telnet.go` | `Run`: resolve (`lib.ResolveAddrs`), then go-net's `telnet.Checker.Run` (`newChecker`), one attempt per iteration per address; true only if all succeed. `lib.IsPortUp` (also nmap's) is `Checker.Check`. Tests: success and failure output, IPv6 loopback, DNS failure, no data race, a run longer than `--timeout`, the pacing (#86), and `Ctrl+C` (`telnet_cancel_test.go`). |
| `ping` | `icmp.go` | `Run` resolves within `--timeout` (`resolve`, keeping to `-4`/`-6`), runs go-net's `Pinger` (`newPinger` maps the flags) with `OnReply` streaming each line (`replyLine`), and sums up with `ping.Summarize`; false on any lost ping or `Ctrl+C`. `ValidatePayload`; `socketErrors` and `icmpStat`. Tests: text and JSON, the payload size on replies, the flags reaching the pinger, each kind of line, `Ctrl+C` stats. |
| `web` | `web.go`, `webredact.go`, `webredirect.go`, `webtiming.go` | `Run`: go-net's `web.Checker.Run` (HTTP/1.1, bytes counted on the wire, never through a proxy), reports status, timing, speed and bytes; failed attempts in JSON `stats`. `UserAgent` (set by `main` to `shint/<release> (+URL)`), `ParseURL`; credential redaction, `credentialsOf` (a request with credentials stays at its origin: go-net's `StayAtOrigin`), and the `--timing` lines and JSON from go-net's hops (`hopTimings`). Tests: round trips and mutual TLS, redaction, redirects, timing against real servers, the body cap, the TLS notes in JSON, the byte-measurement guarantees against `listen http` and raw servers (`wirebytes_test.go`), no proxy, and `Ctrl+C`. |
| `tlscheck` | `tlscheck.go` | `Run` and `Options`: a handshake per address with the TLS versions shint offers (`tlsMinVersion`..`tlsMaxVersion`, shown as `offered=`), the chain verified against the name (`verifyChain`), expiry judged on the verified chain, errors in plain words (`explainTLSError`). Tests: trusted, untrusted, expired and wrong-name chains, `--warn-days`/`--fail-days`, servers limited to TLS 1.2 or to TLS 1.0-1.1. |
| `nmap` | `nmap.go`, `nmaptargets.go`, `nmapservices.go` | `Run`, given a `Scan` (targets and ports): looks up each host name, sweeps each prefix, scans each address once, writes an `NmapJSONOutput`; a sweep of public addresses gets `publicWarning` and probes spaced by `Scan.Delay` (#106). `ParseTargets` checks every target first (a host name's shape, families, a prefix's size, 65,536 addresses at most); `isPublicSweep`, `sweepAddresses`; `tcpServices` behind `service=`. Tests: open ports on IPv4 and IPv6, the concurrency cap and the descriptor limit, whole-range coverage, interruption, progress lines, port lists, several targets, sweeps and their pace. |
| `udp` | `udp.go` | `Run` on go-net's `udp.Prober` (`newProber`; `stateName`: open / closed / open\|filtered / error); `ValidatePayload`, `ParseHexPayload`. Tests: each state, generated payloads, multiple attempts, `Ctrl+C`. |
| `ntp` | `ntp.go` | `Run` and `queryNTP`: one SNTP v4 query per address; NTP's 64-bit timestamps with the 2036 wrap; the 48-byte request and the replies it refuses. Tests: a controllable fake SNTP server (offsets, processing time, malformed replies, timeouts, IPv6), `Ctrl+C`. |
| `wol` | `wol.go` | `Run`, `MagicPacket` (6 x 0xFF and the MAC 16 times), `ParseMAC`, `ParseBroadcast`. Tests: the packet received by a real UDP socket, `Ctrl+C`. |
| `rdns` | `rdns.go` | `Run`; `lookupAddr`, the resolver call, a variable so tests substitute it (Go's resolver, bound to `--interface` when given). Tests: a substituted resolver, `Ctrl+C`. |
| `dns` | `dns.go`, `authoritative.go` | `Run`, `ParseArgs` and `Options`: questions asked through go-net's `dns.Client` (`queryServers`: UDP with EDNS, TCP on truncation or `--tcp`, servers in turn), the hosts file first, and the records written the way dig does (`golang.org/x/net/dns/dnsmessage`); `ReverseName` (the `in-addr.arpa.`/`ip6.arpa.` name). `FindAuthoritative`, `PrintAuthoritative` and `AuthoritativeTimeout`: the zone and name servers every resolving command shows, asked in parallel through the same client. Tests: a fake DNS server on loopback (every record type, negative answers, truncation and retry, EDNS fallback, wrong IDs), the authoritative lookup's cases. |
| `cidr` | `cidr.go` | `Run` and `ParseSubnets`: subnet arithmetic with `net/netip` and `math/big`. Tests: values worked out by hand and checked against `net.ParseCIDR`. |
| `ip` | `ip.go`; `iproute.go`, `iproute_proc.go`, `iproute_win.go`, `iproute_{linux,bsd,bsd_darwin,bsd_other,windows,other}.go`; `iparp.go`, `iparp_netlink.go`, `iparp_win.go`, `iparp_{linux,bsd,windows,other}.go` | `Interfaces` (the interface table behind `systemInterfaces`), `InterfaceNames` and `noSuchInterface`. `Routes`: the routing table from `readRoutes`, or the way to an address (`kernelRoute`, a UDP connect; `matchRoute` on the system's interface only). `Neighbours`: the neighbour table from `readNeighbours`, the default gateways marked. The parsers (`/proc`, netlink messages, Windows rows) have no build tag and are tested everywhere; `platformRoutes`/`platformNeighbours` per system. Tests: fake interface tables, `/proc` in both byte orders, macOS's flag combinations, lookups, netlink and Windows rows built byte by byte, unknown interfaces. |
| `ss` | `ss.go`, `ssproc.go`, `sswin.go`, `ss_{linux,windows,other}.go` | `Run` and `Query`: the sockets from `readSockets`, the filters, the sort order, the text line, the `owners hidden` warning. Linux: `/proc/net/{tcp,tcp6,udp,udp6}` and `/proc/<pid>/fd`; Windows: `GetExtendedTcpTable`/`GetExtendedUdpTable` rows and a process snapshot. Tests: text and JSON, every filter, a fake `/proc`, Windows tables built byte by byte. |
| `listen` | `tcplisten.go`, `udplisten.go`, `httplisten.go`, `listennotice.go` | `TCP`, `UDP` and `HTTP`: the listeners; `httpExchange` records the request each connection served, reported on close so byte counts are final; `exposureNotice` (the `reachable from other machines` warning). Tests: accept and echo, IPv6, JSON events and their measurements, runs until interrupted. |

### Shared packages

| Package | Files | What it holds |
|---|---|---|
| `lib/handlers/internal/pace` | `pacing.go`, `interrupt.go` | How a repeating check runs and ends: `Of` (the go-net pacing of telnet, web and udp for `--delay`/`--throttle`, #86) and `MaxInFlight` (at most 500 attempts at once, fewer under a low descriptor limit), `Delay` (`--delay`/`--throttle` for the others), `Pause` (a delay `Ctrl+C` cuts short), `WatchCancel` (a cancellation unblocks a read), `InterruptedLine`/`InterruptedNote`. Tested. |
| `lib/handlers/internal/term` | `escape.go` | Text that is short to read: `Preview` (received bytes trimmed, cut and escaped with `lib.Escape`, for listeners and `udp`), and the plain-words error helpers `Reason`, `ShortError`, `UnwrapPath`. Tested. |
| `lib/handlers/internal/wire` | `wireconn.go` | Byte counting on the wire for `listen http` (go-net's web module counts `web`'s side the same way): `Conn` (`BytesRead`, `BytesWritten`, `FirstWritten`, `SetOnClose`) and `Listener`. |
| `lib/tlsconf` | `tls.go` | `Build`: `--cacert`, `--cert`/`--key` and `--insecure` as a `tls.Config` (TLS 1.2 at least); `LoadCAPool`. Used by `web` and `tls`. Tests: every branch. |
| `lib/internal/testutil` | `testutil.go`, `interrupt_{unix,windows}.go` | What the tests share: `CaptureStdout` (stdout through a pipe drained concurrently), `FreeTCPPort`, `FreeUDPPort`, a throw-away certificate authority (`NewCA`, `IssueCert`, `WritePEM`), echo listeners, `WaitForListener`, `UseFamily`, `MustContain`, `CancelAfter`/`InterruptedCounts`/`RunWithin` for the `Ctrl+C` tests, and `SendInterrupt`/`RequireInterrupt` (SIGINT to the test process; skipped on Windows). Used only by `_test.go` files. |

## Build and packaging

| File | Purpose |
|---|---|
| `Makefile` | One target per platform (`linux-amd64`, `darwin-arm64`, ...), the groups `linux`/`darwin`/`windows`/..., `all` (the desktop triad), `all-platforms` (every release target), `run`, `clean`. Builds with `CGO_ENABLED=0 -trimpath -ldflags "-s -w -X main.Version=..."`. It also holds every check - `check`, `check-quick`, `attest`, `hooks`, `test`, `test-go`, `test-battery`, `test-live`, `test-full`, `fuzz`, `fmt-check`, `vet`, `lint`, `dockerfile-lint`, `vuln`, `docs-check`, `workflows`, `tools` (see [Testing](tech-testing.md#running-the-tests)) - the release's commands - `release-start`, `release`, `release-check`, `assurance`, `readme`, `readme-reconcile`, `coverage` (see [Releases and tagging](tech-release.md)) - `profile` and the other `profile-*` targets, `platform-tests`, `platform-summary`, `vulncheck-daily`, and `help`, which lists them. |
| `Dockerfile` | Stage 1 `golang:{{go}}-alpine` (the Go `go.mod` names - `toolchain_test.go` keeps the two the same) compiles the binary for `TARGETOS`/`TARGETARCH`; stage 2 `gcr.io/distroless/static-debian12:nonroot` carries only the binary and CA certificates. `ENTRYPOINT ["/shint"]`, `CMD ["--help"]`. The `release` stage (`--target release`, used by `release.yaml` since v4.6.0) is the same distroless base with `shint.linux.${TARGETARCH}` copied in from a build context holding the release's two Linux binaries - see [The container images](tech-ci.md#the-container-images). |
| `.dockerignore` | Keeps `.git`, `.github`, `bin`, markdown files and scripts out of the build context. |

## Continuous integration

| File | Purpose |
|---|---|
| `.github/scripts/verify-release.sh` | The release guard (`release.yaml`'s first job, `verify-tag`): started by an rc tag, `main.go` and `CHANGELOG.md` stamped with the version, the commit on top of `main`, the tag `vX.Y.Z` not made yet ([The release guard](tech-ci.md#the-release-guard)). |
| `.github/scripts/test-verify-release.sh` | Offline tests for the guard, with a fake `gh`: `bash .github/scripts/test-verify-release.sh`. |
| `.github/scripts/release-tag.sh` | After Gate 2: the release's annotated tag, made through GitHub's API on the commit the run built; a re-run finds it and carries on, and a tag is never moved. Tests: `test-release-tag.sh`. |
| `.github/scripts/image-tags.sh` | After Gate 2: points the release's image tags at the digest the build pushed, and checks each resolves to it. Tests: `test-image-tags.sh`. |
| `.github/scripts/image-binaries.sh` | The release images' binaries: checked against their `.sha256` before the build, and out of each pushed image after it. Tests: `test-image-binaries.sh`. |
| `.github/scripts/check-workflow-triggers.py` | Fails if any workflow can be started by anything the rule does not allow: an rc tag (the release only), a push to `main` that ignores `.github/**`, the daily check's schedule, or a pull request into `main` (the pull request checks only, read-only). See [the trigger rule](tech-ci.md#the-workflow-trigger-rule). |
| `.github/scripts/test_check_workflow_triggers.py` | Tests for that check, including a run over the real workflow files. |
| `.github/workflows/release.yaml` | The release, started by the rc tag `vX.Y.Z-rc.N` that `make release` pushes, as one workflow's jobs: the build - the guard (`verify-tag`), the checks once (`lint`, `vulncheck`, `hadolint`), the 18 binaries, the rc's GitHub release as a draft, the Docker Hub and GHCR images pushed by digest and their reports, the deb and rpm packages and the four files with the rest on the draft (`release-files`); Gate 1 (`rc-gate`, environment `rc`), which publishes the rc as a pre-release, and its assurance report (`assure-rc`); Gate 2 (`approve`, environment `release`); then the publish - the annotated tag and the release from the rc's files (`publish`), its assurance report (`assure`), the image tags, the Homebrew tap, the package repository and winget; and last the failure issue and the Slack/Discussions announcement - each job handing on what the next needs. See [The release workflow](tech-ci.md#the-release-workflow). |
| `.github/scripts/notify-slack.py` | The outcome of a release, from every job's result (`toJSON(needs)`) and the run's jobs: the Slack message and, for a published release, the announcement (Slack, Discussions) - or, with `ISSUE_BODY`, the failure issue's body. Standard library only; tested by `test_notify_slack.py`, which also checks its list of parts against `release.yaml`. |
| `.github/workflows/check.yaml` | After a merge to `main` (never a branch, PR or tag; ignores `.github/**`): `make check-quick` when a valid signed local check report is on the commit, the whole `make check` when it is not; opens an issue on failure. |
| `.github/workflows/pull-request.yaml` | For a pull request into `main`, before it is merged: the whole `make check` on Linux, `govulncheck` on its own, and `go test` on macOS and Windows. Read-only - no secret, no environment, no write permission - and publishes nothing ([The checks of a pull request](tech-ci.md#the-checks-of-a-pull-request)). |
| `.github/workflows/scorecard.yaml` | After a merge to `main`: OpenSSF Scorecard, its result published to scorecard.dev (the README's badge) and kept as the run's artifact ([OpenSSF Scorecard](tech-ci.md#openssf-scorecard)). |
| `.github/workflows/vulncheck-daily.yaml` | Every day, and when started by hand: `vulncheck-daily.py` - the one scheduled workflow, held to its own permissions by the trigger check ([The daily vulnerability check](tech-ci.md#the-daily-vulnerability-check)). |
| `.github/dependabot.yml` | Dependabot's weekly look for newer Go modules, actions and base images, at least 14 days old; its pull requests are notices ([Pinned actions and images](tech-ci.md#pinned-actions-and-images)). |
| `.github/scripts/changelog-section.sh` | Prints one release's section of `CHANGELOG.md`: the release page's "What's new" (with `test-changelog-section.sh`). |
| `.github/scripts/coverage.py` | Measures the Go tests' coverage and writes the [Test coverage](tech-coverage.md) page and `docs/coverage.json`, the README's coverage badge (`make coverage`; `make release` runs it; with `test_coverage.py`). |
| `.github/scripts/changelog-minor.sh` | For a patch release, prints the sections of the earlier releases of its minor version: the release page's "Also in this release" (with `test-changelog-minor.sh`). |
| `.github/scripts/rc-notes.py` | For a release candidate's page: what is new in this rc since the one before, and everything in the release so far under the rc that first brought it, read from the changelog on every earlier rc tag ([Release notes](tech-ci.md#release-notes)). Standard library only; tested by `test_rc_notes.py`, end to end in throw-away repositories. |
| `.github/scripts/fuzz.sh` | `make fuzz`: every fuzz test (`func FuzzXxx`) on generated input, `FUZZTIME` each, one after another; a failing input lands in the package's `testdata/fuzz/` ([Fuzz tests](tech-testing.md#fuzz-tests)). |
| `.github/scripts/attest.sh` | `make attest`: runs `make check`, builds and signs the report, attaches it to the commit as a git note (`refs/notes/checks`) and the whole log as another (`refs/notes/check-logs`, gzipped), and pushes both; a failed check's log is kept in `.git/check-logs/`. |
| `.github/scripts/parallel.py` | Runs commands side by side for `make check` and `make workflows`, printing each one's output whole and in order. `PARALLEL_JOBS` sets how many at a time (default: the CPUs). Standard library only. |
| `.github/scripts/build-logs.sh` | For the Release run's `release-files` job: every finished job's log, with an index of results, in one archive, which goes into `shint.reports.zip`. Tested by `test-build-logs.sh`, against a fake `gh`. |
| `.github/scripts/downloads.py` | The one list of what a release offers for download - every binary and Linux package, with the names people know them by, and the four files with the rest: the release page's Downloads table (`downloads.py markdown`) and the Install page's (`:::downloads`) are made from it. `test_downloads.py` holds it to the build matrix, the Makefile's targets and `linux-packages.sh`'s architectures. |
| `.github/scripts/release-files.py` | The Release run's `release-files` job: `SHA256SUMS`, `shint.intoto.jsonl`, `shint.sboms.zip` and `shint.reports.zip` from what the build handed on, every checksum and attestation line checked, and whatever is missing named ([The release files](tech-ci.md#the-release-files)). Tested by `test_release_files.py`, on a made-up release. |
| `.github/scripts/check-report.py` | Builds the report from `make check`'s output, signs it with `ssh-keygen -Y sign`, and verifies a note (signature, tree, every stage, age). Standard library only. |
| `.github/scripts/test_check_report.py` | Its tests, with throw-away SSH keys: a valid report, and each way one is refused. |
| `.github/scripts/verify-local-check.sh` | The CI side: fetches the note and the allowed signers (from the commit before the push) and asks `check-report.py`. Writes `fast=true/false`; never fails. Check uses it to pick its quick path; the release guard uses it with `LOG_OUT`, so the report's log must be there too and match. |
| `.github/scripts/test-attest.sh` | Tests for `attest.sh`, the verifier and the hook, in throw-away repositories. |
| `.githooks/pre-push` | Installed by `make hooks`: pushing `main` or a release tag with no valid signed report runs `make attest` first. |
| `.github/allowed_signers` | The public keys whose signed reports CI accepts (namespace `shint-check`). |
| `.github/scripts/readme-reconcile.py` | Brings the README and `ROADMAP.md` in line with the release tags, the changelog, the milestones and the binary's `--help`, puts back what it must always have (expansion, badges with the donate button, support line), warns about what it cannot know; idempotent, fails closed. |
| `.github/scripts/test_readme_reconcile.py` | Its tests, on README and roadmap fixtures. |
| `.github/scripts/readme-generate.py` | `make readme`: writes the [generated parts](tech-release.md#generated-parts-of-the-readme) of `LIMITATIONS.md`, `ROADMAP.md` and the Limitations page - the platform grid and "Last run" column from the committed platform results, the open bugs, the roadmap's planned rows from the open milestones - and checks the README's install channels; `--offline --check` is the `make check` drift test. Tests: `test_readme_generate.py`. |
| `.github/scripts/readme-release.sh` | `make readme-reconcile`: branches `readme/main-<tag>` off `main`, runs the script, commits, and with `PUSH=1` pushes and opens the pull request. |
| `.github/scripts/test-readme-release.sh` | Tests for it, in throw-away git repositories with a fake `gh`. |
| `.github/scripts/release-check.sh` | `make release-check`, run by `make release` after the release commit: on top of `main`, `ROADMAP.md`'s row for this release Released, `releases/vX.Y.Z.md` present, a profiling run in `.profiling/vX.Y.Z/`, the version, dated changelog and release-commit message agreeing, no attribution trailers, the tag free. |
| `.github/scripts/test-release-check.sh` | Tests for it, in throw-away git repositories. |
| `.github/scripts/release.py` | `make release-start` and `make release`: starts a release branch with its changelog heading and working page, and on release day stamps, checks, commits and - after one confirmation - pushes the next rc tag, follows the run through both gates, moves `main` to the release commit once the release is out, and verifies it; resumable ([Making a release](tech-release.md#making-a-release)). |
| `.github/scripts/test_release.py` | Tests for it, end to end: a bare origin, a clone, the real reconcile and release-check scripts, and a fake `gh`. |
| `branch_readme.md` | On a release branch only: its working page - targets, bugs, changes, the **To do** list, and the `Summary:` that becomes the release's roadmap row. `make release` refuses to publish while a to-do is unchecked and moves it to `releases/vX.Y.Z.md`. |
| `releases/vX.Y.Z.md` | A release's record on `main`: its working page, as it was when it shipped. See [`releases/`](https://github.com/dmartsapp/shint/tree/main/releases). |
| `.github/scripts/sbom.py` | Each release binary's CycloneDX 1.6 and SPDX 2.3 SBOM, from the build information Go embeds (`go version -m -json`); no third-party tool. Tests: `test_sbom.py`. |
| `.github/scripts/image-sboms.py` | Each pushed image's SBOMs (Syft), vulnerability report (Grype) and CIS check (Dockle), per platform, by digest ([The container images](tech-ci.md#the-container-images)). Tests: `test_image_sboms.py`. |
| `.github/scripts/install-tools.sh` | Installs Syft, Grype, Dockle and Hadolint for the workflows, at pinned versions, each download checked against its pinned SHA-256 first. Tests: `test-install-tools.sh`. |
| `.github/scripts/check-pins.py` | Refuses an action not pinned to a commit SHA, a `FROM` without a digest, and `@latest` in a `go install` ([Pinned actions and images](tech-ci.md#pinned-actions-and-images)); run by `make workflows`. Tests: `test_check_pins.py`. |
| `.github/scripts/upload-release-assets.sh` | Attaches files to an rc's draft (`linux-packages`, `release-files`), waiting for the release to exist first. Tests: `test-upload-release-assets.sh`. |
| `.github/scripts/linux-packages.sh` | The deb and rpm packages from the release's Linux binaries, each binary checked against its `.sha256` first; signs the `.rpm` files ([The deb and rpm packages](tech-ci.md#the-deb-and-rpm-packages)). Tests: `test-linux-packages.sh`. |
| `.github/scripts/package-repo.sh` | After Gate 2: the packages into the apt and dnf repository at pkg.dmarts.app, signed, newest five versions, one commit with no history. Tests: `test-package-repo.sh`. |
| `.github/scripts/homebrew-formula.py`, `homebrew-tap.sh` | After Gate 2: the Homebrew formula from the release's `.sha256` files, pushed to the tap ([The Homebrew tap](tech-ci.md#the-homebrew-tap)). Tests: `test_homebrew_formula.py`, `test-homebrew-tap.sh`. |
| `.github/scripts/winget-submit.sh` | After Gate 2: the release's pull request to `microsoft/winget-pkgs` ([winget](tech-ci.md#winget)). Tests: `test-winget-submit.sh`. |
| `.github/scripts/assure-release.sh` | The Release run's `assure-rc` and `assure` jobs: `assurance.py` on the pre-release or the release the moment it goes live, the report put on it. Tests: `test-assure-release.sh`. |
| `.github/scripts/assurance.py` | `make assurance`: a published release checked from the outside, read-only - checksums, attestations, every binary rebuilt and compared, the signed check report, SBOMs, govulncheck - written as `shint-vX.Y.Z-assurance.md` and `.json` ([Release assurance](tech-release.md#release-assurance)). Tests: `test_assurance.py`. |
| `.github/scripts/vulncheck-daily.py` | The daily vulnerability check (`make vulncheck-daily` runs it here, changing nothing on GitHub). Tests: `test_vulncheck_daily.py`. |
| `.github/scripts/write-checksums.sh` | Writes `<binary>.sha256` next to each release binary and verifies it. |
| `.github/scripts/test-write-checksums.sh` | Offline tests for it: format, an independent hash, the platform's own verifier, tampering. |
| `.github/scripts/write-ci-failure-issue.sh` | Writes the body of the issue a failed Check files, with the real run URL (a failed release's issue comes from `notify-slack.py`). |
| `.github/scripts/test-write-ci-failure-issue.sh` | Offline tests for it. |

Each workflow is explained in [CI/CD workflows](tech-ci.md).

## Documentation

| File | Purpose |
|---|---|
| `docs/src/*.md` | The page sources (Markdown with a small front-matter header). |
| `docs/build.py` | The site generator: renders the sources and `CHANGELOG.md` into HTML, checks internal links and the published-site URLs in the README, `ROADMAP.md`, `LIMITATIONS.md`, `SECURITY.md`, the changelog and the sources, and can verify the committed pages are current. |
| `docs/test_build.py` | Tests for the generator (`python3 docs/test_build.py`): the published-site URL check and a few renderer rules. |
| `docs/*.html` | The generated pages that GitHub Pages serves. **Do not edit these by hand.** |
| `docs/assets/style.css`, `site.js` | The site's design and its small progressive-enhancement script. |
| `docs/assets/shint-logo.svg`, `shint-mark.svg`, `favicon.svg`, `favicon.ico`, `apple-touch-icon.png` | The logo (the README shows it), the mark without the name, and the icons made from the mark: the browser tab and the top bar (`favicon.svg`, with a heavier outline so the hexagon holds at 16 pixels), older browsers (`favicon.ico`, 16 to 48 pixels) and the iPhone home screen. The name and logo are not covered by the MIT license. |
| `docs/assets/social-card.html`, `social-card.png` | The picture a shared link to the site shows: the HTML, rendered to the PNG at 1280 x 640 by headless Chrome - the command is in the HTML. |
| `docs/assets/downloads.js` | The Install page's Download tables: marks the rows for the reader's system (a guess from what the browser says; nothing is hidden). |

See [This documentation](tech-docs.md) for how to change and rebuild the site.
