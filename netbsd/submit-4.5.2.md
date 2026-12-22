# shint in pkgsrc

## Next steps

Where it stands (2026-12-22): the package is written and tested at v4.5.2 on NetBSD 11.1; nothing is sent. Next: step 1, the access request.

- [ ] **1. Make the pkgsrc-wip key and ask for access** - [1. Ask for pkgsrc-wip access](#1-ask-for-pkgsrc-wip-access): the `ssh-keygen` line, then the mail with the `.pub` attached. Wait for the reply.
- [ ] **2. When access is given:** add the package to wip and push - [2. Add it to pkgsrc-wip](#2-add-it-to-pkgsrc-wip). Claude can check it builds against that day's pkgsrc on the lab machine first.
- [ ] **3. Subscribe to tech-pkg@NetBSD.org**, then ask for review and import - [3. Ask for review and import](#3-ask-for-review-and-import).
- [ ] **4. While it is reviewed:** answer on tech-pkg. For a requested change, ask Claude to make and test it, then commit it to `wip/shint` and push.
- [ ] **5. When it is imported** as `net/shint`: `pkgin install shint` works once the next binary packages are built (for a NetBSD release, from the next quarterly branch); tick NetBSD in [Distribution channels](https://github.com/dmartsapp/shint/wiki/Distribution-channels).
- [ ] **6. Then, v4.6.0:** [Updating the package](#updating-the-package).

From then on, every release: the update, as in step 6.


The pkgsrc guide's way for someone who is not a NetBSD developer ([Submitting and Committing](https://www.netbsd.org/docs/pkgsrc/submit.html), 23.2): the package goes into pkgsrc-wip first, then a pkgsrc developer imports it into pkgsrc. Read 2026-12-22 from that guide and https://pkgsrc.org/wip/.

## 1. Ask for pkgsrc-wip access

pkgsrc-wip asks for a key of its own, RSA 2048, with a passphrase:

```sh
ssh-keygen -b 2048 -t rsa -f ~/.ssh/pkgsrc-wip-id_rsa
```

Then mail Thomas Klausner, wiz@NetBSD.org, with `~/.ssh/pkgsrc-wip-id_rsa.pub` attached (the public half only):

```text
Subject: pkgsrc-wip access request: farhansabbir

Hi Thomas,

I'd like write access to pkgsrc-wip, to add a package for shint
(https://github.com/dmartsapp/shint), a command-line tool for everyday
network checks (TCP connect, ping, DNS, TLS, HTTP) that I write.

The package, net/shint, uses lang/go/go-module.mk with GO_VERSION_REQD=127
and is tested on NetBSD 11.1 amd64: pkglint -Wall finds nothing, and it
builds, installs with pkg_add and runs. I would keep it up to date with
each release.

- Suggested user name: farhansabbir
- Public SSH key: attached (pkgsrc-wip-id_rsa.pub)

Thanks,
Farhan Sabbir Siddique
https://shint.dmarts.app/
```

## 2. Add it to pkgsrc-wip

Once the account exists, in a pkgsrc tree (`git clone --depth 1 https://github.com/NetBSD/pkgsrc.git`):

```sh
cd pkgsrc
GIT_SSH_COMMAND='ssh -i ~/.ssh/pkgsrc-wip-id_rsa' git clone farhansabbir@wip.pkgsrc.org:/pkgsrc-wip.git wip
cp -R /path/to/packaging/bsd-ports/netbsd/net/shint wip/shint
cd wip/shint && pkglint -Wall && make package    # as tested; see the README
cd .. && git add shint && git commit -F shint/COMMIT_MSG
GIT_SSH_COMMAND='ssh -i ~/.ssh/pkgsrc-wip-id_rsa' git push
```

The package keeps `CATEGORIES= net`: in pkgsrc proper it becomes `net/shint`.

## 3. Ask for review and import

Mail tech-pkg@NetBSD.org (subscribe first):

```text
Subject: Review and import request: wip/shint (shint-4.5.2)

Hi,

wip/shint is ready for review and, I hope, import as net/shint.

shint (https://shint.dmarts.app/) is a command-line tool for everyday
network checks - TCP connect, ping, DNS, TLS, HTTP, port scans, NTP -
in one program, with one output format and --json on every command.
I write it, and will keep the package up to date.

It uses lang/go/go-module.mk (GO_VERSION_REQD=127) and installs the
bash, fish and zsh completions. Tested on NetBSD 11.1 amd64 with pkgsrc
of 2026-12-22: pkglint -Wall finds nothing; make package, pkg_add and
running it work. COMMIT_MSG is in the package.

Thanks,
Farhan Sabbir Siddique
```

The guide also lists a problem report in category `pkg` (https://www.NetBSD.org/cgi-bin/sendpr.cgi?gndb=netbsd, no login), with the package name and version in the synopsis - as a follow-up, not instead of wip.

## Updating the package

For each release, on the NetBSD lab machine (Claude can do all of it; the steps are in the [README](../README.md#testing-the-pkgsrc-package)):

1. In `net/shint/Makefile`, set `DISTNAME` to `shint-X.Y.Z`.
2. `make NO_CHECKSUM=yes fetch show-go-modules` - the new `go-modules.mk` - then `make makesum` for `distinfo`.
3. Test: `make package`, `pkglint -Wall`, `pkg_add` it, run `shint --version`. Update `COMMIT_MSG` to `net/shint: update to X.Y.Z` with what changed.
4. Send it: while the package is still in wip, commit it to `wip/shint` and push; once it is in pkgsrc, mail tech-pkg@NetBSD.org with the diff (or send a problem report in category `pkg`, synopsis `net/shint: update to X.Y.Z`), as committing to pkgsrc itself takes a developer.

From v4.7.0 the package also installs the manual page ([#157](https://github.com/dmartsapp/shint/issues/157)): one more line in `post-install` and `PLIST`, tested the same way.
