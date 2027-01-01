---
title: Distribution channels
lead: Every way shint reaches people, how each one gets a new release, how to check it did, and what to do when it did not.
description: Every way shint reaches people, how each one gets a new release, how to check it did, and what to do when it did not.
section: Project
order: 4
nav: Distribution channels
---

Every way shint reaches people, how each one gets a new release, how to check it did, and what to do when it did not. The release jobs themselves - what each runs, its credentials, how to replace a key - are in the documentation's [CI and release pipelines](https://shint.dmarts.app/docs/tech-ci.html), versioned with the code; this page is the part that changes between releases: where each channel stands, and the steps around it. For packaging shint yourself, see [Packaging shint](packaging-shint.md).

## The channels

As of 2026-12-31.

| Channel | People run | A release gets there | State |
|---|---|---|---|
| GitHub release | download `shint.<os>.<arch>` | the release run, at the second gate | live |
| One command (`install.sh`) | `curl -fsSL https://shint.dmarts.app/install.sh \| sh` | served from `main`; it always installs the latest release | from v4.6.0 (live when `main` moves on 2026-12-24) |
| Homebrew | `brew install dmartsapp/tap/shint` | the `homebrew` job pushes the formula to [dmartsapp/homebrew-tap](https://github.com/dmartsapp/homebrew-tap) | live |
| apt, dnf, zypper | `apt install shint`, `dnf install shint`, `zypper install shint` from [pkg.dmarts.app](https://pkg.dmarts.app) | the `linux-packages` job rewrites [dmartsapp/packages](https://github.com/dmartsapp/packages) | live |
| Docker | `ghcr.io/dmartsapp/shint`, `docker.io/farhansabbir/shint` | pushed by digest during the build, tagged by `ghcr-tags` and `docker-hub-tags` after the second gate | live |
| Go | `go install github.com/dmartsapp/shint/v4@latest` | the Go module proxy, from the tag | live |
| winget | `winget install dmartsapp.shint` | the `winget` job opens a pull request on [microsoft/winget-pkgs](https://github.com/microsoft/winget-pkgs); Microsoft merges it | live since 2026-12-31 ([#504260](https://github.com/microsoft/winget-pkgs/pull/504260), v4.4.0); the release run submits each version from v4.6.1 |
| FreeBSD ports | `pkg install shint` | a port update, sent by me on FreeBSD's Bugzilla; FreeBSD's builders make the packages | v4.5.2 submitted 2026-12-22 as [bug 302374](https://bugs.freebsd.org/bugzilla/show_bug.cgi?id=302374), in review |
| OpenBSD ports | `pkg_add shint` | a port update, sent by me to ports@openbsd.org | waiting for OpenBSD's Go to reach 1.27.5 |
| NetBSD pkgsrc | `pkgin install shint` | a package update in pkgsrc | package ready at v4.5.2, not submitted yet |
| Our own BSD repositories | `pkg install shint`, `pkg_add shint` from pkg.dmarts.app | planned: a release job, like apt's | [#156](https://github.com/dmartsapp/shint/issues/156), v4.7.0 |
| The manual page | `man shint` | planned: from the binary (`shint man`), installed by every package | [#157](https://github.com/dmartsapp/shint/issues/157), v4.7.0 |
| Scoop | - | planned | see the [roadmap](https://github.com/dmartsapp/shint/blob/main/ROADMAP.md) |

The project's own channels follow the release by themselves. The official BSD channels and winget are run by their projects: they build or check shint their way, on their schedule, and accept a new version only when one of their people does.

## Each release

After the second gate, once the run says the release is out, check every channel - on any machine with `gh`, `curl` and `python3`; set `V` to the release:

```bash
V=4.6.0
echo "GitHub assets: $(gh release view v$V --repo dmartsapp/shint --json assets -q '.assets|length')"
echo "Homebrew:      $(gh api repos/dmartsapp/homebrew-tap/contents/Formula/shint.rb --jq .content | base64 -d | grep -m1 -o 'download/v[0-9.]*')"
echo "apt:           $(curl -fsSL https://pkg.dmarts.app/apt/dists/stable/main/binary-amd64/Packages | grep '^Version' | sort -uV | tail -1)"
echo "dnf, zypper:   $(curl -fsSL "https://pkg.dmarts.app/rpm/$(curl -fsSL https://pkg.dmarts.app/rpm/repodata/repomd.xml | grep -o 'repodata/[a-z0-9]*-primary.xml.gz' | head -1)" | gunzip | grep -o 'ver="[0-9.]*"' | sort -uV | tail -1)"
T=$(curl -fsSL "https://ghcr.io/token?scope=repository:dmartsapp/shint:pull" | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
echo "GHCR:          $(curl -fsSL -H "Authorization: Bearer $T" https://ghcr.io/v2/dmartsapp/shint/tags/list | grep -o "\"v$V\"")"
echo "Docker Hub:    $(curl -fsS -o /dev/null -w '%{http_code}' "https://hub.docker.com/v2/repositories/farhansabbir/shint/tags/$V")"
echo "Go proxy:      $(curl -fsSL https://proxy.golang.org/github.com/dmartsapp/shint/v4/@latest | grep -o '"Version":"[^"]*"')"
echo "install.sh:    $(curl -fsSL https://shint.dmarts.app/install.sh | sh -s -- --dry-run 2>&1 | grep -m1 'installing')"
echo "winget:        $(gh pr list --repo microsoft/winget-pkgs --search "dmartsapp.shint $V" --state all --json number,state -q '.[] | "#\(.number) \(.state)"')"
```

Each line should show the release: 58 assets (from v4.6.0: with the assurance report), `download/v$V`, `Version: $V`, `ver="$V"`, `"v$V"`, `200`, `"Version":"v$V"` (the Go proxy can take a few minutes), an `installing ...` line once `make release` has moved `main`, and a winget pull request, open or merged.

Then, for each official BSD channel whose port is in, send the update (below), and add the release's row to [Supported versions](supported-versions.md).

**When a channel did not follow:** the run's failure issue and the Slack message name the job. Re-run that job on its own: the release is already out, and each publishing job builds nothing, so a re-run only publishes. Each job's section in [CI and release pipelines](https://shint.dmarts.app/docs/tech-ci.html) has the same steps by hand, for when GitHub Actions itself is the problem. A channel that is late is not a reason to pull a release.

## The official BSD channels

FreeBSD, OpenBSD and NetBSD build their packages from source, with their own Go, and each project reviews a new port before it is in. So a port is written once, for the version it starts at, and then gets an update for every release - sent by me, as the port's maintainer.

| | FreeBSD | OpenBSD | NetBSD |
|---|---|---|---|
| Where | the ports tree, `net/shint` | the ports tree, `net/shint` | pkgsrc, `net/shint` (first in pkgsrc-wip) |
| Built with | `USES=go:modules`, the module from the Go proxy | `MODULES=lang/go`, its modules listed in the port | `go-module.mk`, its modules listed in the package |
| The Go it needs | `go.mod` asks for Go 1.27.5: FreeBSD has `go127` 1.27.5 | 8.0 has Go 1.27.1, -current 1.27.3 (2026-12-22): too old | `go127` 1.27.5 |
| Send a new port | a report on [bugs.freebsd.org](https://bugs.freebsd.org/bugzilla/), *Ports & Packages > Individual Port(s)*, titled `[NEW PORT] net/shint: ...`, with the `git format-patch` attached | a mail to ports@openbsd.org with the port as a tarball | a request for pkgsrc-wip access, then the package in pkgsrc-wip; a pkgsrc developer moves it into pkgsrc |
| Send an update | a report titled `net/shint: Update to X.Y.Z`, the patch attached; a committer commits it, and from the port's maintainer it waits for no one else's approval | a diff to ports@openbsd.org | an update in pkgsrc-wip, or a problem report once in pkgsrc |
| Reaches users | the next package build: the `latest` packages in days, `quarterly` at the next branch | new ports go into -current; a release's packages get it at the next OpenBSD release | the next quarterly pkgsrc branch |

**Every update is tested before it is sent**, on the lab machine of that system: the port builds and installs, its checks pass (FreeBSD: `portlint -AC`, `make stage stage-qa check-plist package`), and the installed `shint` runs. The ports' files and each submission are kept on the `packaging/bsd-ports` branch of the shint repository.

Where each stands:

- **FreeBSD:** `net/shint` at v4.5.2 builds, packages and installs on FreeBSD 14.4 (2026-12-22): `portlint` finds nothing, the QA and packing-list checks pass, and the package holds the binary and the bash, fish and zsh completions. Submitted 2026-12-22 as [bug 302374](https://bugs.freebsd.org/bugzilla/show_bug.cgi?id=302374); then the update to v4.6.0 (on the same report if it is not committed by then).
- **NetBSD:** `net/shint` at v4.5.2 builds, packages and installs on NetBSD 11.1 with pkgsrc of 2026-12-22: `pkglint -Wall` finds nothing, and the package holds the binary and the three completions. To send to pkgsrc-wip; then update to v4.6.0.
- **OpenBSD:** waits. Ports are built with OpenBSD's own Go, which is older than the 1.27.5 `go.mod` asks for, and `go.mod` stays there for the security fixes in 1.27.4 and 1.27.5. When OpenBSD's `lang/go` reaches 1.27.5, the port is written and tested like the other two. Until then OpenBSD users have the release binary - and, from v4.7.0, our own package repository ([#156](https://github.com/dmartsapp/shint/issues/156)), which carries the release's binary and so does not depend on OpenBSD's Go.

## Changing a channel

A new channel, or a change to how one is published, is a change to the release pipeline: it gets its own issue, labelled `pipeline`, in a milestone - the freeze from v4.6.0. The install docs, the README's table and the release notes come from `.github/scripts/downloads.py`, so a channel that people should see is added there; see [Changing something](https://shint.dmarts.app/docs/tech-release.html#changing-something-where-to-edit-and-what-follows). Then this page.
