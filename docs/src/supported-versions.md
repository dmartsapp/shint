---
title: Supported versions
lead: Which shint releases get fixes, now and over the next year.
description: Which shint releases get fixes, now and over the next year.
section: Project
order: 7
nav: Supported versions
---

Which shint releases get fixes, now and over the next year. The rules are in the [security policy](https://github.com/dmartsapp/shint/blob/main/SECURITY.md#supported-versions) and on the [Security](https://shint.dmarts.app/docs/security.html#supported-versions) page; this page shows what they mean today, and is updated at every release.

## Right now

| Release | Gets |
|---|---|
| The newest: **v4.6.0**, released Dec 24, 2026 | every fix, in patch releases |
| v4.5.2 and older | nothing: move to the [latest release](https://github.com/dmartsapp/shint/releases/latest) |

**Next change: v4.7.0**, planned for the end of March 2027. From then on the minor before the newest is patched too: v4.6 gets hotfixes and security fixes until v4.8.0.

## The timeline

Read each row left to right. A solid bar is **SUPPORTED: every fix**; an outlined bar is **SUPPORTED: hotfixes and security fixes only**; a hatched bar is **NOT SUPPORTED** - upgrade. The rows at the bottom are the Go each minor is built with, and how long Go itself patches it.

:::html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/project/support-timeline-dark.svg">
  <img alt="An example timeline of supported versions, with planned dates. v4.6 is released on Dec 24, 2026 and gets every fix until v4.7.0 on Mar 31, 2027; then hotfixes and security fixes only until v4.8.0 on Jun 30, 2027; then it is not supported. Each later minor follows the same pattern, three months behind the one before; v4.8, the last v4 minor, is patched until v5.1.0. v4.5 and older are not supported from Dec 24. Below, the Go each minor is built with: v4.6 on Go 1.27, which gets security fixes until Go 1.29 in about August 2027 - after v4.6's support ends - so a v4.6.x hotfix always has a patched Go 1.27.x to build with." src="assets/project/support-timeline-light.svg">
</picture>
:::

The dates are planned: a [break](https://shint.dmarts.app/docs/tech-release.html#branches-and-cadence) or a late Go release moves them, and the rules decide. The picture is drawn by `docs/support-timeline.py` in the repository, from the dates at its top.

## The rules, in short

1. **One minor back, never more** - about six months of fixes for each minor. Across a major, v4.8 is patched until v5.1.0.
2. **Hotfixes and security fixes only** - a serious bug, or a vulnerability shint reaches, including one fixed by a Go release or a dependency update.
3. **On its own Go** - v4.6.x stays on Go 1.27.x. Go patches each of its releases for about a year, longer than a minor is supported, so the older minor's Go is always still patched.
4. **Newest first** - a fix goes into the newest line first, then into the older one, so an upgrade never brings an old bug back.
5. **Carried over, not rewritten** - a fix that would need rewriting for the older code is not backported; upgrading is the answer.

Why: [Decisions](decisions.md), 2026-12-19.
