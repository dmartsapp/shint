---
title: Install
lead: shint is a single file. Download it, make it executable, and run it.
description: Install shint on Linux, macOS, Windows, the BSDs, Solaris or Android - with Homebrew, apt or dnf, from a release, from Docker, or built from source.
section: Get started
order: 2
nav: Install
---

## Homebrew (macOS and Linux)

```bash
brew install dmartsapp/tap/shint
```

That installs the release's own binary - checked against its published SHA-256 - and the bash, zsh and fish completions. `brew upgrade shint` moves to a new release when it comes out. The formula lives in [dmartsapp/homebrew-tap](https://github.com/dmartsapp/homebrew-tap), and every release updates it.

## Debian and Ubuntu (apt)

Add the dmarts.app package repository once, then install:

```bash
sudo install -d -m 0755 /etc/apt/keyrings
curl -fsSL https://pkg.dmarts.app/dmarts.gpg | sudo tee /etc/apt/keyrings/dmarts.gpg >/dev/null
echo "deb [signed-by=/etc/apt/keyrings/dmarts.gpg] https://pkg.dmarts.app/apt stable main" | sudo tee /etc/apt/sources.list.d/dmarts.list
sudo apt update && sudo apt install shint
```

## Fedora, RHEL, Rocky and Alma (dnf)

```bash
sudo curl -fsSL -o /etc/yum.repos.d/dmarts.repo https://pkg.dmarts.app/rpm/dmarts.repo
sudo dnf install shint
```

dnf asks once to trust the repository's key; its fingerprint is on [pkg.dmarts.app](https://pkg.dmarts.app). The packages hold the release's own binaries - amd64, arm64, 32-bit arm and ppc64le - with the bash, zsh and fish completions, and `apt upgrade` or `dnf upgrade` moves to each new release. The repository and every `.rpm` are signed, and the repository keeps the last five releases. Each release also has the packages themselves - `shint_X.Y.Z_amd64.deb`, `shint-X.Y.Z-1.x86_64.rpm` and so on - to install one without the repository: `sudo apt install ./shint_4.5.0_amd64.deb`.

## Download a release

Every release publishes one binary per platform on the [releases page](https://github.com/dmartsapp/shint/releases/latest). The file name is `shint.<os>.<arch>`, with `.exe` on Windows:

| Platform | amd64 (Intel / AMD) | arm64 (Apple silicon, ARM) |
|---|---|---|
| Linux | `shint.linux.amd64` | `shint.linux.arm64` |
| macOS | `shint.darwin.amd64` | `shint.darwin.arm64` |
| Windows | `shint.windows.amd64.exe` | `shint.windows.arm64.exe` |
| FreeBSD | `shint.freebsd.amd64` | `shint.freebsd.arm64` |
| OpenBSD | `shint.openbsd.amd64` | `shint.openbsd.arm64` |
| NetBSD | `shint.netbsd.amd64` | `shint.netbsd.arm64` |
| Solaris | `shint.solaris.amd64` | (Go has no Solaris arm64 port) |
| Android | (arm64 only) | `shint.android.arm64` |

Four more binaries don't fit the amd64/arm64 table above, each a single extra architecture rather than a whole platform: `shint.linux.arm` (32-bit, `GOARM=6` - older Raspberry Pi and a lot of embedded/IoT boards are still 32-bit; forward-compatible with ARMv7 hardware too) and `shint.linux.ppc64le` (IBM Power Linux) alongside the regular Linux binaries; `shint.aix.ppc64` (IBM POWER; Go's AIX port only targets `ppc64`, not amd64 or arm64); and `shint.illumos.amd64` (OmniOS, SmartOS and the rest of the illumos family - its own GOOS, distinct from Solaris, also amd64 only). There is no Solaris SPARC binary, for the same reason in reverse: Go's Solaris port only targets amd64, and has never had a SPARC port, on any Solaris release.

Every binary has every command, with one exception: **the AIX binary has no `ss`**. AIX offers no way to list its sockets and the process holding each without root, and shint never asks for root. See [ss](ss.md#platforms).

Each binary is statically linked and about 10 MB. There is nothing else to install.

### macOS and Linux

Pick the file for your machine (`uname -sm` tells you), then:

```bash
# macOS on Apple silicon; use shint.linux.amd64 etc. for other platforms
curl -L -o shint https://github.com/dmartsapp/shint/releases/latest/download/shint.darwin.arm64
chmod +x shint
sudo mv shint /usr/local/bin/shint
shint --version
```

:::note macOS "cannot be opened because the developer cannot be verified"
Files downloaded with a browser carry a quarantine flag. Clear it once with `xattr -d com.apple.quarantine shint` (files fetched with `curl`, as above, are not flagged).
:::

### Windows

In PowerShell:

```bash
Invoke-WebRequest -Uri https://github.com/dmartsapp/shint/releases/latest/download/shint.windows.amd64.exe -OutFile shint.exe
.\shint.exe --version
```

Move `shint.exe` into a folder that is on your `PATH` to run it as `shint` from anywhere.

### Check it works

```bash
shint --version
```

A release binary prints the tag, the commit it was built from and the build time, then - in brackets, the way `go version` writes them - the Go version it was built with and the platform it was built for; a build from source prints the version number and the same brackets:

```text
v{{version}}/1c4421137f2609ad420af60415c8e6fa1756da46/2026-09-20T05:34:40+0000 (go{{go}} darwin/arm64)
```

(Before v4.2.3 there were no brackets.)

### Verify your download

From v4.2.0 every binary comes with two ways to check it. Earlier releases have neither.

**A checksum** catches a damaged or incomplete download. Each binary has a `.sha256` file next to it on the releases page. Download both into the same folder, **keeping their original names** (the checksum file names the file it belongs to), and check:

```bash
curl -LO https://github.com/dmartsapp/shint/releases/latest/download/shint.darwin.arm64
curl -LO https://github.com/dmartsapp/shint/releases/latest/download/shint.darwin.arm64.sha256
shasum -a 256 -c shint.darwin.arm64.sha256       # macOS; on Linux: sha256sum -c shint.linux.amd64.sha256
```

```text
shint.darwin.arm64: OK
```

On Windows, in PowerShell (`Get-FileHash` uses SHA-256 by default; `-ieq` ignores case):

```bash
$expected = (Get-Content shint.windows.amd64.exe.sha256).Split(' ')[0]
(Get-FileHash shint.windows.amd64.exe).Hash -ieq $expected
```

`True` means it matches. The checksum only proves the file arrived intact: it sits on the same page as the binary, so it cannot tell you the file is genuine.

**A build attestation** does. It is a signed statement, made by the release workflow, that this exact file was built by the `dmartsapp/shint` repository from a named commit. With the [GitHub CLI](https://cli.github.com) installed:

```bash
gh attestation verify shint.darwin.arm64 --repo dmartsapp/shint
```

It succeeds only for a file that is byte-for-byte what that workflow built, and reports what it found (the repository, the workflow and the commit). It needs no key of yours: the signature comes from a short-lived certificate from [Sigstore](https://www.sigstore.dev), recorded in a public log.

From v4.6.0 the attestations are on the releases page too, as a file next to each binary - `shint.darwin.arm64.intoto.jsonl`, the provenance and both SBOM attestations as [Sigstore](https://www.sigstore.dev) bundles - and one for every Linux package, `shint.packages.intoto.jsonl`. Give it to `gh attestation verify` and it checks the file against it instead of asking GitHub for the attestation, so the check works for a copy from a mirror and on a machine that can reach Sigstore but not GitHub's API:

```bash
curl -LO https://github.com/dmartsapp/shint/releases/latest/download/shint.darwin.arm64.intoto.jsonl
gh attestation verify shint.darwin.arm64 --bundle shint.darwin.arm64.intoto.jsonl --repo dmartsapp/shint
```

:::note This is not operating-system code signing
An attestation proves where a file came from. It does not stop macOS or Windows from warning that the publisher is unknown: shint is not signed with an Apple or Microsoft certificate.
:::

**A software bill of materials** says what a binary is made of - the Go release and every module, with versions - in CycloneDX (`shint.darwin.arm64.cdx.json`) and SPDX (`shint.darwin.arm64.spdx.json`), next to the binary for every release from v4.0.0; from v4.3.0 each is attested too. See [Software bill of materials](security.md#software-bill-of-materials).

## Docker

Every release is also published as a multi-architecture image (`linux/amd64`, `linux/arm64`) to two registries. The image is tiny: the same static binary on a distroless base, running as a non-root user.

```bash
docker run --rm farhansabbir/shint:latest telnet example.com 443
docker run --rm farhansabbir/shint:latest web https://example.com --json
docker run --rm farhansabbir/shint:latest nmap example.com --from 1 --to 1024 --timeout 1
```

| Registry | Image |
|---|---|
| Docker Hub | `docker.io/farhansabbir/shint` |
| GitHub Container Registry | `ghcr.io/dmartsapp/shint` |

Tags: `latest`, the full version (`{{version}}` and `v{{version}}`), and rolling `{{minor}}` and `{{major}}`. Pin a full version in anything you care about.

**GHCR keeps every release's image; Docker Hub keeps v4.2.0 and later.** For an older release, pull it from GHCR under the same tag: `ghcr.io/dmartsapp/shint:v4.0.6`.

The listen commands need their port published so you can reach them from outside the container:

```bash
docker run --rm -p 9000:9000/tcp farhansabbir/shint:latest listen tcp 9000
docker run --rm -p 8080:8080/tcp farhansabbir/shint:latest listen http 8080
```

From v4.3.0 each image - each registry and platform - has a software bill of materials and a vulnerability report on its release page, and an attestation tying the SBOM to the image: see [Docker images](security.md#docker-images).

## Build from source

You need [Go](https://go.dev/dl/) (the version in [go.mod](https://github.com/dmartsapp/shint/blob/main/go.mod) or newer) and, optionally, `make`.

```bash
git clone https://github.com/dmartsapp/shint.git
cd shint
go build -o shint .          # a binary for this machine
make linux-amd64             # or any other target, into ./bin
make all-platforms           # every release target
```

From v4.2.0 you can also let Go fetch and build it for you:

```bash
go install github.com/dmartsapp/shint/v4@latest       # puts `shint` in $(go env GOPATH)/bin
```

:::note Releases before v4.2.0
The module path gained its `/v4` suffix in v4.2.0. Earlier tags (`v4.0.6` and older) were published without it, and a published tag is never changed, so `go install` cannot fetch them: for those, use the release binary or build from a clone.
:::

## Shell completion

shint can generate completion scripts for your shell:

```bash
source <(shint completion bash)                              # bash
source <(shint completion zsh)                               # zsh (after compinit)
shint completion fish | source                               # fish
shint completion powershell | Out-String | Invoke-Expression # PowerShell
```

Add the line to your shell's startup file to keep it. Homebrew and the apt and dnf packages install the bash, zsh and fish completions for you.

## Upgrade and uninstall

**Upgrade:** download the new file over the old one - there is no state to migrate - or `brew upgrade shint`, `sudo apt upgrade`, `sudo dnf upgrade`. **Uninstall:** delete the file, or `brew uninstall shint`, `sudo apt remove shint`, `sudo dnf remove shint`. shint writes nothing else to your system.

## Platform notes

Only the macOS (Apple silicon) and Linux (amd64) binaries are tested regularly; the others are built for every release but not run by the project. See [Limitations](limitations.md) - and if you use one of them, your reports are welcome.

- **ping and privileges.** On macOS and Windows, ICMP echo works for a normal user. On FreeBSD, NetBSD, OpenBSD, DragonFly, Solaris, illumos and AIX only root can ping, through a raw socket as their own `ping` does; a normal user gets `protocol not supported` (see [ping](ping.md#permissions)). On Linux it depends on the `net.ipv4.ping_group_range` setting; most desktop distributions allow everyone already, but a hardened system may restrict it to root. If `ping` fails with a permission error, either run it as root or widen the range: `sudo sysctl -w net.ipv4.ping_group_range="0 2147483647"`. Inside Docker the same rules apply, and no extra capabilities should be needed.
- **UDP and port-scan results are best effort.** Neither has a reliable way to tell "nothing is listening" from "a firewall silently dropped the packet", so an `open|filtered` UDP result or an unresponsive TCP port means exactly that - see [troubleshooting](troubleshooting.md).
- **IPv6 listening.** Pass `--bind ::` to the listen commands to listen on IPv6. This is verified to accept IPv4 clients as well on macOS and Linux; other platforms follow Go's networking defaults but have not been verified independently.

## Next

Head to [Using shint](usage.md) for the flags every command shares, or jump to a command: [telnet](telnet.md), [ping](ping.md), [web](web.md), [nmap](nmap.md), [udp](udp.md), [listen](listen.md).
