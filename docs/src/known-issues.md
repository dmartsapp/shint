---
title: Known issues
lead: Bugs in the current release that are confirmed and not yet fixed, with a way around each until the fix ships.
description: Bugs in the current release that are confirmed and not yet fixed, with a way around each until the fix ships.
section: Project
order: 1
nav: Known issues
---

Bugs in the current release that are confirmed and not yet fixed, with a way around each until the fix ships. Fixes come out in patch releases as soon as they are ready; each entry links to its issue and is removed when the fix is released. Permanent limits - what shint does not do by design - are in [Limitations](https://shint.dmarts.app/docs/limitations.html), not here.

Found something that is not listed? Check the [open issues](https://github.com/dmartsapp/shint/issues), then [open one](https://github.com/dmartsapp/shint/issues/new). A security problem goes to the [security policy](https://github.com/dmartsapp/shint/blob/main/SECURITY.md) instead.

*Last checked: Dec 24, 2026 - v4.6.0, the current release.*

## `web`: bytes sent can read 0 on a busy machine ([#159](https://github.com/dmartsapp/shint/issues/159))

**What you see.** Now and then `shint web` reports `0` bytes sent (or fewer than were sent) for a request that did go out - in the text output, in `--json` and in `--timing`. It is rare, and more likely on a loaded machine. The response, the status, the bytes received and the exit code are right; only the sent count is wrong.

**Why.** go-net's web module counted a request's bytes after the write returned, and the server's answer could arrive before that count ([go-net#17](https://github.com/dmartsapp/go-net/issues/17)). It is fixed in go-net web v0.3.2; v4.6.0 was built with v0.3.1.

**Until it is fixed** (in v4.7.0, or a v4.6.x patch if one comes first):

- If the bytes sent matter, run the same check again: a second run counts them right.
