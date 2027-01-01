---
title: Install
lead: shint is a single file. Download it, make it executable, and run it.
description: Install shint on Linux, macOS, Windows, the BSDs, Solaris or Android - with Homebrew, winget, apt, dnf or zypper, from Docker, with Go, from a release, or built from source.
section: Get started
order: 2
nav: Install
---

## Download

Every binary and package of shint v{{version}} - the release these pages are for. Each binary is one file with nothing else to install ([what to do with it](#install-a-downloaded-binary)), and every file can be checked ([Verify your download](#verify-your-download)). Other releases are on the [releases page](https://github.com/dmartsapp/shint/releases).

:::downloads {{version}}
:::

## One command

On macOS and Linux, one line installs shint the best way the machine has, and makes `shint` work at once:

```bash
curl -fsSL https://shint.dmarts.app/install.sh | sh
```

It looks at the system, its processor and what it can use, and picks:

| The machine | The way |
|---|---|
| macOS with Homebrew | `brew install dmartsapp/tap/shint` ([Homebrew](#homebrew-macos-and-linux)) |
| Linux with apt, dnf or zypper, as root or a user sudo lets in | the [dmarts.app package repository](#debian-and-ubuntu-apt), then the package manager, as below |
| Linux otherwise, with Homebrew | Homebrew |
| anything else | the release binary for the system, its SHA-256 checked against the release's |

sudo is used only when it works: without a password, or with one it asks for on your terminal. A user sudo refuses, or a run with no terminal, gets the binary instead.

The binary goes into `/usr/local/bin` for root. For a normal user it goes into a folder in your home that is already on `PATH` (`~/.local/bin` or `~/bin`), so `shint` works at once; when there is none, into `~/.local/bin`, which it adds to `PATH` in your shell's startup file - `~/.zshrc`, `~/.bashrc` (and `~/.bash_profile` or `~/.profile`), fish's `conf.d`, or `~/.profile` for any other shell - once, on a line marked `# shint: put on PATH by ...`. New terminals find it. The one you ran it in cannot be changed by a script piped into `sh`, so it ends by printing the line that makes `shint` work there:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

It also writes the bash and fish completions into your home, which both load without any setup. Running it again upgrades, and adds nothing twice.

Options go after `sh -s --`:

```bash
curl -fsSL https://shint.dmarts.app/install.sh | sh -s -- --binary
```

| Option | What it does |
|---|---|
| `--method M` | `brew`, `apt`, `dnf`, `zypper` or `binary`, instead of the one it would pick |
| `--binary` | the same as `--method binary`: no root, nothing outside your home |
| `--version vX.Y.Z` | that release's binary, instead of the latest |
| `--dir DIR` | put the binary in `DIR` (implies `--binary`) |
| `--no-modify-path` | change no shell startup file |
| `--dry-run` | print what it would do, and do nothing |

The same as environment variables: `SHINT_INSTALL_METHOD`, `SHINT_VERSION`, `SHINT_INSTALL_DIR`, `SHINT_NO_MODIFY_PATH=1`, `SHINT_DRY_RUN=1`.

To read it before it runs, download it first:

```bash
curl -fsSLO https://shint.dmarts.app/install.sh
less install.sh
sh install.sh --dry-run
sh install.sh
```

It was run on macOS (Apple silicon), and in containers on Debian 12 and 13, Ubuntu 22.04 and 24.04, Fedora, Rocky 9, Alma 9, CentOS Stream 9, Oracle Linux 8 and 9, Red Hat's UBI 9, Amazon Linux 2023, openSUSE Leap 15.6 and Tumbleweed, Alpine and Arch - each as root and as a normal user, and, where there is apt, dnf or zypper, as a user sudo lets in. The containers are rerun by `test/install/run.sh`. On the BSDs, Solaris, illumos, AIX and Android it would install the release binary the same way, but it has not been run there yet: use [the binary](#install-a-downloaded-binary) by hand. Windows has its own ways: [winget](#windows-winget), or [the binary](#windows).

## Homebrew (macOS and Linux)

:::install homebrew
:::

That installs the release's own binary - checked against its published SHA-256 - and the bash, zsh and fish completions. `brew upgrade shint` moves to a new release when it comes out. The formula lives in [dmartsapp/homebrew-tap](https://github.com/dmartsapp/homebrew-tap), and every release updates it.

## Debian and Ubuntu (apt)

Add the dmarts.app package repository once, then install, on:

:::install apt
:::

Tested on Debian 12 and 13, and Ubuntu 22.04 and 24.04.

## Fedora, RHEL, Rocky and Alma (dnf)

Add the repository once, then install, on:

:::install dnf
:::

dnf asks once to trust the repository's key; its fingerprint is on [pkg.dmarts.app](https://pkg.dmarts.app). Tested on Fedora, RHEL (Red Hat's UBI 9), CentOS Stream 9, Rocky 9, Alma 9, Oracle Linux 8 and 9, and Amazon Linux 2023.

## openSUSE (zypper)

Add the repository once, then install, on:

:::install zypper
:::

zypper asks once to trust the repository's key, as dnf does. Tested on openSUSE Leap 15.6 and Tumbleweed.

The packages hold the release's own binaries - amd64, arm64, 32-bit arm and ppc64le - with the bash, zsh and fish completions, and `apt upgrade`, `dnf upgrade` or `zypper update` moves to each new release. The repository and every `.rpm` are signed, and the repository keeps the last five releases. Each release also has the packages themselves - in the [Download](#download) table - to install one without the repository: `sudo apt install ./shint_{{version}}_amd64.deb`.

## Windows (winget)

In PowerShell or a command prompt, on Windows 10 and 11:

```powershell
winget install dmartsapp.shint
```

winget installs the release's own binary, for amd64 or arm64, and puts `shint` on your `PATH`; open a new terminal to use it. `winget upgrade dmartsapp.shint` moves to a new release. Microsoft checks each version before winget offers it, so a new release can arrive there a few days late; until then, [download the binary](#windows).

## Docker

Every release is also published as a multi-architecture image (`linux/amd64`, `linux/arm64`) to two registries. The image is tiny: the same static binary on a distroless base, running as a non-root user.

:::install docker
:::

More of the same: any command and its flags go after the image name.

```bash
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
docker run --rm -p 8080:8080/tcp farhansabbir/shint:latest listen http 8080
docker run --rm -p 9000:9000/udp farhansabbir/shint:latest listen udp 9000
```

From v4.3.0 each image - each registry and platform - has a software bill of materials and a vulnerability report on its release page, and an attestation tying the SBOM to the image: see [Docker images](security.md#docker-images).

## Go

Anywhere Go (the version in [go.mod](https://github.com/dmartsapp/shint/blob/main/go.mod) or newer) runs, Go fetches and builds it for you, and puts `shint` in `$(go env GOPATH)/bin`:

:::install go
:::

:::note Releases before v4.2.0
The module path gained its `/v4` suffix in v4.2.0. Earlier tags (`v4.0.6` and older) were published without it, and a published tag is never changed, so `go install` cannot fetch them: for those, use the release binary or build from a clone.
:::

## Install a downloaded binary

Every release has one binary per platform, in the [Download](#download) table and on the [releases page](https://github.com/dmartsapp/shint/releases/latest). The file name is `shint.<os>.<arch>`, with `.exe` on Windows. Beyond amd64 and arm64 there is Go's only port for some systems - Solaris and illumos are amd64 only, AIX is `ppc64` only, Android arm64 only (android/amd64 needs cgo) - and two more Linux architectures: `shint.linux.arm` (32-bit, `GOARM=6` - older Raspberry Pi and a lot of embedded/IoT boards are still 32-bit; forward-compatible with ARMv7 hardware too) and `shint.linux.ppc64le` (IBM Power Linux). `shint.illumos.amd64` is for OmniOS, SmartOS and the rest of the illumos family - its own GOOS, distinct from Solaris. There is no Solaris SPARC binary: Go's Solaris port only targets amd64, and has never had a SPARC port, on any Solaris release.

Every binary has every command, with one exception: **the AIX binary has no `ss`**. AIX offers no way to list its sockets and the process holding each without root, and shint never asks for root. See [ss](ss.md#platforms).

Each binary is statically linked and about 10 MB. There is nothing else to install.

### macOS and Linux

Pick the file for your machine from the [Download](#download) table (`uname -sm` tells you which) and put it in the URL:

:::install binary
:::

On a Mac with Apple silicon that is `shint.darwin.arm64`. To run it as `shint` from anywhere, move it into a folder on your `PATH`: `sudo mv shint /usr/local/bin/`.

:::note macOS "cannot be opened because the developer cannot be verified"
Files downloaded with a browser carry a quarantine flag. Clear it once with `xattr -d com.apple.quarantine shint` (files fetched with `curl`, as above, are not flagged).
:::

### Windows

In PowerShell, on Windows 10 and later:

:::install binary-windows
:::

Move `shint.exe` into a folder that is on your `PATH` to run it as `shint` from anywhere.

### Check it works

```bash
shint --version
```

A release binary prints the tag, the commit it was built from and the build time, then - in brackets, the way `go version` writes them - the Go version it was built with and the platform it was built for, then the project's page; a build from source prints the version number and the rest the same:

```text
v{{version}}/1c4421137f2609ad420af60415c8e6fa1756da46/2026-09-20T05:34:40+0000 (go{{go}} darwin/arm64) https://github.com/dmartsapp/shint
```

(Before v4.2.3 there were no brackets.)

### Verify your download

From v4.2.0 every binary comes with two ways to check it. Earlier releases have neither.

**A checksum** catches a damaged or incomplete download. Each binary and package has a `.sha256` file next to it - its own link with `.sha256` on the end. Download both into the same folder, **keeping their original names** (the checksum file names the file it belongs to), and check:

```bash
curl -LO https://github.com/dmartsapp/shint/releases/latest/download/shint.darwin.arm64
curl -LO https://github.com/dmartsapp/shint/releases/latest/download/shint.darwin.arm64.sha256
shasum -a 256 -c shint.darwin.arm64.sha256       # macOS; on Linux: sha256sum -c shint.linux.amd64.sha256
```

```text
shint.darwin.arm64: OK
```

On Windows, in PowerShell (`Get-FileHash` uses SHA-256 by default; `-ieq` ignores case):

```powershell
$expected = (Get-Content shint.windows.amd64.exe.sha256).Split(' ')[0]
(Get-FileHash shint.windows.amd64.exe).Hash -ieq $expected
```

`True` means it matches. From v4.6.0 `SHA256SUMS` lists every file of the release, the zips and the attestations too: with it in the same folder, `sha256sum -c --ignore-missing SHA256SUMS` (macOS: `shasum -a 256 -c --ignore-missing SHA256SUMS`) checks every file you downloaded at once.

The checksum only proves the file arrived intact: it sits on the same page as the binary, so it cannot tell you the file is genuine.

**A build attestation** does. It is a signed statement, made by the release workflow, that this exact file was built by the `dmartsapp/shint` repository from a named commit. With the [GitHub CLI](https://cli.github.com) installed:

```bash
gh attestation verify shint.darwin.arm64 --repo dmartsapp/shint
```

It succeeds only for a file that is byte-for-byte what that workflow built, and reports what it found (the repository, the workflow and the commit). It needs no key of yours: the signature comes from a short-lived certificate from [Sigstore](https://www.sigstore.dev), recorded in a public log.

From v4.6.0 the attestations are on the release too, in one file: `shint.intoto.jsonl` holds every binary's provenance and both SBOM attestations, and every Linux package's provenance, as [Sigstore](https://www.sigstore.dev) bundles. Give it to `gh attestation verify` and it checks the file against it instead of asking GitHub for the attestation, so the check works for a copy from a mirror and on a machine that can reach Sigstore but not GitHub's API:

```bash
curl -LO https://github.com/dmartsapp/shint/releases/latest/download/shint.intoto.jsonl
gh attestation verify shint.darwin.arm64 --bundle shint.intoto.jsonl --repo dmartsapp/shint
```

:::note This is not operating-system code signing
An attestation proves where a file came from. It does not stop macOS or Windows from warning that the publisher is unknown: shint is not signed with an Apple or Microsoft certificate.
:::

**A software bill of materials** says what a binary is made of - the Go release and every module, with versions - in CycloneDX (`shint.darwin.arm64.cdx.json`) and SPDX (`shint.darwin.arm64.spdx.json`). From v4.6.0 every binary's and image's SBOM is in `shint.sboms.zip`; v4.0.0 to v4.5.2 have them next to each binary, and from v4.3.0 each is attested too. See [Software bill of materials](security.md#software-bill-of-materials).

**The whole release at once**, from a clone of the repository: `make assurance VERSION={{version}}` checks every file's checksum and attestation, builds every binary again from the tagged commit and compares it byte for byte, verifies my signed check report and the SBOMs, runs `govulncheck` on the released binary, and writes a report of it all. It changes nothing. The release's own report, made the moment it went live, is on the [release page](https://github.com/dmartsapp/shint/releases/tag/v{{version}}) as `shint-v{{version}}-assurance.md`. See [Release assurance](tech-release.md#release-assurance).

## Build from source

You need [Go](https://go.dev/dl/) (the version in [go.mod](https://github.com/dmartsapp/shint/blob/main/go.mod) or newer) and, optionally, `make`.

```bash
git clone https://github.com/dmartsapp/shint.git
cd shint
go build -o shint .          # a binary for this machine
make linux-amd64             # or any other target, into ./bin
make all-platforms           # every release target
```

Or let Go fetch and build it: see [Go](#go).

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

**Upgrade:** download the new file over the old one - there is no state to migrate - or run the [one command](#one-command) again, or `brew upgrade shint`, `sudo apt upgrade`, `sudo dnf upgrade`. **Uninstall:** delete the file (and the marked `PATH` line, if the one command added it), or `brew uninstall shint`, `sudo apt remove shint`, `sudo dnf remove shint`. shint writes nothing else to your system.

## Platform notes

Only the macOS (Apple silicon) and Linux (amd64) binaries are tested regularly; the others are built for every release but not run by the project. See [Limitations](limitations.md) - and if you use one of them, your reports are welcome.

- **ping and privileges.** On macOS and Windows, ICMP echo works for a normal user. On FreeBSD, NetBSD, OpenBSD, DragonFly, Solaris, illumos and AIX only root can ping, through a raw socket as their own `ping` does; a normal user gets `protocol not supported` (see [ping](ping.md#permissions)). On Linux it depends on the `net.ipv4.ping_group_range` setting; most desktop distributions allow everyone already, but a hardened system may restrict it to root. If `ping` fails with a permission error, either run it as root or widen the range: `sudo sysctl -w net.ipv4.ping_group_range="0 2147483647"`. Inside Docker the same rules apply, and no extra capabilities should be needed.
- **UDP and port-scan results are best effort.** Neither has a reliable way to tell "nothing is listening" from "a firewall silently dropped the packet", so an `open|filtered` UDP result or an unresponsive TCP port means exactly that - see [troubleshooting](troubleshooting.md).
- **IPv6 listening.** Pass `--bind ::` to the listen commands to listen on IPv6. This is verified to accept IPv4 clients as well on macOS and Linux; other platforms follow Go's networking defaults but have not been verified independently.

## Next

Head to [Using shint](usage.md) for the flags every command shares, or jump to a command: [telnet](telnet.md), [ping](ping.md), [web](web.md), [nmap](nmap.md), [udp](udp.md), [listen](listen.md).
