# net/shint in the FreeBSD ports tree

## Next steps

Where it stands (2026-12-22): submitted as [bug 302374](https://bugs.freebsd.org/bugzilla/show_bug.cgi?id=302374), v4.5.2, waiting for review. To do on it: the Bugzilla account's email to farhansabbir@dmarts.app (the port's MAINTAINER; Preferences, Account Information), a comment correcting "shine" in the description to "shint", and the attachment marked as a patch (Details, Edit details).

- [x] **1. Ask for a Bugzilla account** - the request below ([The account request](#the-account-request)). Wait for the reply.
- [x] **2. When the account exists:** file the report (done 2026-12-22: [302374](https://bugs.freebsd.org/bugzilla/show_bug.cgi?id=302374)) - [The report](#the-report): the fields, the text, and `net-shint-4.5.2.patch` attached, all as they are.
- [ ] **3. While it is reviewed:** answer on the report. A committer may ask for changes, or for a `poudriere testport` log (a clean build in a jail of each supported release); for either, ask Claude to redo the change or the run on the lab machine, and attach the result as a new patch or log. The review can take weeks: nothing to do until the report changes (Bugzilla mails you).
- [ ] **4. When it is committed:** note the commit on the report; check that `pkg install shint` works on a machine once the `latest` packages are rebuilt (a few days), then tick FreeBSD in [Distribution channels](https://github.com/dmartsapp/shint/wiki/Distribution-channels).
- [ ] **5. Then, v4.6.0:** the update below ([Updating the port](#updating-the-port)), as a report titled `net/shint: Update to 4.6.0`. If 302374 is not committed by then, attach the 4.6.0 patch to 302374 instead and mark the 4.5.2 one obsolete.

From then on, every release: the update, as in step 5.

## The account request

The mail - send it from the address the account should have:

```text
Subject: Bugzilla account request: submitting a new port, net/shint

Hi,

I'd like a FreeBSD Bugzilla account so I can submit a new port.

I'm Farhan Sabbir Siddique, the author of shint
(https://github.com/dmartsapp/shint), a command-line tool for everyday
network checks (TCP connect, ping, DNS, TLS, HTTP) that I have been
developing for a few years. It already runs on FreeBSD, and I have
prepared a port, net/shint, which builds and installs cleanly on
FreeBSD 14.4: portlint, stage-qa and check-plist all pass. I plan to
submit it as a new-port report and maintain it.

Please create the account for farhansabbir@dmarts.app.

If you need anything else from me first, please let me know.

Thanks,
Farhan Sabbir Siddique
https://shint.dmarts.app/
```

## The report

At https://bugs.freebsd.org/bugzilla/enter_bug.cgi?product=Ports%20%26%20Packages, signed in:

- **Component:** Individual Port(s)
- **Version:** Latest
- **Summary:** `[NEW PORT] net/shint: Everyday network checks in one program`
- **URL:** https://shint.dmarts.app/
- **Attachment:** `net-shint-4.5.2.patch` (check "patch")

**Description:**

```text
shint (Simple Host INspection Toolkit) does the everyday network checks of
ping, telnet, curl, openssl, nmap and dig in one static program: a TCP
connect, ICMP ping, DNS lookups, a TLS certificate, an HTTP request with its
timing, a port scan, UDP, NTP and listeners to test against. Every command
prints the same one-line format, takes --json, and exits 0 when the check
passed, 1 when it failed and 2 when it was used wrongly. No root, no
configuration file, no telemetry.

The attached patch adds net/shint (USES=go:modules, GO_MODULE, the bash,
fish and zsh completions). I am its upstream author and will maintain the
port.

Tested on FreeBSD 14.4-RELEASE amd64:
- portlint -AC: looks fine
- make stage stage-qa check-plist package: no issues
- pkg add, then shint telnet / shint dns: working

WWW: https://shint.dmarts.app/
Source: https://github.com/dmartsapp/shint
```

## Updating the port

For each release, on the FreeBSD lab machine (Claude can do all of it; the steps and the test are in the [README](../README.md#testing-a-freebsd-port)):

1. In `net/shint/Makefile`, set `DISTVERSION` to the release (`4.6.0`).
2. `make makesum` - a new `distinfo`.
3. Test: `make stage stage-qa check-plist package`, `portlint -AC`, `pkg add` the package, run `shint --version`.
4. `git format-patch` against the ports tree, kept here as `freebsd/net-shint-X.Y.Z.patch`, with the files in `freebsd/net/shint/` updated.
5. A report at the same place: **Summary** `net/shint: Update to X.Y.Z`, the patch attached, and in the text the release's link (`https://github.com/dmartsapp/shint/releases/tag/vX.Y.Z`) and what was tested. Being the port's maintainer, it needs no one else's approval; a committer commits it.

From v4.7.0 the port also installs the manual page ([#157](https://github.com/dmartsapp/shint/issues/157)): one more line in `post-install` and `PLIST_FILES`, tested the same way.
