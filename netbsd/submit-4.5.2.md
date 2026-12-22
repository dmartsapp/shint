# Sending shint 4.5.2 to pkgsrc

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
