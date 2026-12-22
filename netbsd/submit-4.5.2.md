# Sending net/shint 4.5.2 to pkgsrc

Two ways in; pick one.

1. **pkgsrc-wip** (the usual first step for a new package): request write access as https://pkgsrc.org/wip/ describes, then add `net/shint` there - the files in `net/shint/` here, as they are - and commit. A pkgsrc developer moves it into pkgsrc proper when it is ready; mail pkgsrc-users@NetBSD.org to ask.
2. **A problem report** in the `pkg` category, at https://www.netbsd.org/support/send-pr.html, with the package attached (`tar czf shint-4.5.2-pkgsrc.tgz -C netbsd/net shint`) and the text below.

**Synopsis:** `New package: net/shint - everyday network checks in one program`

```text
shint (Simple Host INspection Toolkit) does the everyday network checks of
ping, telnet, curl, openssl, nmap and dig in one static program: a TCP
connect, ICMP ping, DNS lookups, a TLS certificate, an HTTP request with its
timing, a port scan, UDP, NTP and listeners to test against. Every command
prints the same one-line format, takes --json, and exits 0 when the check
passed, 1 when it failed and 2 when it was used wrongly.

The attached net/shint uses lang/go/go-module.mk with GO_VERSION_REQD=127
(go.mod asks for Go 1.27.5) and installs the bash, fish and zsh
completions. I am its upstream author and will maintain the package.

Tested on NetBSD 11.1 amd64, with go127-1.27.5 and the pkgsrc tree of
2026-12-22 (f709a3b98):
- pkglint -Wall: Looks fine.
- make package: builds; pkg_add installs; shint telnet / shint dns work

Homepage: https://shint.dmarts.app/
Source: https://github.com/dmartsapp/shint
```
