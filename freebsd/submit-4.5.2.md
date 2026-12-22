# The FreeBSD Bugzilla report for net/shint 4.5.2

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
