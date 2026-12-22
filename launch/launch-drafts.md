# shint launch drafts (for after v4.6.0 is released)

Order: release v4.6.0 -> awesome-go PR -> Show HN a few days later (Tue-Thu, 8-10am US Eastern; stay for comments).
Before posting: check the README badges (pkg.go.dev, coverage) and https://shint.dmarts.app/docs/tech-coverage.html load on main.
If `speed` (#118) made it into v4.6.0, mention it in the post.

## awesome-go (one PR, one item; section: Software Packages > DevOps Tools, alphabetical - check the section first)

- [shint](https://github.com/dmartsapp/shint) - Cross-platform CLI for everyday network and disk checks: port, ping, HTTP, TLS, DNS, NTP, port scans and disk IOPS, with one output format and JSON.

PR form links:
- Forge link: https://github.com/dmartsapp/shint
- pkg.go.dev: https://pkg.go.dev/github.com/dmartsapp/shint/v4
- Coverage: https://shint.dmarts.app/docs/tech-coverage.html (own report; if reviewers want Codecov/Coveralls, the maintainer signs in there once)

## Show HN

Title: Show HN: Shint – port, ping, HTTP, TLS, DNS and disk checks in one Go binary

shint is a CLI I built for the checks I run every time something "can't connect": can I reach this port, what does this URL return and where did the time go, is the certificate valid and when does it expire, what does DNS say, which ports are open on this subnet – and, new in 4.6, how fast is this disk or NFS share.

Each of those has a great classic tool (telnet/nc, curl, openssl, dig, nmap, fio), each with its own syntax and output, and half of them aren't on the box you're logged into – Windows servers especially. shint does the everyday part of all of them in one static binary:

- one output format for every command: `<time>: [cmd] OK|ERROR <what> key=value ...`
- `--json` on every command, and the same exit codes everywhere (0 passed, 1 failed, 2 used wrongly), so it drops into scripts and CI
- no root, no config file, no telemetry
- binaries for Linux, macOS, Windows, the BSDs, Solaris/illumos, AIX and Android

`shint disk` uses direct I/O and writes random data stamped every 4K, so a compressing or deduplicating array can't flatter it, and it reports p50 to p99.9 latency. It names the filesystem too, so pointed at an NFS mount it tells you you're measuring the share and the network, not a local disk. Releases come with checksums, signed build attestations and SBOMs.

It isn't trying to replace nmap or fio – just the quick checks that make up most of the day.

Install: `brew install dmartsapp/tap/shint`, apt/dnf from pkg.dmarts.app, Docker, or `go install`. Docs: https://shint.dmarts.app

I'd love to hear which checks you'd want next.
