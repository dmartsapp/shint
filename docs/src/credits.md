---
title: Credits
lead: shint stands on other people's work: the language and libraries it is built with, the tools that check and ship it, the artwork in its docs, and the command-line tools whose ideas it borrows.
description: shint stands on other people's work: the language and libraries it is built with, the tools that check and ship it, the artwork in its docs, and the command-line tools whose ideas it borrows.
section: Project
order: 12
nav: Credits
---

**First, thanks to The Almighty Allah (YHWH), The God of Abraham, Noah, Moses, Jesus and Mohammad, for all praises are to Him alone.**

*The same text is in the repository as [CREDITS.md](https://github.com/dmartsapp/shint/blob/main/CREDITS.md).*

shint stands on other people's work: the language and libraries it is built with, the tools that check and ship it, the artwork in its docs, and the command-line tools whose ideas it borrows. This page names them. Thank you all.

*Last checked: Dec 21, 2026 - v4.6.0.*

## People

- **My parents**, for everything that came before any of this.
- **My wife and our kids**, for the evenings and weekends shint took, and for putting up with them.
- **My teams at every company I have worked in** - the outages we chased together are where the everyday checks in shint come from.
- **Shipla, Samia, Ashfaq, Kamrul, Saif Zahur, Alamgir Shahjahan, Arif Rahim and Asfara** - my friends, who were there in shint's first days. Some of you were the spark, some of you nodded patiently while I explained why a port can be "open|filtered", and all of you heard "sorry, can't make it tonight, one more bug" far more often than any friend should. You kept inviting me anyway. I cherish every one of you - and the next hangout is on me, no excuses.
- **[@littfed](https://github.com/littfed)** - `shint dns` answers from the hosts file and `localhost` before asking a DNS server ([#64](https://github.com/dmartsapp/shint/issues/64), [PR #66](https://github.com/dmartsapp/shint/pull/66)), in v4.2.2.
- **ChatGPT, Claude and Gemini**, whose outside security reviews found the escaping, credential, redirect and body-size problems fixed in v4.3.0, v4.4.0 and v4.6.0 ([#98](https://github.com/dmartsapp/shint/issues/98), [#99](https://github.com/dmartsapp/shint/issues/99), [#100](https://github.com/dmartsapp/shint/issues/100), [#101](https://github.com/dmartsapp/shint/issues/101), [#102](https://github.com/dmartsapp/shint/issues/102), [#103](https://github.com/dmartsapp/shint/issues/103)).
- **Everyone who runs a platform test** and sends the result - see [Help wanted](help-wanted.md).

## Built with

Everything here is compiled into the shint binary.

| What | Used for | Licence |
|---|---|---|
| [Go](https://go.dev) and its standard library | the language, the compiler, and most of what shint does: sockets, TLS, HTTP, DNS parsing, JSON | BSD-3-Clause |
| [go-net](https://github.com/dmartsapp/go-net) | ping, telnet, udp, web, dns, speed, and reading interfaces, routes and neighbours (my own modules, split out of shint) | MIT |
| [spf13/cobra](https://github.com/spf13/cobra) | the commands, flags and help | Apache-2.0 |
| [spf13/pflag](https://github.com/spf13/pflag) | GNU-style flags, under cobra | BSD-3-Clause |
| [inconshreveable/mousetrap](https://github.com/inconshreveable/mousetrap) | on Windows, telling a double-click from a terminal, under cobra | Apache-2.0 |
| [golang.org/x/net](https://pkg.go.dev/golang.org/x/net) | ICMP for ping, and the IPv4/IPv6 socket options | BSD-3-Clause |
| [golang.org/x/sys](https://pkg.go.dev/golang.org/x/sys) | system calls Go's standard library does not expose: socket tables, routes, free space and direct I/O for `disk` | BSD-3-Clause |

The container images are built on Google's [distroless](https://github.com/GoogleContainerTools/distroless) `static-debian12` (Apache-2.0), and the source build in the `Dockerfile` on the official [golang](https://hub.docker.com/_/golang) Alpine image.

## Checked and shipped with

None of these is in the binary; they keep it honest and get it to you.

- **Checking the code:** [golangci-lint](https://golangci-lint.run) with [gosec](https://github.com/securego/gosec), [govulncheck](https://go.dev/doc/security/vuln/), Go's own fuzzing, [CodeQL](https://codeql.github.com), [ShellCheck](https://www.shellcheck.net), [hadolint](https://github.com/hadolint/hadolint) and [actionlint](https://github.com/rhysd/actionlint).
- **The project's health:** [OpenSSF Scorecard](https://scorecard.dev) and [Dependabot](https://docs.github.com/code-security/dependabot).
- **Building and releasing:** [GitHub Actions](https://github.com/features/actions) - `actions/checkout`, `setup-go`, `upload-artifact`, `download-artifact` and `attest` - with [Docker Buildx](https://github.com/docker/buildx) and Docker's `login` and `build-push` actions, [Syft](https://github.com/anchore/syft) for the SBOMs, [GitHub artifact attestations](https://docs.github.com/actions/security-for-github-actions/using-artifact-attestations) for the signatures, and [peter-evans/create-issue-from-file](https://github.com/peter-evans/create-issue-from-file) for the daily vulnerability report.
- **Packages:** `dpkg-deb` and `apt-ftparchive` for the `.deb` repository, `rpmbuild` and [createrepo_c](https://github.com/rpm-software-management/createrepo_c) for the `.rpm` one, GnuPG to sign both, [Homebrew](https://brew.sh) for the tap, and [Komac](https://github.com/russellbanks/Komac) for the winget manifests.
- **Hosting:** [GitHub](https://github.com) for the code, issues, releases and Pages (the docs and pkg.dmarts.app), [Docker Hub](https://hub.docker.com) and the GitHub Container Registry for the images.
- **Everything else:** [Python](https://www.python.org) for the build, docs and test scripts (standard library only), [jq](https://jqlang.org), and the [GitHub CLI](https://cli.github.com).
- **Testing on other systems:** virtual machines running FreeBSD, NetBSD, OpenBSD, Oracle Solaris, OmniOS (illumos), Debian, Windows and Linux on arm64.

## Visuals

| What | From | Licence |
|---|---|---|
| The shint and dmartsapp logos, the social card and the colours | my own design, drawn in [Affinity Designer 2](https://affinity.serif.com); the hexagon takes its shape from a beehive's cells, which fill a space with the least material | MIT, with the logo as the README says |
| Icons for Apple, FreeBSD, NetBSD, OpenBSD, Android, Debian, Ubuntu, Red Hat, Fedora, Rocky Linux, openSUSE, Homebrew, Docker and Go | [Simple Icons](https://simpleicons.org) 16.41.0, in each brand's own colour | CC0 1.0; Android CC BY 3.0 (the Android robot is reproduced or modified from work created and shared by Google); Debian CC BY-SA 3.0 (the Debian Open Use Logo, copyright Software in the Public Interest, Inc.); Rocky Linux CC BY-SA 4.0 (the Rocky Linux Foundation); Fedora under the [Fedora brand guidelines](https://docs.fedoraproject.org/en-US/project/brand/) |
| Tux, and the Windows, CentOS and AlmaLinux logos | [Devicon](https://devicon.dev) 2.18.0 - Tux by Larry Ewing, drawn with [The GIMP](https://www.gimp.org) | MIT |
| The illumos phoenix | the [illumos](https://illumos.org) project's logo, without the wordmark | the illumos project's |
| The server icon (Solaris, AIX: Oracle and IBM do not allow their logos to be used without permission) | [Lucide](https://lucide.dev) 1.94.0 | ISC |
| The README's demo recording | [VHS](https://github.com/charmbracelet/vhs) by Charm | MIT |

The logos are trademarks of their owners, used only to name the systems shint is built for. Each file's source is in [`docs/assets/os/README.md`](https://github.com/dmartsapp/shint/blob/main/docs/assets/os/README.md). The docs site's pages, charts and scripts are hand-written, with no framework or chart library, and use the system's own fonts.

## Inspired by

shint is a small, everyday version of tools that do each job in full. Where it borrows an idea, it says so in its docs:

- **[nmap](https://nmap.org)** - the port scan, and UDP's three answers: `open`, `closed` and `open|filtered`.
- **[fping](https://fping.org)** - one exit status that gives the verdict on every check in a run.
- **[dig](https://www.isc.org/bind/)** (ISC BIND) - `dns` writes records the way dig does, and `rdns` is `dig -x`.
- **[iperf3](https://github.com/esnet/iperf)** (ESnet) - `speed`'s streams, reverse and UDP tests, and its default port, 5201.
- **[fio](https://github.com/axboe/fio)** (Jens Axboe) - `disk`'s direct I/O, its random and sequential patterns, and latency as percentiles.
- **[curl](https://curl.se)** - `web`, and `--timing`'s split of where the time went (`curl -w`).
- **[OpenSSL](https://www.openssl.org)** - `tls` is `openssl s_client` and `openssl x509 -noout -dates` in one command.
- **[iproute2](https://wiki.linuxfoundation.org/networking/iproute2)** - the names `ip`, `ip route`, `ip arp` and `ss`.
- **A beehive** - the hexagon in the shint and dmartsapp logos, for its strength and stability.
- **Drax, in *Avengers: Infinity War*** - on Titan, Tony Stark asks "Who's Gamora?" and Drax answers "Why is Gamora?" The README's **[Why is shint?](https://github.com/dmartsapp/shint#why-is-shint)** is his.
- **ping, telnet, netcat, sntp, ipcalc and wakeonlan** - the everyday checks shint puts in one binary; the [home page](https://shint.dmarts.app/) lists each one beside the shint command that replaces it.

Missing someone? [Open an issue](https://github.com/dmartsapp/shint/issues/new) or write to farhansabbir@dmarts.app.
