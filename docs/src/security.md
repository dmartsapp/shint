---
title: Security
lead: Which releases get security fixes, how to report a vulnerability, how to use shint responsibly, how shint handles its dependencies' vulnerabilities, how it is watched for new ones every day, every release's software bill of materials - and every advisory so far, with its original sources.
description: shint's security and support policy, its security posture - checked at every change, every release and every day - and its security advisories with CVE numbers, sources, impact and resolution.
section: Reference
order: 3
nav: Security
---

## Supported versions

Fixes go into **the newest release**: use the [latest release](https://github.com/dmartsapp/shint/releases/latest) (`shint --version` says which one you have; the Docker tags `latest`, `{{major}}` and `{{minor}}` follow it). Upgrading is the fix - see [Install](install.md).

**From v4.7.0, the minor before the newest gets hotfixes and security fixes too** (owner's decision, 2026-12-19). Enterprises do not update their tools often, and with a new minor every three months ([Branches and cadence](tech-release.md#branches-and-cadence)) a release is replaced quickly. So once v4.7.0 is out, a hotfix or a security fix goes into a v4.7.x patch and, when v4.6 has the problem too, a v4.6.x patch. shint's networking is Go's standard library, so a security fix is often the same code built with the fixed Go.

:::html
<div class="diagram" id="support-timeline">
<svg class="st" viewBox="0 0 800 488" role="img" aria-label="An example of which shint releases are supported, and when, with planned dates. Each minor is fully supported - every fix - from its release until the next minor, about three months; then it gets hotfixes and security fixes only for three more months, until the minor after that; then it is not supported. v4.6, released on Dec 24, 2026, gets every fix until v4.7.0 at the end of March 2027, hotfixes and security fixes until v4.8.0 at the end of June, and nothing after. v4.5 and older are not supported. v4.8, the last v4 minor, gets hotfixes and security fixes until v5.1.0. Below, the Go each is built with: Go 1.27 gets security fixes until Go 1.29 comes out, around August 2027 - after v4.6's support has ended, so a v4.6 hotfix always has a patched Go 1.27 to build with."><style>.st .every{fill:var(--accent)} .st .every-t{fill:var(--bg)} .st .hot{fill:var(--accent-soft);stroke:var(--accent);stroke-width:1.5} .st .hot-t{fill:var(--text)} .st .none{fill:url(#st-hatch);stroke:var(--border);stroke-width:1.2} .st .none-t{fill:var(--muted)} .st .hatch-bg{fill:var(--bg)} .st .hatch{stroke:var(--border);stroke-width:1.4} .st .go{fill:var(--bg);stroke:var(--muted);stroke-width:1.2} .st .go-t{fill:var(--text);font-size:11px} .st .grid{stroke:var(--border);stroke-width:1} .st .rel{stroke:var(--muted);stroke-width:1;stroke-dasharray:3 3} .st .rel-t{fill:var(--text);font-size:11px;font-weight:700} .st .t-top{font-size:9.5px;font-weight:700;letter-spacing:.06em} .st .t-low{font-size:10.5px} .st .leg{font-size:11.5px} .st .note{fill:var(--text);font-size:11.5px}</style><defs><pattern id="st-hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect class="hatch-bg" width="7" height="7"/><line class="hatch" x1="0" y1="0" x2="0" y2="7"/></pattern></defs><text class="sub" x="10.0" y="18.0">Example: planned dates, each release built with the newest Go - a break moves them</text><rect class="every" x="10" y="30" width="22" height="13" rx="3"/><text class="leg" x="38.0" y="41.0">supported: every fix</text><rect class="hot" x="192" y="30" width="22" height="13" rx="3"/><text class="leg" x="220.0" y="41.0">supported: hotfixes and security fixes only</text><rect class="none" x="521" y="30" width="22" height="13" rx="3"/><text class="leg" x="549.0" y="41.0">not supported</text><line class="grid" x1="150.0" y1="66" x2="150.0" y2="304"/><line class="grid" x1="150.0" y1="328" x2="150.0" y2="434"/><line class="grid" x1="190.6" y1="66" x2="190.6" y2="304"/><line class="grid" x1="190.6" y1="328" x2="190.6" y2="434"/><text class="sub" x="193.6" y="62.0">Jan 2027</text><line class="grid" x1="231.2" y1="66" x2="231.2" y2="304"/><line class="grid" x1="231.2" y1="328" x2="231.2" y2="434"/><line class="grid" x1="267.9" y1="66" x2="267.9" y2="304"/><line class="grid" x1="267.9" y1="328" x2="267.9" y2="434"/><line class="grid" x1="308.5" y1="66" x2="308.5" y2="304"/><line class="grid" x1="308.5" y1="328" x2="308.5" y2="434"/><text class="sub" x="311.5" y="62.0">Apr</text><line class="grid" x1="347.8" y1="66" x2="347.8" y2="304"/><line class="grid" x1="347.8" y1="328" x2="347.8" y2="434"/><line class="grid" x1="388.4" y1="66" x2="388.4" y2="304"/><line class="grid" x1="388.4" y1="328" x2="388.4" y2="434"/><line class="grid" x1="427.7" y1="66" x2="427.7" y2="304"/><line class="grid" x1="427.7" y1="328" x2="427.7" y2="434"/><text class="sub" x="430.7" y="62.0">Jul</text><line class="grid" x1="468.3" y1="66" x2="468.3" y2="304"/><line class="grid" x1="468.3" y1="328" x2="468.3" y2="434"/><line class="grid" x1="509.0" y1="66" x2="509.0" y2="304"/><line class="grid" x1="509.0" y1="328" x2="509.0" y2="434"/><line class="grid" x1="548.3" y1="66" x2="548.3" y2="304"/><line class="grid" x1="548.3" y1="328" x2="548.3" y2="434"/><text class="sub" x="551.3" y="62.0">Oct</text><line class="grid" x1="588.9" y1="66" x2="588.9" y2="304"/><line class="grid" x1="588.9" y1="328" x2="588.9" y2="434"/><line class="grid" x1="628.2" y1="66" x2="628.2" y2="304"/><line class="grid" x1="628.2" y1="328" x2="628.2" y2="434"/><line class="grid" x1="668.8" y1="66" x2="668.8" y2="304"/><line class="grid" x1="668.8" y1="328" x2="668.8" y2="434"/><text class="sub" x="671.8" y="62.0">Jan 2028</text><line class="grid" x1="709.4" y1="66" x2="709.4" y2="304"/><line class="grid" x1="709.4" y1="328" x2="709.4" y2="434"/><line class="grid" x1="747.4" y1="66" x2="747.4" y2="304"/><line class="grid" x1="747.4" y1="328" x2="747.4" y2="434"/><line class="grid" x1="788.0" y1="66" x2="788.0" y2="304"/><line class="grid" x1="788.0" y1="328" x2="788.0" y2="434"/><line class="rel" x1="180.1" y1="84" x2="180.1" y2="304"/><line class="rel" x1="180.1" y1="328" x2="180.1" y2="434"/><text class="rel-t" x="180.1" y="80.0" text-anchor="middle">v4.6.0 Dec 24</text><line class="rel" x1="307.2" y1="84" x2="307.2" y2="304"/><line class="rel" x1="307.2" y1="328" x2="307.2" y2="434"/><text class="rel-t" x="307.2" y="80.0" text-anchor="middle">v4.7.0 Mar 31</text><line class="rel" x1="426.4" y1="84" x2="426.4" y2="304"/><line class="rel" x1="426.4" y1="328" x2="426.4" y2="434"/><text class="rel-t" x="426.4" y="80.0" text-anchor="middle">v4.8.0 Jun 30</text><line class="rel" x1="546.9" y1="84" x2="546.9" y2="304"/><line class="rel" x1="546.9" y1="328" x2="546.9" y2="434"/><text class="rel-t" x="546.9" y="80.0" text-anchor="middle">v5.0.0 Sep 30</text><line class="rel" x1="667.5" y1="84" x2="667.5" y2="304"/><line class="rel" x1="667.5" y1="328" x2="667.5" y2="434"/><text class="rel-t" x="667.5" y="80.0" text-anchor="middle">v5.1.0 Dec 31</text><line class="rel" x1="786.7" y1="84" x2="786.7" y2="304"/><line class="rel" x1="786.7" y1="328" x2="786.7" y2="434"/><text class="rel-t" x="790.7" y="80.0" text-anchor="end">v5.2.0</text><text class="h" x="10.0" y="111.0">v4.5 and older</text><text class="sub" x="10.0" y="124.0">upgrade</text><rect class="none" x="180.1" y="100.0" width="607.9" height="32" rx="5"/><text class="t-top none-t" x="484.1" y="113.5" text-anchor="middle">NOT SUPPORTED</text><text class="t-low none-t" x="484.1" y="126.0" text-anchor="middle">no fixes from v4.6.0 on</text><text class="h" x="10.0" y="151.0">v4.6</text><text class="sub" x="10.0" y="164.0">Go 1.27</text><rect class="every" x="180.1" y="140.0" width="127.1" height="32" rx="5"/><text class="t-top every-t" x="243.7" y="153.5" text-anchor="middle">SUPPORTED</text><text class="t-low every-t" x="243.7" y="166.0" text-anchor="middle">every fix</text><rect class="hot" x="307.2" y="140.0" width="119.2" height="32" rx="5"/><text class="t-top hot-t" x="366.8" y="153.5" text-anchor="middle">SUPPORTED</text><text class="t-low hot-t" x="366.8" y="166.0" text-anchor="middle">hotfixes + security</text><rect class="none" x="426.4" y="140.0" width="361.6" height="32" rx="5"/><text class="t-top none-t" x="607.2" y="153.5" text-anchor="middle">NOT SUPPORTED</text><text class="t-low none-t" x="607.2" y="166.0" text-anchor="middle">upgrade</text><text class="h" x="10.0" y="191.0">v4.7</text><text class="sub" x="10.0" y="204.0">Go 1.28</text><rect class="every" x="307.2" y="180.0" width="119.2" height="32" rx="5"/><text class="t-top every-t" x="366.8" y="193.5" text-anchor="middle">SUPPORTED</text><text class="t-low every-t" x="366.8" y="206.0" text-anchor="middle">every fix</text><rect class="hot" x="426.4" y="180.0" width="120.5" height="32" rx="5"/><text class="t-top hot-t" x="486.7" y="193.5" text-anchor="middle">SUPPORTED</text><text class="t-low hot-t" x="486.7" y="206.0" text-anchor="middle">hotfixes + security</text><rect class="none" x="546.9" y="180.0" width="241.1" height="32" rx="5"/><text class="t-top none-t" x="667.5" y="193.5" text-anchor="middle">NOT SUPPORTED</text><text class="t-low none-t" x="667.5" y="206.0" text-anchor="middle">upgrade</text><text class="h" x="10.0" y="231.0">v4.8</text><text class="sub" x="10.0" y="244.0">Go 1.28 - last of v4</text><rect class="every" x="426.4" y="220.0" width="120.5" height="32" rx="5"/><text class="t-top every-t" x="486.7" y="233.5" text-anchor="middle">SUPPORTED</text><text class="t-low every-t" x="486.7" y="246.0" text-anchor="middle">every fix</text><rect class="hot" x="546.9" y="220.0" width="120.5" height="32" rx="5"/><text class="t-top hot-t" x="607.2" y="233.5" text-anchor="middle">SUPPORTED</text><text class="t-low hot-t" x="607.2" y="246.0" text-anchor="middle">hotfixes + security</text><rect class="none" x="667.5" y="220.0" width="120.5" height="32" rx="5"/><text class="t-top none-t" x="727.7" y="233.5" text-anchor="middle">NOT SUPPORTED</text><text class="t-low none-t" x="727.7" y="246.0" text-anchor="middle">upgrade</text><text class="h" x="10.0" y="271.0">v5.0</text><text class="sub" x="10.0" y="284.0">Go 1.29</text><rect class="every" x="546.9" y="260.0" width="120.5" height="32" rx="5"/><text class="t-top every-t" x="607.2" y="273.5" text-anchor="middle">SUPPORTED</text><text class="t-low every-t" x="607.2" y="286.0" text-anchor="middle">every fix</text><rect class="hot" x="667.5" y="260.0" width="119.2" height="32" rx="5"/><text class="t-top hot-t" x="727.1" y="273.5" text-anchor="middle">SUPPORTED</text><text class="t-low hot-t" x="727.1" y="286.0" text-anchor="middle">hotfixes + security</text><text class="sub" x="10.0" y="320.0">The Go each minor is built with: a patch of a minor stays on its Go line (1.27.x for v4.6)</text><text class="h" x="10.0" y="347.0">Go 1.27</text><rect class="go" x="150.0" y="332.0" width="336.7" height="24" rx="5"/><text class="go-t" x="318.3" y="348.0" text-anchor="middle">Go 1.27 gets security fixes until Go 1.29 (Aug 2027)</text><rect class="none" x="486.7" y="332.0" width="301.3" height="24" rx="5"/><text class="t-low none-t" x="637.3" y="348.0" text-anchor="middle">NOT SUPPORTED by Go</text><text class="h" x="10.0" y="379.0">Go 1.28</text><rect class="go" x="249.6" y="364.0" width="478.2" height="24" rx="5"/><text class="go-t" x="488.7" y="380.0" text-anchor="middle">Go 1.28 gets security fixes until Go 1.30 (Feb 2028)</text><rect class="none" x="727.7" y="364.0" width="60.3" height="24" rx="5"/><text class="h" x="10.0" y="411.0">Go 1.29</text><rect class="go" x="486.7" y="396.0" width="301.3" height="24" rx="5"/><text class="go-t" x="637.3" y="412.0" text-anchor="middle">Go 1.29 gets security fixes until Go 1.31 (Aug 2028)</text><text class="note" x="10.0" y="458.0">v4.6 is patched until v4.8.0 (end of June 2027); Go 1.27 gets security fixes until Go 1.29 (about August 2027).</text><text class="note" x="10.0" y="474.0">So a v4.6.x hotfix always has a patched Go 1.27.x to build with - a minor's support ends before its Go's does.</text></svg>
</div>
:::

| Release | Gets |
|---|---|
| The newest minor | every fix, in patch releases |
| The minor before it, from v4.7.0 | hotfixes and security fixes, until the next minor comes out - about six months in all |
| Anything older | nothing: move to the latest release |

**The maintenance rules.** They are strict: no release is patched outside them.

1. **One minor back, never more.** Only the minor just before the newest is patched, and only from the day the newer minor comes out until the next one does - about six months. Across a major release the same holds: when v5.0.0 comes out, v4.8, the last v4 minor, is patched until v5.1.0. Nothing older is patched.
2. **Hotfixes and security fixes only.** A hotfix is a serious bug: wrong results or a crash. A security fix is for a vulnerability that shint reaches, including one fixed by a new Go release or a dependency update. Other fixes, and new features, go into the newest minor only.
3. **On its own Go.** A patch of the older minor is built with the newest patch release of the Go it was released with - v4.6.x stays on Go 1.27.x, and is not moved to a newer Go for a hotfix. Go gives each of its major releases security fixes for about a year, longer than the older minor is patched; only if that Go no longer gets them does the patch move, to the oldest Go that still does, and its release notes say so. A dependency is moved by the smallest update that fixes the problem.
4. **Carried over, not rewritten.** A fix goes back when it carries over to the older code with small changes. When it would have to be rewritten for that code, or the rewrite would be riskier than the problem, the older minor is not patched: the issue says so, and for a vulnerability the advisory lists the older minor as affected, fixed by moving to the newest.

Until v4.7.0 comes out, only v4.6 gets fixes. A patch of the older minor is never marked as the latest release, and moves its own image tag (`4.6`), never `latest` or `{{major}}`.

**Older releases stay published, and are not patched.** Their binaries, checksums, attestations and GHCR image tags are never deleted or replaced: anything pinned to one keeps working, every release can still be verified, and what a user ran can always be examined later. [GHCR](install.md#docker) keeps every release's image; Docker Hub keeps v4.2.0 and later, to keep that repository small - an older image is pulled from `ghcr.io/dmartsapp/shint`, under the same tag. A release found to be affected by a vulnerability is listed in that vulnerability's [advisory](#advisories), with the release that fixes it. Taking a release down is kept for a release that is itself compromised - a tampered build, say - not for one that turns out to contain a known flaw.

## Reporting a vulnerability

Report it privately: **[Report a vulnerability](https://github.com/dmartsapp/shint/security/advisories/new)**, GitHub's private reporting on the repository's Security tab. Please do not open a public issue for a vulnerability that is not public yet.

Include what `shint --version` prints, the command you ran and what happened. The answer comes in the report itself, and the fix is credited to you unless you ask otherwise.

A vulnerability that is already public - in shint or in one of its dependencies - can go in an ordinary [issue](https://github.com/dmartsapp/shint/issues).

## Responsible use

**Use shint on networks you run, or have permission to test.** Scanning other people's networks may break the rules of the network you are on, a provider's terms, or the law where you are.

shint is built to check your own infrastructure, and it leaves out what is mainly good for looking around someone else's:

- **Nothing covert.** It never asks for root, so there are no SYN scans, spoofed or crafted packets, or decoys. Every probe is an ordinary connection that the target's firewall and services see and log.
- **No fingerprinting.** No banner grabbing, no version or OS detection, no vulnerability checks, no password guessing. `nmap`'s service names are a guess from the port number.
- **Limits.** At most 500 connections in flight and 65,536 addresses in a run. `dns` asks for ordinary records only: no zone transfers.
- **Public sweeps say so, and slow down.** A sweep of public addresses warns before it starts and spaces its probes by `--delay` (1 s by default). A host, or a sweep of a private range, runs at full speed. See [Public addresses](nmap.md#public-addresses).
- **`speed` cannot be aimed at anyone else.** `shint listen speed` only ever sends to the machine whose test it runs, refuses a test longer, wider or faster than its limits, and runs one test at a time. See [speed](speed.md#who-can-reach-it).
- **`disk` never writes to a device.** On a raw device it only reads; in a directory it writes only its own files, removes them at the end, and refuses a run that would leave less than 10% free.
- **It says what it is.** `web` sends `User-Agent: shint/<version> (+https://github.com/dmartsapp/shint)`, so whoever finds a request in their logs can tell what made it.

What shint will **not** do is check up on its users: no telemetry, no phoning home, no accounts, no lists of forbidden targets. In an open-source tool, such checks are deleted in minutes and stop no one. They would only break the promise that shint collects nothing. The rule for new features is on the [design page](tech-design.md#checking-not-reconnaissance).

## Dependencies

shint is built with the [Go](https://go.dev) toolchain and its standard library - which carries nearly all of its networking: DNS, TCP, UDP, HTTP and TLS - and a few modules: `golang.org/x/net` and `golang.org/x/sys` (from the Go project), `github.com/spf13/cobra` with its own dependencies, and the `github.com/dmartsapp/go-net` modules `ping`, `telnet`, `udp`, `web`, `dns`, `route`, `neigh`, `iface` and `speed`, with `netlink` under them (maintained by this project, themselves built on the standard library). The [dependency table](tech-architecture.md#dependencies) lists their versions.

**How their vulnerabilities are handled:**

- **In a patch release, not with the features.** New features come out every three months; security fixes do not wait for them (see [Branches and cadence](tech-release.md#branches-and-cadence)). When a dependency's flaw matters for shint as it is released - shint's code reaches it, it changes what shint reports, or it breaks how shint is used or the project's own tooling - shint gets a patch release as soon as the fix is public. [v4.2.4](#2026-11-08-go-1-27-1-standard-library) was one. The [daily vulnerability check](tech-ci.md#the-daily-vulnerability-check) finds such a flaw the morning after it is published.
- **Otherwise, in the next release.** When a dependency publishes a fix - a Go release, a new version of a module - for code that shint does not reach, shint moves to it in its next release, patch or feature.
- **Not liable for code we did not write.** shint is provided "as is", without warranty of any kind, under its [MIT license](https://github.com/dmartsapp/shint/blob/main/LICENSE). The Go toolchain, its standard library and the modules shint uses are the work and the responsibility of their own authors. We follow their advisories and ship their fixes as described here, but we are not liable for flaws in code we did not write.

## How releases are checked

- **[`govulncheck`](https://go.dev/doc/security/vuln/)**, the Go project's vulnerability scanner, gates every release: the Release workflow refuses to publish a release whose code reaches a known vulnerability in the [Go vulnerability database](https://pkg.go.dev/vuln/). It also runs in every local `make check` ([Testing](tech-testing.md)).
- **It reports what shint's code can reach**, not only what it contains: a vulnerability counts when there is a call path from shint to the vulnerable function. A path is not proof that the flaw can be triggered - it often needs conditions shint never creates - so each advisory below says how shint was affected in practice. shint takes the fix either way.
- **Between releases, every day.** From v4.6.0 a daily check watches `main`, the release being built, the latest release's binary and a newer release candidate's, and go-net with them - see [Security posture](#security-posture) below.
- **Every parser of untrusted input is fuzz tested** - an NTP reply, the kernel's socket tables, what a client or a server sent as it is printed - by Go's fuzzer, run over its seeds with every `make check` ([Fuzz tests](tech-testing.md#fuzz-tests)).
- **Every image is scanned too.** From v4.3.0, [Grype](https://github.com/anchore/grype) scans each Docker image's SBOM - shint's binary in it, and the distroless base's Debian packages, which `govulncheck` cannot see - and [Dockle](https://github.com/goodwithtech/dockle) checks each image against the CIS Docker Benchmark; both reports are kept on the release. They report and do not gate: see [Vulnerability reports](#vulnerability-reports).
- **The code is checked for security mistakes** by [gosec](https://github.com/securego/gosec), through golangci-lint, in every `make check` and every release's Lint job, for every system shint is built for: integer conversions that could wrap, file paths from input, weak random numbers, TLS settings, servers without timeouts. A finding stops the change and the release; one that is safe by design says why beside it, in a `//nolint:gosec` comment. From v4.6.0.
- **The Dockerfile is linted** with [Hadolint](https://github.com/hadolint/hadolint) in every check on `main` and every release gate: an error-level finding stops the release.
- **What the pipeline runs is pinned.** Every action the workflows use is named by its commit SHA, and the `Dockerfile`'s base images by digest, so a moved tag in someone else's repository cannot change a release; `make check` refuses anything unpinned. See [Pinned actions and images](tech-ci.md#pinned-actions-and-images).
- **Nothing is published before it is built whole and approved.** From v4.6.0 a release is built, checked and attested first, as a release candidate `vX.Y.Z-rc.N` - the GitHub release as a draft, the images by digest - and only from a commit carrying the maintainer's signed check report. The maintainer approves it twice in GitHub: as a pre-release (environment `rc`), then as the release (environment `release`); each environment keeps who approved what, and when. The tag, the release, the image tags and the package updates all come after that, from what was built: nothing is built again, so what was checked is what is published. See [The approval gates](tech-ci.md#the-approval-gates).
- **You can check a release yourself.** `make assurance VERSION=X.Y.Z`, from a clone, checks every checksum and attestation of a published release, builds every binary again from the tagged commit and compares it byte for byte - the binaries are reproducible - verifies the maintainer's signed check report and the SBOMs, runs `govulncheck` on the released binary and lists every linter suppression with its reason, in a report for a security team to keep: [Release assurance](tech-release.md#release-assurance). From v4.6.0 every release carries its own report, made the moment it went live - `shint-vX.Y.Z-assurance.md` and `.json` on the release, and the report under its announcement in [Discussions](https://github.com/dmartsapp/shint/discussions/categories/announcements).
- **Release integrity** - checksums and signed build attestations for every binary and package, and from v4.6.0 every attestation as a file on the release (`shint.intoto.jsonl`, checked offline from GitHub with `gh attestation verify --bundle`) - is described in [Install](install.md#verify-your-download); what each binary and image is made of, in its [software bill of materials](#software-bill-of-materials).

## Security posture

**From v4.6.0, shint is checked for known vulnerabilities every day, not only when something is built** ([#135](https://github.com/dmartsapp/shint/issues/135)). Until then the checks ran at two moments: every change (`make check`) and every release (the gate). Between them nothing looked - so a flaw published the day after a release stayed unseen until the next one, and the Go 1.27.4 advisories below were found a month after their first fixes came out. Now a published vulnerability that reaches shint is found the next morning, wherever it is: in the code being written, in the release being built, or in the release you are running.

### Every layer, and when it runs

| When | What is checked | What a finding does |
|---|---|---|
| **Every change** | `make check`: `govulncheck` over the code, lint with gosec, the tests and the black-box battery - on the maintainer's machine, and again on GitHub's runners after each merge to `main` ([Check](tech-ci.md#check-after-a-merge-to-main)) | the change does not go in |
| **Every pull request** into `main` | `make check` on Linux, `govulncheck` on its own and the Go tests on macOS and Windows, on GitHub's runners, before it is merged - read-only: no secret, no write permission, and a fork's run waits for the maintainer's approval ([The checks of a pull request](tech-ci.md#the-checks-of-a-pull-request)) | a failed check on the pull request: it is not merged until it passes |
| **Every release** | `govulncheck` and golangci-lint with gosec gate the release; Hadolint lints the `Dockerfile`; Grype scans every image and Dockle checks it against the CIS Docker Benchmark; every binary and image gets SBOMs and signed attestations; every action and base image the pipeline uses is pinned ([How releases are checked](#how-releases-are-checked)) | a `govulncheck`, gosec or Hadolint finding stops the release; Grype's and Dockle's reports are kept with it |
| **Every change to `main`, and every week** | CodeQL, GitHub's static analysis, over the Go code, the Python scripts and the workflow files ([Automation GitHub manages](tech-ci.md#automation-github-manages)) | an alert in the repository's Security tab, fixed or dismissed with its reason |
| **Every merge to `main`** (each release) | [OpenSSF Scorecard](https://scorecard.dev) scores how the project is run - pinned dependencies, token permissions, signed releases, fuzzing, a dependency-update tool, a security policy, branch protection, code review - 0 to 10 each (`scorecard.yaml`); the result is public on [scorecard.dev](https://scorecard.dev/viewer/?uri=github.com/dmartsapp/shint) and is the README's badge | a lower score shows there, with what each check found and how to fix it. Some cannot reach 10 with one maintainer: *Code-Review* and *Branch-Protection* want a second person to approve every change. About 7.2 of 10 at v4.6.0; [where it stands](tech-ci.md#openssf-scorecard), check by check, and what v4.7.0 does about it |
| **Every week** | Dependabot looks for newer releases of the Go modules, the actions and the base images, at least 14 days old (`.github/dependabot.yml`) | a pull request per kind - a notice: the update is carried into the next release branch, and the pull request closes when `main` has it |
| **Every day** | `govulncheck` over `main`, the release being built, the latest release's binary and a newer release candidate's, with go-net's own daily check ([below](#the-daily-check)) | an issue, a comment on the [Security status](https://github.com/dmartsapp/shint/discussions/136) discussion, a message to the maintainer |
| **Any time** | your report, sent privately ([Reporting a vulnerability](#reporting-a-vulnerability)) | an answer in the report, a fix, and an advisory on this page |

### The daily check

Every day at 06:47 UTC the [daily vulnerability check](tech-ci.md#the-daily-vulnerability-check) runs [`govulncheck`](https://go.dev/doc/security/vuln/) against the [Go vulnerability database](https://pkg.go.dev/vuln/) - which gains new entries every day - over three things, each for its own reason:

| Scanned | Why |
|---|---|
| **`main`** | what every release is cut from, with the Go of `go.mod` |
| **each release branch newer than the latest tag** | the next release, while it is being built: a flaw it would ship is found before it ships |
| **the latest release's `shint.linux.amd64`**, in binary mode | what you actually run: the binary records the Go release and every module compiled into it, so this sees a flaw in the standard library a release was built with even after `main` has moved to a fixed Go |

**And go-net with it.** Most of shint's networking runs on [go-net](https://github.com/dmartsapp/go-net), this project's own library (its `ping`, `telnet`, `udp`, `web`, `dns`, `route`, `neigh` and `iface` modules). go-net runs its own daily check half an hour earlier, at 06:17 UTC: every one of its modules, on its `main` and at its latest release - what any program importing go-net gets. Its result is part of shint's report every day, whatever shint's own result is; if go-net's report is missing or more than 36 hours old, shint's report says so. A flaw in go-net that shint reaches is also found by shint's own scan, which follows every call into go-net.

**What counts.** `govulncheck` reports what shint's code *calls*, not only what it contains: a vulnerability counts when there is a path from shint's code to the vulnerable function. One in a module shint imports but never calls into is listed in the report as needing nothing. A path is not proof the flaw can be triggered in shint - each advisory says how shint was really affected - but it is acted on either way.

### When something is found

1. **An issue opens at once**, assigned to the maintainer, labelled `bug`, `security` and `priority-HIGH`, on the release being built: one issue per vulnerability (its title names the `GO-` identifier), not one a day. It says what the flaw is, where it was found - `main`, the release branch, the release binary - the vulnerable function and the call from shint's code, and the version that fixes it.
2. **The report is added to the [Security status](https://github.com/dmartsapp/shint/discussions/136) discussion** as a comment - one comment per run, newest last. When the result changes (clean to findings, or back), the comment opens with **Status changed**.
3. **The maintainer gets the report on Slack** after every run, passed or failed, with go-net's result in it.
4. **The fix follows the [dependency policy](#dependencies)**: in the next scheduled release, or a patch release outside the cycle when the flaw is serious for shint as released. The advisory goes on this page, with the releases affected and the one that fixes it.
5. **The next run confirms it.** Once the fix is in, the daily report lists the issue as *no longer found*, and it is closed.

### Following it yourself

- **Watch the [Security status](https://github.com/dmartsapp/shint/discussions/136) discussion** (Subscribe, on the discussion): you get every daily report, and a *Status changed* comment stands out.
- **The open issues labelled [`security`](https://github.com/dmartsapp/shint/issues?q=is%3Aissue+is%3Aopen+label%3Asecurity)** are what is known and not yet fixed.
- **Every run** is on the [Actions page](https://github.com/dmartsapp/shint/actions/workflows/vulncheck-daily.yaml), with its report on the run's summary.
- **Check a release you run yourself**: `govulncheck -mode=binary ./shint` on the binary, or feed its [SBOM](#software-bill-of-materials) to your own scanner.

### What it cannot see

- **Only Go code.** `govulncheck` knows the Go vulnerability database: the Go toolchain and Go modules. The Docker images' Debian packages are scanned by Grype when each release is built, not every day.
- **Only known flaws.** A vulnerability nobody has published yet is not in any database; that is what [private reports](#reporting-a-vulnerability) are for.
- **Only the latest release** - and, from v4.7.0, the newest release of the minor before it, which still gets security fixes. Older releases are not scanned every day, and are not patched ([Supported versions](#supported-versions)). Move to the latest release.
- **A schedule can pause.** GitHub pauses a repository's scheduled workflows after 60 days without a commit; the maintainer turns it back on. A run that could not scan something says so and fails, rather than reporting clean.

### Why a schedule, and how it is held in

shint's [workflow trigger rule](tech-ci.md#the-workflow-trigger-rule) is that only a merge to `main` or a release-candidate tag starts a workflow - nothing a branch or a schedule can start - and a release run cannot publish until the maintainer approves it ([The approval gates](tech-ci.md#the-approval-gates)). The daily check is the one scheduled exception, and the check that enforces the rule holds it in: only this one file may run on a schedule; it may read the code and releases, open issues and comment on discussions, and nothing else - it builds and publishes nothing; and it can use no secret but its own token and the Slack webhook. A schedule always runs `main`'s own copy of the file, so no branch can change what it does.

## Software bill of materials

Every release binary has a **software bill of materials (SBOM)**, in both standard formats, JSON:

| File | Format |
|---|---|
| `shint.linux.amd64.cdx.json` | [CycloneDX](https://cyclonedx.org) 1.6 |
| `shint.linux.amd64.spdx.json` | [SPDX](https://spdx.dev) 2.3 |

and so on for every binary - one pair each, because what is compiled in differs by platform: the Windows builds include `github.com/inconshreveable/mousetrap`, the others do not. From v4.6.0 they are all in one file on the release page, `shint.sboms.zip` - every binary's in `binaries/`, every [image's](#docker-images) in `images/` - so the page lists what people download; v4.0.0 to v4.5.2 have them next to each binary.

**What an SBOM lists** is what that binary was built from, read from the build information the Go toolchain embeds in every binary:

- **the binary itself**: its SHA-256, the platform it is for, the commit it was built from, and the build settings (`GOOS`, `GOARCH`, `CGO_ENABLED=0`, `-trimpath`);
- **the Go standard library**, as the Go release that built it: `stdlib` at `go{{go}}` for this release, with the package URL `pkg:golang/stdlib@...` and the CPE `cpe:2.3:a:golang:go:...` that vulnerability scanners match the Go project's own advisories against - where every [advisory](#advisories) so far has come from;
- **every Go module compiled in**, with its version and its `go.sum` hash: `golang.org/x/net`, `golang.org/x/sys`, `github.com/spf13/cobra`, `github.com/spf13/pflag` and the `github.com/dmartsapp/go-net` modules.

shint's own license is given (MIT); the modules' licenses are left unasserted.

**Use one** with any tool that reads CycloneDX or SPDX - a vulnerability scanner such as [Grype](https://github.com/anchore/grype) or [OSV-Scanner](https://google.github.io/osv-scanner/), or [Dependency-Track](https://dependencytrack.org) - to find out whether a release you run is affected by a vulnerability published after it:

```bash
curl -LO https://github.com/dmartsapp/shint/releases/download/v{{version}}/shint.sboms.zip
unzip -j shint.sboms.zip '*/binaries/shint.linux.amd64.cdx.json'
grype sbom:shint.linux.amd64.cdx.json
```

**Verify one.** From v4.3.0, each SBOM is made by the release workflow, in the job that builds its binary, and **attested** like the binary: a signed statement that this SBOM describes this exact file, made by the `dmartsapp/shint` workflow. With the [GitHub CLI](https://cli.github.com):

```bash
gh attestation verify shint.linux.amd64 --repo dmartsapp/shint --predicate-type https://cyclonedx.org/bom
gh attestation verify shint.linux.amd64 --repo dmartsapp/shint --predicate-type https://spdx.dev/Document/v2.3
```

The attestation carries the SBOM itself (`--format json` prints it), so it is also proof that the file in `shint.sboms.zip` is the one the workflow made. `--bundle shint.intoto.jsonl` checks against the release's own copy of the attestations instead of GitHub's.

**Releases before v4.3.0** - v4.0.0 to v4.2.4 - got their SBOMs on 2026-11-09, made from their published binaries by the same script, after each binary was checked against the SHA-256 that GitHub records for it. They say so (the CycloneDX lifecycle is `post-build`; the SPDX package comment says it) and they are **not attested**: an attestation is made by the workflow at the build, and those builds are long finished. The binary's SHA-256 in each SBOM ties it to its file. The v4.0.x releases have no checksum files, and v4.0.0 to v4.0.6 no attestations either; their SBOMs still name the Go release that built them.

**How they are made.** `.github/scripts/sbom.py` reads the build information with `go version -m -json` - which reads the binary and never runs it - and writes both formats; no third-party tool makes the binaries' SBOMs. (Go's reader finds nothing in AIX's XCOFF binaries; for those the script reads the same block from the file itself, the way the toolchain does.)

### Docker images

From v4.3.0, the Docker images - [Docker Hub and GHCR](install.md#docker), `linux/amd64` and `linux/arm64` - have SBOMs too, in both formats, one pair per registry and platform - from v4.6.0 in `shint.sboms.zip` (`images/`), before it on the release page:

| File | What |
|---|---|
| `image.ghcr.linux.amd64.cdx.json`, `.spdx.json` | the GHCR image for `linux/amd64` |
| `image.ghcr.linux.arm64.cdx.json`, `.spdx.json` | the GHCR image for `linux/arm64` |
| `image.dockerhub.linux.amd64.cdx.json`, `.spdx.json` | the Docker Hub image for `linux/amd64` |
| `image.dockerhub.linux.arm64.cdx.json`, `.spdx.json` | the Docker Hub image for `linux/arm64` |

An image holds more than shint's binary: the distroless base's Debian packages - CA certificates, time zones, the user and group files - so its SBOM lists those as well, and the image's own shint binary (built in the Dockerfile, not the one on the release page) with its Go release and modules. [Syft](https://github.com/anchore/syft) makes them, in the image workflows, from the pushed image by each platform's digest; it is pinned, and its download checked against a SHA-256 pinned in the repository, before it runs.

Each is **attested** against its platform's image digest. GHCR's attestations are also pushed to the registry, beside the image, for registry-aware tools; Docker Hub's are kept on GitHub. Either way:

```bash
docker buildx imagetools inspect ghcr.io/dmartsapp/shint:v{{version}}      # each platform's digest
gh attestation verify oci://ghcr.io/dmartsapp/shint@sha256:<digest> --repo dmartsapp/shint --predicate-type https://cyclonedx.org/bom
```

(`https://spdx.dev/Document/v2.3` for the SPDX one; `docker.io/<user>/shint` for Docker Hub's.)

**Docker's own attestations** come with every image from v4.3.0 as well, in the image index beside each platform's image: an SBOM made by BuildKit's scanner and the build's full provenance, the form Docker's tools read - [Docker Scout](https://docs.docker.com/scout/), which shows an image's packages and vulnerabilities on Docker Hub, and:

```bash
docker buildx imagetools inspect ghcr.io/dmartsapp/shint:v{{version}} --format '{{ json .SBOM }}'
```

**v4.2.4's images** got their SBOMs on 2026-11-09, made from the published images: each layer read from the registry as data and checked against its digest - nothing in the image ran - for the Debian package records the base keeps in `/var/lib/dpkg/status.d`, the Debian release, and the image's own shint binary, read like the release binaries. They are marked as made after the release, are not attested, and have no Grype report. Images before v4.2.4 have none.

## Vulnerability reports

From v4.3.0 every release keeps its scans' reports beside its files, for as long as it exists - from v4.6.0 in one file, `shint.reports.zip`, with the release run's logs (`logs/`: `make check`'s whole output, signed for in the check report, and every build job's):

- **`govulncheck.txt`** - the report of the check that gated the release: the modules and the Go release scanned, and what was found. It used to live only in the workflow run's summary, which GitHub deletes after its retention period.
- **`image.<registry>.linux.<arch>.grype.json`** - Grype's scan of each image's SBOM: every match of a package and version - the Go standard library, the modules, the base image's Debian packages - against vulnerability databases, with its severity. Read one with:

```bash
unzip -j shint.reports.zip '*/images/image.ghcr.linux.amd64.grype.json'
jq -r '.matches[] | [.vulnerability.severity, .vulnerability.id, .artifact.name, .artifact.version] | @tsv' image.ghcr.linux.amd64.grype.json
```

- **`image.<registry>.linux.<arch>.dockle.json`** - Dockle's check of each image against the [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker) and its own: the user the image runs as, setuid and setgid files, secrets in files or the environment, and the like, each finding with its level (`FATAL`, `WARN`, `INFO`). The image is distroless and runs as `nonroot`, without a shell, so little is expected: `HEALTHCHECK` is the usual note, and does not apply to a command-line tool.

**Grype and Dockle report; they do not decide.** Grype matches versions with no reachability analysis, so it also lists flaws in code shint never calls, and a Debian package's flaw that does not matter in a distroless image. `govulncheck`, which follows call paths from shint's own code, stays the gate. A Grype match that does matter is handled like any other advisory: in the release cycle, or out of it when it is serious.

## Advisories

### 2026-12-10: Go 1.27.4 standard library

| | |
|---|---|
| Affected | **shint v4.0.0 to v4.4.0**: every binary and container image - v4.3.0 and v4.4.0 built with Go 1.27.4, the earlier ones with Go 1.27.3 and 1.27.1. |
| Fixed in | **v4.5.0** (not yet released): built with Go 1.27.5 and `golang.org/x/net` v0.64.0 |
| What to do | Nothing urgent: none of the four can be used against shint in a way that matters (below). Upgrade to v4.5.0 or later ([Install](install.md)) with the next update; a Docker image pulled by `latest` or `4` gets it on the next pull. |
| Issue | [#119](https://github.com/dmartsapp/shint/issues/119) |

**What happened.** The Go project fixed six vulnerabilities in its standard library in Go 1.27.5, published on December 8, after shint v4.4.0 (November 19) was built with Go 1.27.4. `govulncheck` found four of them in code shint calls on December 10, while v4.5.0 was being made; the other two are in code shint never calls (HTTP form and multipart parsing), so `govulncheck` rightly does not report them, and they are listed here for completeness. v4.5.0 is built with the fixed Go, which fixes all six.

**The vulnerabilities**, from the [Go vulnerability database](https://pkg.go.dev/vuln/) - every one fixed in Go 1.27.5:

| Advisory | CVE | What | Fixed in | Original sources |
|---|---|---|---|---|
| [GO-2026-7037](https://pkg.go.dev/vuln/GO-2026-7037) (2026-12-08) | [CVE-2026-97048](https://www.cve.org/CVERecord?id=CVE-2026-97048) | Excessive allocations in media type parsing in net/http, net/http/httputil, and mime/multipart | Go 1.26.12, Go 1.27.5 | [issue](https://go.dev/issue/83243), [announcement](https://groups.google.com/g/golang-announce/c/m-SiZ8ZdQyI) |
| [GO-2026-7039](https://pkg.go.dev/vuln/GO-2026-7039) (2026-12-08) | [CVE-2026-97049](https://www.cve.org/CVERecord?id=CVE-2026-97049) | Small field names can pin large Content-Disposition headers in memory in mime/multipart | Go 1.26.12, Go 1.27.5 | [issue](https://go.dev/issue/83244), [announcement](https://groups.google.com/g/golang-announce/c/m-SiZ8ZdQyI) |
| [GO-2026-7052](https://pkg.go.dev/vuln/GO-2026-7052) (2026-12-08) | [CVE-2026-97047](https://www.cve.org/CVERecord?id=CVE-2026-97047) | Excessive CPU usage in ReverseProxy when forwarding many trailers in net/http/httputil | Go 1.26.12, Go 1.27.5; `golang.org/x/net` v0.64.0 | [issue](https://go.dev/issue/82948), [announcement](https://groups.google.com/g/golang-announce/c/m-SiZ8ZdQyI) |
| [GO-2026-7051](https://pkg.go.dev/vuln/GO-2026-7051) (2026-12-08) | [CVE-2026-97044](https://www.cve.org/CVERecord?id=CVE-2026-97044) | Excessive CPU consumption in IDNA processing in net/http | Go 1.26.12, Go 1.27.5; `golang.org/x/net` v0.64.0 | [issue](https://go.dev/issue/82374), [announcement](https://groups.google.com/g/golang-announce/c/m-SiZ8ZdQyI) |
| [GO-2026-7049](https://pkg.go.dev/vuln/GO-2026-7049) (2026-12-08) | [CVE-2026-97053](https://www.cve.org/CVERecord?id=CVE-2026-97053) | HTTPS proxy HTTP/2 connection pooled under target authority in net/http | Go 1.26.12, Go 1.27.5 | [issue](https://go.dev/issue/83349), [announcement](https://groups.google.com/g/golang-announce/c/m-SiZ8ZdQyI) |
| [GO-2026-7038](https://pkg.go.dev/vuln/GO-2026-7038) (2026-12-08) | [CVE-2026-97050](https://www.cve.org/CVERecord?id=CVE-2026-97050) | Excessive memory consumption from unused JSON errors in decoding in encoding/json | Go 1.27.5 | [issue](https://go.dev/issue/83251), [announcement](https://groups.google.com/g/golang-announce/c/m-SiZ8ZdQyI) |

**How shint was affected.**

| Advisory | How shint was affected |
|---|---|
| [GO-2026-7037](https://pkg.go.dev/vuln/GO-2026-7037) | **Not affected.** The flaw is in parsing a hostile `Content-Type` or `Content-Disposition` header for HTTP forms, a reverse proxy or multipart bodies. shint parses none of them: `listen http` reads request bodies with a plain copy and never parses forms, and `web` does not parse response media types. `govulncheck` does not report it. |
| [GO-2026-7039](https://pkg.go.dev/vuln/GO-2026-7039) | **Not affected.** The flaw is in `mime/multipart`, which shint never uses. `govulncheck` does not report it. |
| [GO-2026-7052](https://pkg.go.dev/vuln/GO-2026-7052) | **Not affected.** The flaw is in a reverse proxy forwarding a backend's trailers; shint has none. `govulncheck` reaches the shared HTTP/2 code from `web`'s client. |
| [GO-2026-7051](https://pkg.go.dev/vuln/GO-2026-7051) | **Barely.** `web` converts the host of its URL, and of each redirect it follows, to ASCII. A server being checked could redirect to a very long, invalid host name and make that run spend extra CPU; nothing else. |
| [GO-2026-7049](https://pkg.go.dev/vuln/GO-2026-7049) | **Not affected.** The flaw needs a client that sends requests through an `https://` proxy. `web`'s transport sets no proxy, so `HTTPS_PROXY` is never used. |
| [GO-2026-7038](https://pkg.go.dev/vuln/GO-2026-7038) | **Barely.** `web --json --withbody` parses a JSON response body. A server being checked could send one that makes that run use extra memory; nothing else. |

**What was done, in v4.5.0:**

- `go.mod` names Go 1.27.5 - the version every workflow builds the binaries with - and `golang.org/x/net` v0.64.0; the container images are built with `golang:1.27.5-alpine`. `govulncheck` finds no vulnerabilities.
- golangci-lint stays where it was: it reads Go 1.27.5's compiled packages.

### 2026-11-17: Go 1.27.3 standard library

| | |
|---|---|
| Affected | **shint v4.0.0 to v4.2.4**: every binary and container image - v4.2.4 built with Go 1.27.3, the earlier ones with Go 1.27.1. |
| Fixed in | **[v4.3.0](https://github.com/dmartsapp/shint/releases/tag/v4.3.0)**, released 2026-11-17: built with Go 1.27.4 |
| What to do | Nothing urgent: shint does not use the flawed code in a way that can fail (below). Upgrade to v4.3.0 or later ([Install](install.md)) with the next update; a Docker image pulled by `latest` or `4` gets it on the next pull. |
| Issue | [#96](https://github.com/dmartsapp/shint/issues/96) |

**What happened.** The Go project fixed one vulnerability in its standard library's HTTP/1 server in Go 1.27.4, after shint v4.2.4 (November 8) was built with Go 1.27.3. `govulncheck` found it on November 17, in the v4.3.0 release gate, and v4.3.0 - released the same day, in its regular cycle - is built with the fixed Go.

**The vulnerability**, from the [Go vulnerability database](https://pkg.go.dev/vuln/):

| Advisory | CVE | What | Fixed in | Original sources |
|---|---|---|---|---|
| [GO-2026-6859](https://pkg.go.dev/vuln/GO-2026-6859) (2026-11-11) | [CVE-2026-97054](https://www.cve.org/CVERecord?id=CVE-2026-97054) | HTTP/1 server crash due to MaxBytesReader header race in net/http | Go 1.26.11, Go 1.27.4 | [issue](https://go.dev/issue/82563), [fix](https://go.dev/cl/862185), [announcement](https://groups.google.com/g/golang-announce/c/iY8TY0wWgbM) |

**How shint was affected.**

| Advisory | How shint was affected |
|---|---|
| [GO-2026-6859](https://pkg.go.dev/vuln/GO-2026-6859) | **Not in practice.** The crash needs a handler that reads a request body through `http.MaxBytesReader` (or `MaxBytesHandler`) while it writes the response headers at the same time. `listen http` reaches the fixed header code - which is why `govulncheck` reports it - but reads request bodies with a plain copy and never uses `MaxBytesReader`, so the race cannot happen. |

**What was done, in v4.3.0:**

- `go.mod` names Go 1.27.4 - the version every workflow builds the binaries with - and the container images are built with `golang:1.27.4-alpine`. `govulncheck` finds no vulnerabilities.
- golangci-lint stays at v2.15.0: it reads Go 1.27.4's compiled packages.

### 2026-11-08: Go 1.27.1 standard library

| | |
|---|---|
| Affected | **shint v4.0.0 to v4.2.3**: every binary and container image, all built with Go 1.27.1 and `golang.org/x/net` v0.59.0. Older lines (v3 and before) were built with older Go releases and are not supported. |
| Fixed in | **[v4.2.4](https://github.com/dmartsapp/shint/releases/tag/v4.2.4)**, released 2026-11-08: built with Go 1.27.3 and `golang.org/x/net` v0.62.0 |
| What to do | Upgrade to v4.2.4 or later ([Install](install.md)). A Docker image pulled by `latest`, `4` or `4.2` gets it on the next pull. Building an older version from source with a current Go also gets the fixed standard library (its x/net stays at v0.59.0, whose advisories shint does not reach). |
| Issue | [#91](https://github.com/dmartsapp/shint/issues/91) |

**What happened.** The Go project published fixes for ten vulnerabilities in its standard library that shint's code reaches - nine in Go 1.27.2 (October 8, 2026) and one in Go 1.27.3 (October 21) - after shint v4.2.3 (September 26) was built with Go 1.27.1. `govulncheck` found them on November 8, in a local `make check` during the v4.3.0 work, and v4.2.4 shipped the same day as an out-of-cycle security patch.

**The vulnerabilities**, from the [Go vulnerability database](https://pkg.go.dev/vuln/) (dates are the database's publication dates; the issue, fix and announcement links are the Go project's own):

| Advisory | CVE | What | Fixed in | Original sources |
|---|---|---|---|---|
| [GO-2026-6809](https://pkg.go.dev/vuln/GO-2026-6809) (2026-10-21) | [CVE-2026-111943](https://www.cve.org/CVERecord?id=CVE-2026-111943) | Distrust compromised intermediate certificates in crypto/x509 | Go 1.26.10, Go 1.27.3 | [issue](https://go.dev/issue/82345), [fix](https://go.dev/cl/851047), [announcement](https://groups.google.com/g/golang-announce/c/66pojueaQek) |
| [GO-2026-6605](https://pkg.go.dev/vuln/GO-2026-6605) (2026-10-08) | [CVE-2026-56866](https://www.cve.org/CVERecord?id=CVE-2026-56866) | HTTP/1 client connection desynchronization after CONNECT rejection in net/http | Go 1.26.9, Go 1.27.2 | [issue](https://go.dev/issue/81740), [fix](https://go.dev/cl/847306), [announcement](https://groups.google.com/g/golang-announce/c/U2fTuyDJznI) |
| [GO-2026-6613](https://pkg.go.dev/vuln/GO-2026-6613) (2026-10-08) | [CVE-2026-94439](https://www.cve.org/CVERecord?id=CVE-2026-94439) | HTTP/1 server connection desynchronization after 2xx CONNECT response in net/http | Go 1.26.9, Go 1.27.2 | [issue](https://go.dev/issue/81744), [fix](https://go.dev/cl/847311), [announcement](https://groups.google.com/g/golang-announce/c/U2fTuyDJznI) |
| [GO-2026-6610](https://pkg.go.dev/vuln/GO-2026-6610) (2026-10-08) | [CVE-2026-78660](https://www.cve.org/CVERecord?id=CVE-2026-78660) | HTTP/2 transport accepts malformed framing-related headers in net/http | Go 1.26.9, Go 1.27.2, x/net v0.60.0 | [issue](https://go.dev/issue/81115), [fix 1](https://go.dev/cl/835145), [fix 2](https://go.dev/cl/836385), [announcement](https://groups.google.com/g/golang-announce/c/U2fTuyDJznI) |
| [GO-2026-6611](https://pkg.go.dev/vuln/GO-2026-6611) (2026-10-08) | [CVE-2026-78669](https://www.cve.org/CVERecord?id=CVE-2026-78669) | Excessive CPU consumption from repeated initial window changes in net/http | Go 1.26.9, Go 1.27.2, x/net v0.60.0 | [issue](https://go.dev/issue/81742), [fix 1](https://go.dev/cl/847186), [fix 2](https://go.dev/cl/847308), [announcement 1](https://groups.google.com/g/golang-announce/c/U2fTuyDJznI), [announcement 2](https://groups.google.com/g/golang-announce/c/ZPwCyRUuGBs) |
| [GO-2026-6617](https://pkg.go.dev/vuln/GO-2026-6617) (2026-10-08) | [CVE-2026-97032](https://www.cve.org/CVERecord?id=CVE-2026-97032) | HTTP/2 server crash due to HPACK encoder race in net/http | Go 1.26.9, Go 1.27.2, x/net v0.60.0 | [issue](https://go.dev/issue/81867), [fix 1](https://go.dev/cl/847188), [fix 2](https://go.dev/cl/847313), [announcement 1](https://groups.google.com/g/golang-announce/c/U2fTuyDJznI), [announcement 2](https://groups.google.com/g/golang-announce/c/ZPwCyRUuGBs) |
| [GO-2026-6612](https://pkg.go.dev/vuln/GO-2026-6612) (2026-10-08) | [CVE-2026-78663](https://www.cve.org/CVERecord?id=CVE-2026-78663) | Double flow control refund on HTTP/2 server streams in net/http | Go 1.26.9, Go 1.27.2, x/net v0.60.0 | [issue](https://go.dev/issue/81743), [fix 1](https://go.dev/cl/847187), [fix 2](https://go.dev/cl/847310), [announcement 1](https://groups.google.com/g/golang-announce/c/U2fTuyDJznI), [announcement 2](https://groups.google.com/g/golang-announce/c/ZPwCyRUuGBs) |
| [GO-2026-6603](https://pkg.go.dev/vuln/GO-2026-6603) (2026-10-08) | [CVE-2026-78659](https://www.cve.org/CVERecord?id=CVE-2026-78659) | HTTP/2 server memory exhaustion due to Trailer headers in net/http | Go 1.26.9, Go 1.27.2, x/net v0.60.0 | [issue](https://go.dev/issue/81857), [fix 1](https://go.dev/cl/847185), [fix 2](https://go.dev/cl/847314), [announcement 1](https://groups.google.com/g/golang-announce/c/U2fTuyDJznI), [announcement 2](https://groups.google.com/g/golang-announce/c/ZPwCyRUuGBs) |
| [GO-2026-6607](https://pkg.go.dev/vuln/GO-2026-6607) (2026-10-08) | [CVE-2026-97031](https://www.cve.org/CVERecord?id=CVE-2026-97031) | Reject malformed ECH outer extension references in crypto/tls | Go 1.26.9, Go 1.27.2 | [issue](https://go.dev/issue/81855), [fix](https://go.dev/cl/847312), [announcement](https://groups.google.com/g/golang-announce/c/U2fTuyDJznI) |
| [GO-2026-6608](https://pkg.go.dev/vuln/GO-2026-6608) (2026-10-08) | [CVE-2026-94440](https://www.cve.org/CVERecord?id=CVE-2026-94440) | Memory limit bypass when parsing MIME headers in net/textproto, mime/multipart | Go 1.26.9, Go 1.27.2 | [issue](https://go.dev/issue/81741), [fix](https://go.dev/cl/847307), [announcement](https://groups.google.com/g/golang-announce/c/U2fTuyDJznI) |
| [GO-2026-6866](https://pkg.go.dev/vuln/GO-2026-6866) (2026-10-27) | [CVE-2026-97045](https://www.cve.org/CVERecord?id=CVE-2026-97045) | Check all ancestor namespace transitions when rendering raw text in html in golang.org/x/net | x/net v0.62.0 | [issue](https://go.dev/issue/82622), [fix](https://go.dev/cl/855121), [announcement](https://groups.google.com/g/golang-announce/c/sqrs2vTx_Xs) |
| [GO-2026-6860](https://pkg.go.dev/vuln/GO-2026-6860) (2026-10-27) | [CVE-2026-78661](https://www.cve.org/CVERecord?id=CVE-2026-78661) | Avoid quadratic complexity when coalescing text nodes in html in golang.org/x/net | x/net v0.62.0 | [issue](https://go.dev/issue/82224), [fix](https://go.dev/cl/849365), [announcement](https://groups.google.com/g/golang-announce/c/sqrs2vTx_Xs) |

The last two are in `golang.org/x/net/html`, which shint does not import - `govulncheck` reported them as present but not reached - and are listed because v4.2.4 moved past them too.

**How shint was affected.** One of them changed what shint could report, and one needs a request only a user can ask for; the rest were reachable in the code, but need conditions shint does not create:

| Advisory | How shint was affected |
|---|---|
| [GO-2026-6809](https://pkg.go.dev/vuln/GO-2026-6809) | **Affected.** `web` verifies every HTTPS certificate with `crypto/x509`. Where the trust store had not been updated to drop these intermediates - a container image's CA bundle is fixed when the image is built - `web` could accept a certificate chained through one, and report a response instead of a certificate error. |
| [GO-2026-6605](https://pkg.go.dev/vuln/GO-2026-6605) | **Only with `web -X CONNECT` and a body.** `web` uses no proxy, so it never sends a `CONNECT` of its own; asked for one with `--data`, and refused with a keep-alive answer, a later attempt of the same run (`--count`) could read the wrong response. |
| [GO-2026-6613](https://pkg.go.dev/vuln/GO-2026-6613) | **Not in practice** - tested with v4.2.3 and v4.2.4. A real `CONNECT host:port` is answered 404 by `listen http`, never a 2xx; even an unusual `CONNECT /`, answered 200, has its connection closed after the answer, and a request sent behind it is never served. |
| [GO-2026-6610](https://pkg.go.dev/vuln/GO-2026-6610) | **Not in practice.** The flaw is in the HTTP/2 transport acting as a reverse proxy; `web` speaks HTTP/1.1 only, and forwards nothing. |
| [GO-2026-6611](https://pkg.go.dev/vuln/GO-2026-6611) | **Not in practice.** It needs an HTTP/2 connection; `web` speaks HTTP/1.1 only, and `listen http` serves HTTP/1.1 only. |
| [GO-2026-6617](https://pkg.go.dev/vuln/GO-2026-6617) | **Not in practice.** HTTP/2 servers only; `listen http` serves plain HTTP/1.1 and never enables HTTP/2. |
| [GO-2026-6612](https://pkg.go.dev/vuln/GO-2026-6612) | **Not in practice.** HTTP/2 servers only, as above. |
| [GO-2026-6603](https://pkg.go.dev/vuln/GO-2026-6603) | **Not in practice.** HTTP/2 servers only, as above. |
| [GO-2026-6607](https://pkg.go.dev/vuln/GO-2026-6607) | **Not in practice.** A flaw of TLS servers; shint runs none (`web` is a TLS client, `listen http` has no TLS). |
| [GO-2026-6608](https://pkg.go.dev/vuln/GO-2026-6608) | **Not in practice.** Multipart form parsing; shint parses no multipart forms (`listen http` reads request bodies without parsing them). |
| [GO-2026-6866](https://pkg.go.dev/vuln/GO-2026-6866) | **Not affected.** In `golang.org/x/net/html`, which shint does not import. Cleared anyway by moving to x/net v0.62.0. |
| [GO-2026-6860](https://pkg.go.dev/vuln/GO-2026-6860) | **Not affected.** As above. |

**What was done, in v4.2.4** ([`dac550f`](https://github.com/dmartsapp/shint/commit/dac550f)):

- `go.mod` names Go 1.27.3 - the version every workflow builds the binaries with - and `golang.org/x/net` v0.62.0 (v0.60.0 would have been enough for the reachable ones; v0.62.0 also clears the two in `x/net/html`). `govulncheck` finds no vulnerabilities at all.
- The container images are built with `golang:1.27.3-alpine`, and a test now fails if the `Dockerfile` and `go.mod` ever name different Go releases, so the images and the binaries cannot drift apart.
- golangci-lint moved from v2.13.2 to v2.15.0: Go 1.27.3 writes compiled packages in a newer format that v2.13.2 cannot read.
- How to move to a new Go release, for the next one, is written down: [Moving to a new Go release](tech-ci.md#moving-to-a-new-go-release).
