<p align="center"><img src="docs/assets/shint-logo.svg" alt="shint logo: a white hexagon with a green &gt;_ prompt" width="160"></p>

# shint

### Respect the classics. Rethink the experience.

**Simple Host INspection Toolkit** - the network checks you run every day, in one small program.

[![Latest release](https://img.shields.io/github/v/release/dmartsapp/shint?label=release)](https://github.com/dmartsapp/shint/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Go Reference](https://pkg.go.dev/badge/github.com/dmartsapp/shint/v4.svg)](https://pkg.go.dev/github.com/dmartsapp/shint/v4)
[![Coverage](https://img.shields.io/endpoint?url=https://shint.dmarts.app/docs/coverage.json)](https://shint.dmarts.app/docs/tech-coverage.html)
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

shint is a single static binary - nothing to install around it, no runtime, no dependencies. Every release builds it for Linux, macOS, Windows, FreeBSD, NetBSD, OpenBSD, Solaris, illumos, AIX and Android.

Every system, with its binaries and its packages; each binary has its SHA-256 beside it (`<file>.sha256`). Then the commands for each way in:

<!-- generated: downloads - make readme writes the table and the install commands from .github/scripts/downloads.py -->
<table>
<tr><th colspan="2">System</th><th>Binary</th><th>Package</th></tr>
<tr><td colspan="2"><img src="docs/assets/os/macos.svg" width="16" height="16" alt=""> macOS</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.darwin.arm64">arm64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.darwin.amd64">amd64</a></td><td><img src="docs/assets/os/homebrew.svg" width="16" height="16" alt=""> <a href="https://github.com/dmartsapp/homebrew-tap">Homebrew</a></td></tr>
<tr><td rowspan="3"><img src="docs/assets/os/linux.svg" width="16" height="16" alt=""> Linux</td><td><img src="docs/assets/os/linux.svg" width="16" height="16" alt="">&nbsp;Any&nbsp;distribution</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.amd64">amd64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.arm64">arm64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.arm">arm</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.ppc64le">ppc64le</a></td><td>-</td></tr>
<tr><td><img src="docs/assets/os/redhat.svg" width="16" height="16" alt="">&nbsp;RHEL<br><img src="docs/assets/os/fedora.svg" width="16" height="16" alt="">&nbsp;Fedora<br><img src="docs/assets/os/centos.svg" width="16" height="16" alt="">&nbsp;CentOS<br><img src="docs/assets/os/rocky.svg" width="16" height="16" alt="">&nbsp;Rocky<br><img src="docs/assets/os/almalinux.svg" width="16" height="16" alt="">&nbsp;Alma<br><img src="docs/assets/os/linux.svg" width="16" height="16" alt="">&nbsp;Oracle<br><img src="docs/assets/os/linux.svg" width="16" height="16" alt="">&nbsp;Amazon<br><img src="docs/assets/os/opensuse.svg" width="16" height="16" alt="">&nbsp;openSUSE</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.amd64">amd64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.arm64">arm64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.arm">arm</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.ppc64le">ppc64le</a></td><td><a href="https://shint.dmarts.app/docs/install.html#fedora-rhel-rocky-and-alma-dnf">dnf</a> · <a href="https://shint.dmarts.app/docs/install.html#opensuse-zypper">zypper</a> (<code>.rpm</code>)</td></tr>
<tr><td><img src="docs/assets/os/debian.svg" width="16" height="16" alt="">&nbsp;Debian<br><img src="docs/assets/os/ubuntu.svg" width="16" height="16" alt="">&nbsp;Ubuntu</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.amd64">amd64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.arm64">arm64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.arm">arm</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.ppc64le">ppc64le</a></td><td><a href="https://shint.dmarts.app/docs/install.html#debian-and-ubuntu-apt">apt</a> (<code>.deb</code>)</td></tr>
<tr><td colspan="2"><img src="docs/assets/os/windows.svg" width="16" height="16" alt=""> Windows</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.windows.amd64.exe">amd64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.windows.arm64.exe">arm64</a></td><td>-</td></tr>
<tr><td colspan="2"><img src="docs/assets/os/freebsd.svg" width="16" height="16" alt=""> FreeBSD</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.freebsd.amd64">amd64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.freebsd.arm64">arm64</a></td><td>-</td></tr>
<tr><td colspan="2"><img src="docs/assets/os/openbsd.svg" width="16" height="16" alt=""> OpenBSD</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.openbsd.amd64">amd64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.openbsd.arm64">arm64</a></td><td>-</td></tr>
<tr><td colspan="2"><img src="docs/assets/os/netbsd.svg" width="16" height="16" alt=""> NetBSD</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.netbsd.amd64">amd64</a> · <a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.netbsd.arm64">arm64</a></td><td>-</td></tr>
<tr><td colspan="2"><img src="docs/assets/os/server.svg" width="16" height="16" alt=""> Solaris</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.solaris.amd64">amd64</a></td><td>-</td></tr>
<tr><td colspan="2"><img src="docs/assets/os/illumos.svg" width="16" height="16" alt=""> illumos (OmniOS, SmartOS)</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.illumos.amd64">amd64</a></td><td>-</td></tr>
<tr><td colspan="2"><img src="docs/assets/os/server.svg" width="16" height="16" alt=""> AIX</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.aix.ppc64">ppc64</a></td><td>-</td></tr>
<tr><td colspan="2"><img src="docs/assets/os/android.svg" width="16" height="16" alt=""> Android (Termux)</td><td><a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.android.arm64">arm64</a></td><td>-</td></tr>
</table>

**One command** - macOS and Linux: it picks the best way below for the machine, and puts shint on PATH ([what it does](https://shint.dmarts.app/docs/install.html#one-command))

```bash
curl -fsSL https://shint.dmarts.app/install.sh | sh
```

<img src="docs/assets/os/homebrew.svg" width="16" height="16" alt=""> **Homebrew** - macOS, Linux

```bash
brew install dmartsapp/tap/shint
```

**apt** - add the repository once, then install

<img src="docs/assets/os/debian.svg" width="16" height="16" alt="">&nbsp;Debian, <img src="docs/assets/os/ubuntu.svg" width="16" height="16" alt="">&nbsp;Ubuntu

```bash
sudo install -d -m 0755 /etc/apt/keyrings
curl -fsSL https://pkg.dmarts.app/dmarts.gpg | sudo tee /etc/apt/keyrings/dmarts.gpg >/dev/null
echo "deb [signed-by=/etc/apt/keyrings/dmarts.gpg] https://pkg.dmarts.app/apt stable main" | sudo tee /etc/apt/sources.list.d/dmarts.list
sudo apt update && sudo apt install shint
```

**dnf** - add the repository once, then install

<img src="docs/assets/os/redhat.svg" width="16" height="16" alt="">&nbsp;RHEL, <img src="docs/assets/os/fedora.svg" width="16" height="16" alt="">&nbsp;Fedora, <img src="docs/assets/os/centos.svg" width="16" height="16" alt="">&nbsp;CentOS, <img src="docs/assets/os/rocky.svg" width="16" height="16" alt="">&nbsp;Rocky, <img src="docs/assets/os/almalinux.svg" width="16" height="16" alt="">&nbsp;Alma, <img src="docs/assets/os/linux.svg" width="16" height="16" alt="">&nbsp;Oracle, <img src="docs/assets/os/linux.svg" width="16" height="16" alt="">&nbsp;Amazon

```bash
sudo curl -fsSL -o /etc/yum.repos.d/dmarts.repo https://pkg.dmarts.app/rpm/dmarts.repo
sudo dnf install shint
```

**zypper** - add the repository once, then install

<img src="docs/assets/os/opensuse.svg" width="16" height="16" alt="">&nbsp;openSUSE

```bash
sudo zypper addrepo --refresh https://pkg.dmarts.app/rpm/dmarts.repo
sudo zypper install shint
```

<img src="docs/assets/os/docker.svg" width="16" height="16" alt=""> **Docker** - any system with Docker; the images are linux/amd64 and linux/arm64

```bash
docker run --rm farhansabbir/shint:latest telnet example.com 443
```

<img src="docs/assets/os/go.svg" width="16" height="16" alt=""> **Go** - anywhere Go 1.27.5 or later runs

```bash
go install github.com/dmartsapp/shint/v4@latest
```

**Download a binary** - macOS, Linux, the BSDs, Solaris, illumos, AIX: put your system's file from the table in the URL

```bash
curl -fLo shint https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.amd64
chmod +x shint && ./shint --version
```

**Download a binary** - Windows 10 and later, in PowerShell

```powershell
curl.exe -fLo shint.exe https://github.com/dmartsapp/shint/releases/latest/download/shint.windows.amd64.exe
.\shint.exe --version
```
<!-- end generated: downloads -->

Checksums, signed attestations and how to use each command: the **[documentation](https://shint.dmarts.app/)**, starting with [Install](https://shint.dmarts.app/docs/install.html).

## Which version?

| Line | Newest | Released | Gets |
|---|---|---|---|
| **4.6** | [v4.6.0](https://github.com/dmartsapp/shint/releases/tag/v4.6.0) | 2026-12-24 | every fix, in patch releases | <!-- line v4.6 -->

Older versions get no fixes: move to the newest. What is supported, and until when: [Supported versions](https://shint.dmarts.app/docs/supported-versions.html).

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
