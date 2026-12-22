# Security policy

shint sends only what a check needs, to the addresses you name, and collects nothing. Every release binary comes with a checksum, a signed build attestation and SBOMs; every Docker image with SBOMs and vulnerability reports. Below: which releases get fixes, how to report a vulnerability, how dependencies are handled, and how shint is watched every day. Back to the [README](readme.md).

## Supported versions

Fixes go into **the newest release**. Use the [latest release](https://github.com/dmartsapp/shint/releases/latest) - the Docker tags `latest`, `4` and `4.x` follow it.

**From v4.7.0, the minor before the newest gets hotfixes and security fixes too.** Enterprises do not update their tools often, and with a new minor every three months a release is replaced quickly - so once v4.7.0 is out, a serious bug or a vulnerability is also fixed in a v4.6.x patch, when v4.6 has it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/support-timeline-dark.svg">
  <img src="docs/assets/support-timeline-light.svg" alt="An example timeline of supported versions, with planned dates. v4.6 is released on Dec 24, 2026 and gets every fix until v4.7.0 on Mar 31, 2027; then hotfixes and security fixes only until v4.8.0 on Jun 30, 2027; then it is not supported. Each later minor follows the same pattern, three months behind the one before; v4.8, the last v4 minor, is patched until v5.1.0. v4.5 and older are not supported from Dec 24. Below, the Go each minor is built with: v4.6 on Go 1.27, which gets security fixes until Go 1.29 in about August 2027 - after v4.6's support ends - so a v4.6.x hotfix always has a patched Go 1.27.x to build with.">
</picture>

*An example with planned dates: a break or a late Go release moves them. The rules below decide.*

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

Until v4.7.0 comes out, only v4.6 gets fixes. A patch of the older minor is never marked as the latest release, and moves its own image tag (`4.6`), never `latest` or `4`.

Older releases stay published - their binaries, checksums, attestations and GHCR image tags are never deleted, so anything pinned to one keeps working and every release can still be verified - but they are not patched. GHCR (`ghcr.io/dmartsapp/shint`) keeps every release's image; Docker Hub keeps v4.2.0 and later, to keep that repository small - an older image is pulled from GHCR, under the same tag. A release found to be affected by a vulnerability is listed in the advisory, with the release that fixes it.

## Reporting a vulnerability

Report it privately: **[Report a vulnerability](https://github.com/dmartsapp/shint/security/advisories/new)** (GitHub's private reporting, on the repository's Security tab). Please do not open a public issue for a vulnerability that is not public yet.

Include what `shint --version` prints, the command you ran, and what happened. You will get an answer in the report itself, and the fix is credited to you unless you ask otherwise.

A vulnerability that is already public - in shint or in one of its dependencies - can go in an ordinary [issue](https://github.com/dmartsapp/shint/issues).

## Dependencies

shint is built with the Go toolchain and its standard library, and a few modules: `golang.org/x/net` and `golang.org/x/sys` (the Go project), `github.com/spf13/cobra` and its own dependencies, and the `github.com/dmartsapp/go-net` modules `ping`, `telnet`, `udp`, `web`, `dns`, `route`, `neigh` and `iface`, with `netlink` under them (maintained by this project). How their vulnerabilities are handled:

- **Fixes are taken in the release cycle.** When a dependency publishes a fix - a Go release, a new module version - shint moves to it in its next scheduled release.
- **Out of cycle, when it is serious.** When a dependency's flaw is serious for shint as it is released - it changes what shint reports, or breaks how shint is used or our own tooling - shint gets a patch release outside the cycle, as soon as the fix is public. v4.2.4 was one.
- **Every release is checked.** `govulncheck` gates every release - it refuses to publish one whose code reaches a known vulnerability - and runs on every local `make check` too.
- **And every day.** From v4.6.0 a daily check finds a newly published vulnerability the next morning - see [Security posture](#security-posture).
- **Not liable for code we did not write.** shint is provided "as is", without warranty of any kind, under its [MIT license](LICENSE). The Go toolchain, its standard library and the modules shint uses are the work and responsibility of their own authors; we follow their advisories and ship their fixes as described above, but we are not liable for flaws in code we did not write.

## Security posture

**From v4.6.0, shint is checked for known vulnerabilities every day, not only when something is built** ([#135](https://github.com/dmartsapp/shint/issues/135)):

| When | What is checked | What a finding does |
|---|---|---|
| Every change | `make check` - `govulncheck`, lint, tests, the black-box battery - locally and after each merge to `main` | the change does not go in |
| Every release | the `govulncheck` gate, Hadolint, Grype and Dockle on every image, SBOMs and signed attestations, pinned actions and base images | `govulncheck` or Hadolint stops the release |
| **Every day** (06:47 UTC) | `govulncheck` over `main`, the release being built, the latest release's binary and a newer release candidate's (binary mode: the Go and modules actually compiled in), with go-net's own daily check of every go-net module | an issue, a comment on the [Security status](https://github.com/dmartsapp/shint/discussions/136) discussion, and me on Slack |
| Any time | your private report (above) | an answer, a fix, an advisory |

When the daily check finds a vulnerability shint's code calls, an issue opens at once - assigned, labelled `security` and `priority-HIGH`, one per vulnerability - and the report, with go-net's result, is added to the [Security status](https://github.com/dmartsapp/shint/discussions/136) discussion: one comment per run, opening with **Status changed** when the result changes. Watch that discussion to follow it. The fix then follows the dependency policy above, and the advisory goes on the Security page. How it works, what it cannot see (only Go code; only known flaws; only the latest release) and why it is the one scheduled workflow allowed: the [Security posture](https://shint.dmarts.app/docs/security.html#security-posture) page.

## Check a release yourself

From a clone, `make assurance VERSION=X.Y.Z` checks a published release without taking the project's word for anything: every checksum and attestation, every binary built again from the tagged commit and compared byte for byte (the binaries are reproducible), my signed check report, the SBOMs, `govulncheck` on the released binary, and every linter suppression in the code with its reason. It writes `shint-vX.Y.Z-assurance.md` and `.json` and changes nothing. From v4.6.0 every release carries its own report, made by the release workflow the moment the release went live: the two files on the release, and the report under its announcement in Discussions. See [Release assurance](https://shint.dmarts.app/docs/tech-release.html#release-assurance).

## Software bill of materials

Every release binary has its software bill of materials (SBOM) next to it on the release page, in **CycloneDX 1.6** (`<binary>.cdx.json`) and **SPDX 2.3** (`<binary>.spdx.json`): the Go release that built it - the standard library, where every advisory so far has come from - and every Go module compiled in, with versions and `go.sum` hashes, read from the build information Go embeds in the binary. Feed one to a vulnerability scanner to check a release you run against advisories published after it.

From v4.3.0 the release workflow makes them with each binary and attests them (`gh attestation verify <binary> --repo dmartsapp/shint --predicate-type https://cyclonedx.org/bom`, or `https://spdx.dev/Document/v2.3`). v4.0.0 to v4.2.4 got theirs afterwards, made from their published binaries, unattested. Details: the [Security](https://shint.dmarts.app/docs/security.html#software-bill-of-materials) page.

From v4.3.0 the Docker images have them too - Docker Hub and GHCR, each platform, both formats, attested (`image.<registry>.linux.<arch>.cdx.json` and `.spdx.json` on the release) - listing the distroless base's Debian packages as well. v4.2.4's images got theirs afterwards, made from the published images' layers, unattested.

## Vulnerability reports

From v4.3.0 every release keeps - from v4.6.0 in one file, `shint.reports.zip` - `govulncheck.txt`, the report of the check that gated it, Grype's scan of each image (`image.<registry>.linux.<arch>.grype.json`) and Dockle's check of each image against the CIS Docker Benchmark (`.dockle.json`). Grype and Dockle report and do not gate - Grype matches versions without reachability analysis - `govulncheck` stays the gate. The Dockerfile is linted with Hadolint in every check and release gate. Each image also carries Docker's own SBOM and provenance attestations in its index, which Docker Scout reads. See the [Security](https://shint.dmarts.app/docs/security.html#vulnerability-reports) page.

## Advisories

Each advisory - what was affected, the original sources and CVE numbers, how shint was affected and what was done - is on the documentation's [Security](https://shint.dmarts.app/docs/security.html#advisories) page.

| Date | Advisory | Affected | Fixed in |
|---|---|---|---|
| 2026-11-08 | [Go 1.27.1 standard library: 10 vulnerabilities, among them compromised intermediate certificates still trusted](https://shint.dmarts.app/docs/security.html#2026-11-08-go-1-27-1-standard-library) ([#91](https://github.com/dmartsapp/shint/issues/91)) | v4.0.0 - v4.2.3 | [v4.2.4](https://github.com/dmartsapp/shint/releases/tag/v4.2.4) |
