---
title: The shint project
lead: shint is the network checks you run every day, in one small program: ports, ping, HTTP, TLS certificates, DNS, sockets, throughput and disks.
description: shint is the network checks you run every day, in one small program: ports, ping, HTTP, TLS certificates, DNS, sockets, throughput and disks.
section: Project
order: 0
nav: About the project
---

:::html
<p align="center"><img src="assets/project/shint-logo.svg" alt="shint logo: a white hexagon with a green &gt;_ prompt" width="140"></p>
:::


shint is the network checks you run every day, in one small program: ports, ping, HTTP, TLS certificates, DNS, sockets, throughput and disks. One file for Linux, macOS, Windows and the BSDs, with JSON output, and it never asks for root.

**These pages are for what changes between releases.** The rest of this site is the reference for the released version: every command, flag and output, installation, and how the project is built and released, checked at every release - so these pages never repeat it. Here you find what moves faster, or serves other readers:

| Page | For |
|---|---|
| [Known issues](known-issues.md) | Bugs in the current release, and how to work around them until the fix ships |
| [shint in CI and automation](shint-in-ci-and-automation.md) | GitHub Actions, GitLab CI, Kubernetes, Docker, cron and Ansible |
| [Distribution channels](distribution-channels.md) | Every way shint reaches people - the project's own and the official BSD channels - where each stands, and checking each one after a release |
| [Packaging shint](packaging-shint.md) | Package maintainers: where shint is packaged, building and verifying a release |
| [Logo and name](logo-and-name.md) | The logo files and colours, and how you may use them |
| [Colour palette](colour-palette.md) | dmartsapp's colours, worked out from the name, and the checks they pass; the organisation's avatar uses them |
| [Supported versions](supported-versions.md) | Which releases get fixes now and over the next year, as a timeline with the Go under each |
| [Decisions](decisions.md) | The major decisions, when they were made, and why |
| [Module history](module-history.md) | Which commands and libraries came in, and in which release |
| [Help wanted](help-wanted.md) | Machines, hardware and funding for shint and go-net: AIX, Solaris, illumos, other CPUs, Fibre Channel and SAS storage, NICs with LACP |
| [Git, according to shint (free book)](git-book.md) | My free book: Git, Make, GitHub Actions and the cloud in simple words and pictures, with CKA and CKS mock exams; errata |
| [Credits](credits.md) | The people, the tools, the artwork and the ideas behind shint |

## Quick links

- [Documentation](https://shint.dmarts.app/) and [installation](https://shint.dmarts.app/docs/install.html)
- [Latest release](https://github.com/dmartsapp/shint/releases/latest) and the [changelog](https://github.com/dmartsapp/shint/blob/main/CHANGELOG.md)
- [Roadmap](https://github.com/dmartsapp/shint/blob/main/ROADMAP.md): new features every three months, fixes as soon as they are ready
- [Discussions](https://github.com/dmartsapp/shint/discussions) for questions and ideas, [issues](https://github.com/dmartsapp/shint/issues) for bugs
- [Security policy](https://github.com/dmartsapp/shint/blob/main/SECURITY.md): report a vulnerability privately, not in an issue

Until December 2026 these pages were the GitHub wiki. To suggest a change, start a [discussion](https://github.com/dmartsapp/shint/discussions).
