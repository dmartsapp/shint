<p align="center"><img src="docs/assets/shint-logo.svg" alt="shint logo: a white hexagon with a green &gt;_ prompt" width="160"></p>

# shint

### Respect the classics. Rethink the experience.

**Simple Host INspection Toolkit** - the network checks you run every day, in one small program.

[![Latest release](https://img.shields.io/github/v/release/dmartsapp/shint?label=release)](https://github.com/dmartsapp/shint/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Go Reference](https://pkg.go.dev/badge/github.com/dmartsapp/shint/v4.svg)](https://pkg.go.dev/github.com/dmartsapp/shint/v4)
[![Coverage](https://img.shields.io/endpoint?url=https://shint.dmarts.app/docs/coverage.json)](https://shint.dmarts.app/docs/tech-coverage.html)
[![Check](https://github.com/dmartsapp/shint/actions/workflows/check.yaml/badge.svg?branch=main)](https://github.com/dmartsapp/shint/actions/workflows/check.yaml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/dmartsapp/shint/badge)](https://scorecard.dev/viewer/?uri=github.com/dmartsapp/shint)
[![Sponsor](https://img.shields.io/badge/Sponsor-GitHub-EA4AAA?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/dmartsapp)
[![Donate](https://img.shields.io/badge/Donate-PayPal-00457C?logo=paypal&logoColor=white)](https://www.paypal.com/paypalme/farhanssiddique)

**[Documentation](https://shint.dmarts.app/)** &nbsp;|&nbsp; **[Latest release](https://github.com/dmartsapp/shint/releases/latest)** &nbsp;|&nbsp; [Changelog](CHANGELOG.md) &nbsp;|&nbsp; [Discussions](https://github.com/dmartsapp/shint/discussions) &nbsp;|&nbsp; [Wiki](https://github.com/dmartsapp/shint/wiki)

![shint pinging a host, fetching a page as JSON, checking a closed port, scanning for open ports, and measuring a disk](docs/assets/demo.gif)

## What is shint?

shint does the network checks you run every day in one small program: can I reach this port, is the host up, what does this URL return, is this certificate about to expire, what does DNS say, what is listening here. Every command prints the same one-line result, takes `--json` for scripts and CI, and exits `0` when the check passed, `1` when it failed and `2` when it was used wrongly. It reads no config file and collects nothing.

**shint never asks for root.** Every command runs as a normal user wherever the system allows it. Your platform and your privileges can open up more than everyone gets - as root, `ss` names the process behind every socket on Linux, and `ping` works only for root on the BSDs, Solaris, illumos and AIX, which give a normal user no ICMP socket - but shint respects everyone, not only the privileged. From v4.7.0 it shows you only the commands and switches that work on your system, for you ([#151](https://github.com/dmartsapp/shint/issues/151)).

## Why is shint?

I built shint because checking a network meant juggling tools that don't know about each other. `ping`, `telnet`, `curl`, `openssl`, `dig` and `nmap` are each great at their job, but each has its own flags and its own output, and the same tool takes different options from one OS to the next - when it is installed at all. Every new machine meant installing a different set of tools and remembering a different syntax before I could answer a simple question. shint is the one command I wanted instead: the everyday checks, the same on every system. The classics stay where they are, for everything else.

## How is shint?

shint is a single static binary - nothing to install around it, no runtime, no dependencies. Every release builds it for Linux, macOS, Windows, FreeBSD, NetBSD, OpenBSD, Solaris, illumos, AIX and Android:

```bash
brew install dmartsapp/tap/shint                  # macOS, Linux
sudo apt install shint                            # Debian, Ubuntu - add the repository once, from https://pkg.dmarts.app
sudo dnf install shint                            # Fedora, RHEL, Rocky, Alma - the same repository
docker run --rm farhansabbir/shint telnet example.com 443
go install github.com/dmartsapp/shint/v4@latest
```

Or download the one file for your system; each has its SHA-256 beside it (`<file>.sha256`):

<!-- generated: downloads - make readme writes this table from .github/scripts/downloads.py -->
| System | Download |
|---|---|
| <img src="docs/assets/os/macos.svg" width="16" height="16" alt=""> macOS | [Apple silicon (arm64)](https://github.com/dmartsapp/shint/releases/latest/download/shint.darwin.arm64) · [Intel (amd64)](https://github.com/dmartsapp/shint/releases/latest/download/shint.darwin.amd64) |
| <img src="docs/assets/os/linux.svg" width="16" height="16" alt=""> Linux | [x86-64 (amd64)](https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.amd64) · [arm64 (aarch64)](https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.arm64) · [32-bit ARM (ARMv6 and later)](https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.arm) · [IBM Power (ppc64le)](https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.ppc64le) |
| <img src="docs/assets/os/windows.svg" width="16" height="16" alt=""> Windows | [x86-64 (amd64)](https://github.com/dmartsapp/shint/releases/latest/download/shint.windows.amd64.exe) · [arm64](https://github.com/dmartsapp/shint/releases/latest/download/shint.windows.arm64.exe) |
| <img src="docs/assets/os/freebsd.svg" width="16" height="16" alt=""> FreeBSD | [amd64](https://github.com/dmartsapp/shint/releases/latest/download/shint.freebsd.amd64) · [arm64](https://github.com/dmartsapp/shint/releases/latest/download/shint.freebsd.arm64) |
| <img src="docs/assets/os/openbsd.svg" width="16" height="16" alt=""> OpenBSD | [amd64](https://github.com/dmartsapp/shint/releases/latest/download/shint.openbsd.amd64) · [arm64](https://github.com/dmartsapp/shint/releases/latest/download/shint.openbsd.arm64) |
| <img src="docs/assets/os/netbsd.svg" width="16" height="16" alt=""> NetBSD | [amd64](https://github.com/dmartsapp/shint/releases/latest/download/shint.netbsd.amd64) · [arm64](https://github.com/dmartsapp/shint/releases/latest/download/shint.netbsd.arm64) |
| <img src="docs/assets/os/server.svg" width="16" height="16" alt=""> Solaris | [amd64](https://github.com/dmartsapp/shint/releases/latest/download/shint.solaris.amd64) |
| <img src="docs/assets/os/server.svg" width="16" height="16" alt=""> illumos (OmniOS, SmartOS) | [amd64](https://github.com/dmartsapp/shint/releases/latest/download/shint.illumos.amd64) |
| <img src="docs/assets/os/server.svg" width="16" height="16" alt=""> AIX | [IBM POWER (ppc64)](https://github.com/dmartsapp/shint/releases/latest/download/shint.aix.ppc64) |
| <img src="docs/assets/os/android.svg" width="16" height="16" alt=""> Android (Termux) | [arm64](https://github.com/dmartsapp/shint/releases/latest/download/shint.android.arm64) |
<!-- end generated: downloads -->

```sh
# macOS, Linux, the BSDs, Solaris, illumos, AIX: put your system's file from the table in the URL
curl -fLo shint https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.amd64
chmod +x shint && ./shint --version
```

```powershell
# Windows 10 and later, in PowerShell
curl.exe -fLo shint.exe https://github.com/dmartsapp/shint/releases/latest/download/shint.windows.amd64.exe
.\shint.exe --version
```

Linux packages, signed attestations and how to use each command: the **[documentation](https://shint.dmarts.app/)**, starting with [Install](https://shint.dmarts.app/docs/install.html).

## Help wanted

shint is tested only where the project has machines. If you run AIX, Solaris, illumos, the BSDs or an arm64 system, or have Fibre Channel or SAS storage, NICs with LACP or a tape drive, you can help without writing code: lend access to a machine, lend hardware, run a release's test script, or [sponsor](https://github.com/sponsors/dmartsapp) the hardware and machine time. The same goes for [go-net](https://github.com/dmartsapp/go-net), the network library shint is built on. See [Help wanted](https://github.com/dmartsapp/shint/wiki/Help-wanted), or write to farhansabbir@dmarts.app.

## More

- [Limitations](LIMITATIONS.md) - what shint deliberately does not do, and which builds have been tested where
- [Roadmap](ROADMAP.md) - new features every three months, fixes as soon as they are ready, and what comes next
- [Security](SECURITY.md) - privacy, reporting a vulnerability, the daily vulnerability check, SBOMs
- [Changelog](CHANGELOG.md)

## License

[MIT](LICENSE) &copy; Farhan Sabbir Siddique

The shint name and logo are not covered by the MIT license. You may use them to refer to shint.

If shint saves you time, you can [sponsor it on GitHub](https://github.com/sponsors/dmartsapp) or [support it through PayPal](https://www.paypal.com/paypalme/farhanssiddique).
