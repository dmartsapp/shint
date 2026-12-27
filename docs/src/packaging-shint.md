---
title: Packaging shint
lead: For people who package shint for a distribution, a package manager or an internal mirror.
description: For people who package shint for a distribution, a package manager or an internal mirror.
section: Project
order: 3
nav: Packaging shint
---

For people who package shint for a distribution, a package manager or an internal mirror. Thank you - and please [tell us](https://github.com/dmartsapp/shint/discussions) about your package, so it can be listed here.

## Where shint is packaged

| Where | Install | Kept by |
|---|---|---|
| Homebrew (macOS, Linux) | `brew install dmartsapp/tap/shint` | the project: every release updates [dmartsapp/homebrew-tap](https://github.com/dmartsapp/homebrew-tap) |
| apt (Debian, Ubuntu), dnf (Fedora, RHEL, Rocky, Alma) and zypper (openSUSE) | the repository at [pkg.dmarts.app](https://pkg.dmarts.app) - see [installation](https://shint.dmarts.app/docs/install.html) | the project: every release fills it |
| Docker | `ghcr.io/dmartsapp/shint`, `docker.io/farhansabbir/shint` | the project: every release |
| Go | `go install github.com/dmartsapp/shint/v4@latest` | the Go module proxy |
| winget (Windows) | `winget install dmartsapp.shint`, once Microsoft accepts it | submitted by every release; the first [pull request](https://github.com/microsoft/winget-pkgs/pull/504260) waits for Microsoft's review |
| Scoop (Windows) | - | planned (see the [roadmap](https://github.com/dmartsapp/shint/blob/main/ROADMAP.md)) |

How each of these gets a new release, and where the official FreeBSD, OpenBSD and NetBSD ports stand: [Distribution channels](distribution-channels.md).

## What a release gives you

Every release on the [releases page](https://github.com/dmartsapp/shint/releases) has:

- **one static binary per platform**, `shint.<os>.<arch>` (`.exe` on Windows): Linux (amd64, arm64, 32-bit arm, ppc64le), macOS, Windows, FreeBSD, NetBSD, OpenBSD, DragonFly, Solaris, illumos, AIX and Android. Nothing else to install: no libraries, no config file, no data directory;
- **`.deb` and `.rpm` packages** for Linux, with the bash, zsh and fish completions;
- **a `.sha256` file** for each binary and package, and from v4.6.0 one `SHA256SUMS` for every file;
- **build attestations** - signed statements that each file was built by the `dmartsapp/shint` release workflow from a named commit;
- **software bills of materials** (CycloneDX and SPDX) for every binary and image, attested the same way.

Use the release's own binaries if you can: they are the ones that are attested and scanned.

## Verify what you package

```bash
gh attestation verify shint.linux.amd64 --repo dmartsapp/shint
sha256sum -c shint.linux.amd64.sha256
```

The attestation proves the file is genuine; the checksum only that it arrived intact. From v4.6.0, `--bundle shint.intoto.jsonl` (on the release page) checks against the release's own copy of the attestations - useful on a build machine that cannot reach GitHub's API. See [Verify your download](https://shint.dmarts.app/docs/install.html#verify-your-download) and the [software bill of materials](https://shint.dmarts.app/docs/security.html#software-bill-of-materials).

## Building from source

```bash
git clone --branch vX.Y.Z https://github.com/dmartsapp/shint.git
cd shint
make linux-amd64        # or any other target, into ./bin; `make all-platforms` builds them all
```

You need the Go version in `go.mod` or newer. The release builds use `CGO_ENABLED=0` and `-trimpath`. Build from a release tag: the version `shint --version` prints comes from the source, and only a tagged commit carries the released one.

## Shell completions

```bash
shint completion bash > shint.bash
shint completion zsh  > _shint
shint completion fish > shint.fish
```

## Release schedule

New features come out every three months, at the end of March, June, September and December; fixes and security fixes come out in patch releases as soon as they are ready. If you follow security fixes, watch the [releases](https://github.com/dmartsapp/shint/releases) (Watch → Custom → Releases) and the [security policy](https://github.com/dmartsapp/shint/blob/main/SECURITY.md).

## License and name

shint is under the [MIT license](https://github.com/dmartsapp/shint/blob/main/LICENSE). The name and the logo are not covered by it; you may use them to refer to shint - in a package's name and description, for example. See [Logo and name](logo-and-name.md).
