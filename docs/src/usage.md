---
title: Using shint
lead: Every command works the same way - a target, some flags, and readable output. Learn the shared parts once.
description: Command syntax, the flags shared by every shint command, text and JSON output, and exit status.
section: Get started
order: 3
nav: Using shint
---

## The shape of a command

```plain
shint <command> <target> [flags]
```

The target comes first (a host and port, a URL, a port to listen on); flags change how the check runs. Flags can go before or after the target.

```text
A simple network utility tool that provides telnet, ping, nmap, udp, web client, tls, ntp, wol, rdns, dns, cidr, ip, ss, disk, speed and listener functionalities.

Usage:
  shint [command]

Available Commands:
  cidr        Work out a subnet: network, mask, range and size
  completion  Generate the autocompletion script for the specified shell
  disk        Measure a disk's IOPS, throughput and latency, through a directory or from a raw device
  dns         Look up DNS records (A, AAAA, MX, TXT, NS, ...) like dig
  help        Help about any command
  ip          List this machine's interfaces and addresses - and with ip route and ip arp, its routes and neighbours
  listen      Start a local TCP, UDP, HTTP or speed-test listener for testing
  nmap        Scan for open TCP ports on hosts and subnets
  ntp         Check this machine's clock against an NTP time server
  ping        Send ICMP ECHO_REQUEST to a host
  rdns        Look up the names an IP address maps back to (reverse DNS)
  speed       Measure the throughput to another machine running shint listen speed: TCP, or UDP with loss and jitter
  ss          List this machine's TCP and UDP sockets and the process holding each
  telnet      Connect to a host on a specific port
  tls         Check a server's TLS certificate: chain, expiry, names, protocol and cipher
  udp         Send a UDP probe to a host on a specific port
  web         Make an HTTP request to a URL
  wol         Send a Wake-on-LAN magic packet to wake a machine on your network

Flags:
      --count int     Number of times to check connectivity (listen commands: max connections/packets to accept, 0 = unlimited) (default 1)
      --delay int     Milliseconds delay between each iteration given in count (default 1000)
  -h, --help          help for shint
  -4, --ipv4          Resolve and check IPv4 addresses only (a host with both kinds is normally checked over both)
  -6, --ipv6          Resolve and check IPv6 addresses only
      --json          Flag option to output only in JSON format
      --payload int   Ping/UDP payload size in bytes (filler content, ignored if --data or --hex is set on udp) (default 4)
      --throttle      Flag option to throttle between every iteration of count to simulate non-uniform request.
      --timeout int   Timeout in seconds to connect (listen tcp/http: idle read timeout, 0 = no timeout; no effect on listen udp) (default 5)
      --verbose       Print extra diagnostic lines about internal steps (name resolution, ...) to stderr as they happen; --json is unaffected. Not every command has something to add.
  -v, --version       version for shint

Use "shint [command] --help" for more information about a command.
```
`shint <command> --help` shows the details for one command, and `shint --version` prints the version, with the Go version and the platform it was built for, and the project's page.

## What shint offers

From v4.7.0 shint shows a command only when this binary, on this system, run by this user, can do it ([#151](https://github.com/dmartsapp/shint/issues/151)) - in `shint --help`, a command's own help and shell completion alike. Each command decides for itself as shint starts:

| Command | Offered |
|---|---|
| `ss` | on Linux, Windows, FreeBSD, NetBSD and OpenBSD; not yet on macOS ([#152](https://github.com/dmartsapp/shint/issues/152)), Solaris ([#113](https://github.com/dmartsapp/shint/issues/113)) or illumos ([#114](https://github.com/dmartsapp/shint/issues/114)); the AIX binary has no `ss` |
| `ip route`, `ip arp` | on Linux, macOS, the BSDs and Windows; not yet on Solaris, illumos or AIX |
| `ping` | to a process that can open an ICMP socket: any user on macOS and Windows; on Linux root, `CAP_NET_RAW` or a group in `net.ipv4.ping_group_range`; on FreeBSD, NetBSD, OpenBSD, DragonFly, Solaris, illumos and AIX root alone. shint finds out by opening one and closing it at once - nothing is sent - so the same binary run with `sudo` offers `ping` where it did not before ([Permissions](ping.md#permissions)) |
| `disk` | where shint can read a filesystem's free space: every system there is a binary for |
| the others | everywhere |

A command that is not offered still answers when typed - from the docs, a script, or another machine's habits - in one line on stderr, with exit status `2`, doing nothing:

```text
$ shint ss
shint: ss is not in the macOS build yet: it works on Linux, Windows, FreeBSD, NetBSD and OpenBSD (#152)
$ shint ping 127.0.0.1        # a normal user on FreeBSD
shint: ping needs root on FreeBSD: run it as root (the system's own ping is set up to), or see https://shint.dmarts.app/docs/ping.html#permissions
```

The manual page (`man shint`) and these pages still describe every command, with the systems it works on and what it needs.

## Flags shared by every command

These are defined once, so they mean the same thing everywhere they apply:

| Flag | Default | Meaning |
|---|---|---|
| `--count N` | `1` | How many times to repeat the check. For `listen`, the number of connections, packets or requests to accept before exiting (default `0`: keep going until Ctrl+C). |
| `--timeout S` | `5` | Seconds to wait, from 1 to 86400 (a day) - see [what it limits](#what-timeout-limits) below. For `listen`, the idle time before a quiet connection is closed, 0 to 86400 (`0`: never). |
| `--delay MS` | `1000` | Milliseconds between attempts, from 0 to 86400000 (a day); how each command uses it is [below](#how-delay-paces-a-run). For `nmap`, it is the pace of a sweep of public addresses only ([Public addresses](nmap.md#public-addresses)). |
| `--throttle` | off | Wait a random 0-10 seconds between attempts instead of a fixed `--delay`, to imitate uneven traffic. |
| `--payload N` | `4` | Filler payload size in bytes for `ping` and `udp` (ignored by `udp` when `--data` or `--hex` gives the payload). (On `web`, `-P` is the request *body* instead.) |
| `--json` | off | Print one machine-readable JSON document instead of log lines. |
| `-4`, `--ipv4` | off | Resolve and check **IPv4 addresses only**. See [IPv4 only, or IPv6 only](#ipv4-only-or-ipv6-only). |
| `-6`, `--ipv6` | off | Resolve and check **IPv6 addresses only**. |
| `--verbose` | off | Print extra diagnostic lines about internal steps (a name resolving, ...) as they happen. See [Verbose](#verbose) below. |

Not every command has a use for each of them, and from v4.7.0 a command's `--help` - and shell completion - lists only the shared flags it uses ([#151](https://github.com/dmartsapp/shint/issues/151)):

| Command | Shared flags it uses |
|---|---|
| `telnet`, `web`, `tls`, `nmap`, `rdns`, `dns`, `ntp` | `--count`, `--timeout`, `--delay`, `--throttle`, `--json`, `-4`, `-6`, `--verbose` |
| `ping`, `udp` | the same, and `--payload` |
| `wol` | `--count`, `--timeout`, `--delay`, `--throttle`, `--json` (IPv4 only, and it looks up no name) |
| `speed` | `--json`, `-4`, `-6`, `--verbose` |
| `ip`, `ip route`, `ip arp`, `ss` | `--json`, `-4`, `-6` |
| `cidr`, `disk` | `--json` |
| `listen tcp`, `listen http` | `--json`, `--timeout` (and listen's own `--count`, `--bind`; `--echo` for tcp) |
| `listen udp`, `listen speed` | `--json` (and listen's own `--count`, `--bind`; `--echo` for udp) |

A flag a command does not use is still accepted, so a script that passes the same flags to every command keeps working - and named, so it does not look as if it did something: the first line of the output ends with `ignored=` and the flags, in their long form, and `--json` has them as `"params_ignored"` at the top level (a listener's first JSON line, for `listen`). Only flags set on the command line count; nothing is named when nothing was ignored, and the exit status does not change.

```text
$ shint ip --timeout 3 -4
... [ip] OK interface name=lo0 state=up ipv4=[127.0.0.1/8] ... ignored=--timeout
$ shint cidr 10.0.0.0/8 --count 3 --json | jq -c .params_ignored
["--count"]
```

:::note A value that is not a wait is refused
`--timeout` and `--delay` become a duration in nanoseconds, which silently overflows above about 292 years: `--timeout 10000000000` used to turn into a check that "timed out" at once. A day is far more than any check waits, so anything outside the ranges above - and a negative `--delay` or `--count` - is a [usage error](#exit-status): exit `2`, one line on stderr saying what the range is, nothing run.
:::

:::note --count with --delay 0 does not open a socket per attempt
`shint web URL --count 3000 --delay 0` starts attempts as fast as it can, but never more than 500 are running at once - fewer where the process may open few files (a container, a CI runner, a script that ran `ulimit -n 256`: half of its descriptor limit) - and the rest wait their turn. Before, they all started together, and where the limit was low the surplus failed with `too many open files` and was blamed on the target. `nmap` is bounded the same way (`max_in_flight` on its first line).
:::

### How --delay paces a run

- **`telnet`, `web` and `udp`: `--delay` decides whether attempts overlap** ([#86](https://github.com/dmartsapp/shint/issues/86)). `--delay 0` runs them all at once, as many as the in-flight limit allows: a load test. Any other delay runs them **strictly one at a time**, each starting `--delay` milliseconds after the previous one *ended*, so they never overlap however slow the target: a probe. `--throttle` is one at a time too, each wait a random 0-10 seconds. The first attempt starts at once.
- **`ping`**: rounds start `--delay` apart, the first at once, without waiting for replies, as with the classic `ping`; `--delay 0` floods, as `ping -f` (see [Pacing](ping.md#syntax)).
- **`tls`, `ntp`, `rdns`, `dns` and `wol`**: attempts one after another, each starting `--delay` milliseconds after the previous one ended (with `--throttle`, a random 0-10 seconds); the first starts at once, so a single check answers straight away. With `--delay 0` they run back to back, still one at a time.
- **`nmap`** scans its ports without pauses, except in a sweep of public addresses, which `--delay` paces. `cidr`, `ip` and `ss` do no attempts, so they have no delay.

### Verbose

`--verbose` prints extra lines about a command's internal steps while it runs - not the result, which is always printed regardless, but the steps that led to it:

```bash
shint rdns 127.0.0.1 --verbose
```

```text
Fri Dec 11 08:59:03 CST 2026: [resolve] VERBOSE starting host=127.0.0.1 family=ip
Fri Dec 11 08:59:03 CST 2026: [resolve] VERBOSE returned host=127.0.0.1 addresses=[127.0.0.1] time=67.209µs
Fri Dec 11 08:59:03 CST 2026: [rdns] OK dns resolved host=127.0.0.1 addresses=1 ips=[127.0.0.1] time=445.084µs
...
```

Verbose lines always go to **stderr**, never stdout, whether or not `--json` is set: `--json`'s output on stdout is exactly the same document with or without `--verbose`, so `shint ... --json --verbose | jq` still works, and a plain `shint ... --verbose > out.txt` keeps `out.txt` to the normal result lines. There is no separate flag to send verbose lines to a file - `2> file` already does that, and piggy-backing a second, shint-specific way to do the same thing would only be one more thing to remember.

Not every command has something to add: verbose lines are about a shared internal step (name resolution, finding the authoritative name servers, ...), and a command with no such step - `cidr`, `ip`, `ss` - has nothing to print, so `--verbose` is accepted everywhere but is a no-op there. Where a line is tagged `[resolve]` rather than the command's own name, it is because several commands share that step and it reads the same from all of them.

### IPv4 only, or IPv6 only

A name with both IPv4 and IPv6 addresses is checked over **both**, and each address is reported on its own - that is how an IPv6 problem gets noticed. When you only care about one family, say so:

```bash
shint telnet wikipedia.org 443
```

```text
Fri Dec 11 09:00:08 CST 2026: [telnet] OK dns resolved host=wikipedia.org addresses=2 ips=[2620:0:863:ed1a::1,198.35.26.224] time=133.992751ms
Fri Dec 11 09:00:08 CST 2026: [telnet] OK dns authoritative zone=wikipedia.org nameservers=[ns0.wikimedia.org,ns1.wikimedia.org,ns2.wikimedia.org] time=38.267ms
Fri Dec 11 09:00:08 CST 2026: [telnet] OK connect ok host=2620:0:863:ed1a::1 port=443 attempt=1/1 time=69.476479ms
Fri Dec 11 09:00:09 CST 2026: [telnet] OK connect ok host=198.35.26.224 port=443 attempt=1/1 time=71.358115ms

======================================= telnet STATISTICS =======================================
Requests sent: 2, Response received: 2, Success: 100%
Latency: minimum: 69.476479ms, average: 70.417297ms, maximum: 71.358115ms
Fri Dec 11 09:00:09 CST 2026: [telnet] OK done total_time=1.313669176s
```

```bash
shint telnet wikipedia.org 443 -4
```

```text
Fri Dec 11 09:00:09 CST 2026: [telnet] OK dns resolved host=wikipedia.org addresses=1 ips=[198.35.26.224] time=76.5144ms
Fri Dec 11 09:00:09 CST 2026: [telnet] OK dns authoritative zone=wikipedia.org nameservers=[ns0.wikimedia.org,ns1.wikimedia.org,ns2.wikimedia.org] time=38.411ms
Fri Dec 11 09:00:09 CST 2026: [telnet] OK connect ok host=198.35.26.224 port=443 attempt=1/1 time=67.568878ms

======================================= telnet STATISTICS =======================================
Requests sent: 1, Response received: 1, Success: 100%
Latency: minimum: 67.568878ms, average: 67.568878ms, maximum: 67.568878ms
Fri Dec 11 09:00:09 CST 2026: [telnet] OK done total_time=182.761338ms
```

`-4` resolves only the IPv4 address (`addresses=1`) and checks only that; `-6` does the same for IPv6. It is the right tool on a machine that has no IPv6 at all, where the IPv6 check would otherwise fail and turn the exit status into `1` even though the service is fine over IPv4 (see [Troubleshooting](troubleshooting.md#ping-and-telnet-report-an-ipv6-failure-but-the-host-works)).

The flags work on every command that resolves a name - `telnet`, `ping`, `nmap`, `udp`, `web`, `tls`, `ntp` and `rdns`. For `web` they also bind the connection itself, so the HTTP client cannot pick the other family. A few rules keep them honest:

- `-4` and `-6` together is a usage error (exit `2`); so is `-4` with an IPv6 address, or `-6` with an IPv4 address, since nothing could be checked:

```text
::1 is an IPv6 address, but -4/--ipv4 was requested
```

- If a name has no address of the requested family, that is reported like a failed lookup (exit `1`).
- `wol` is IPv4 only (IPv6 has no broadcast), so `-6` is refused there. `cidr`, `ip`, `ss` and `listen` do not resolve names: `cidr` and `listen` ignore the flags (`listen` takes `--bind`), `ip` uses them to list only the addresses of that family, and `ss` only the sockets of that family.

### Sending from an interface: --interface

`telnet`, `ping`, `web`, `tls`, `nmap`, `udp`, `ntp`, `dns`, `rdns` and `wol` take `--interface`: their checks leave from that interface, or from that address of this machine, instead of wherever the system's routing table sends them - the question "does it work over the VPN / the second NIC / the management network?".

```bash
shint telnet db.internal 5432 --interface eth1
shint web https://example.com --interface "Ethernet 2"     # Windows names have spaces: quote them
shint nmap 10.0.0.0/24 -p 22 --interface 10.0.0.5          # an address of this machine works too
```

- **A name that does not exist is a failed check (exit `1`) that lists the ones that do.** Interface names differ on every system and are easy to get wrong - `en0`, `enp3s0`, `Ethernet 2`, `net0` - so the answer is the list, in the command's own format (and in `error` with `--json`): `[telnet] ERROR failed error="no such interface eth9 (available: lo, eth0, eth1)"`. The match ignores case. An address this machine does not have, and an interface with no address (one that is down), are failed checks too.
- **It binds the source address**, the portable way that needs no privileges (`curl --interface` does the same). Each address checked gets a source of its own family: a host with IPv4 and IPv6 addresses is checked from the interface's IPv4 address and from its IPv6 one; one of them missing fails that address, saying so. `web`, which dials host names, sends from the interface's IPv4 address when it has one; add `-6` for its IPv6 address.
- **Names are still looked up as usual**, through the system's resolver and its route: `--interface` is about the checks' own traffic. `rdns`'s queries do leave from it.
- **On Solaris and illumos, an interface's logical interfaces count as the interface.** Those systems list `net0:1`, `net0:2`, ... separately and put addresses on them (Solaris 11.4 puts the global IPv6 address on `net0:1`), so `--interface net0` sends from any of them; `--interface net0:1` names just that one.
- In text mode a first line says what the checks send from: `[telnet] OK source interface=eth1 addresses=[10.0.0.5,fe80::5%eth1]`. In the JSON, `input_params.interface` records it.
- `cidr`, `ip` and `listen` send nothing of their own to bind (`listen` has `--bind`).

### What --timeout limits

`--timeout` always bounds one operation, never the whole run - so `--count 20 --delay 2000` is free to take 40 seconds.

| Command | `--timeout` is how long... |
|---|---|
| `telnet` | each connection attempt, and the DNS lookup, may take |
| `web` | each request may take, from connecting to the last byte of the response |
| `tls` | each connection and its handshake may take, and the DNS lookup |
| `nmap` | each *port* may take to answer, and the DNS lookup |
| `udp` | each probe waits for a reply, and the DNS lookup |
| `ping` | each echo request waits for its reply before it counts as lost (the name lookup keeps the ping library's own fixed 5-second limit) |
| `ntp` | each server gets to answer, and the DNS lookup |
| `rdns` | each reverse lookup gets, and the DNS lookup of a host name |
| `dns` | each DNS server gets to answer, and the lookup of an `@server` name |
| `wol` | each send may take (it never waits for a reply - there is none) |
| `listen` | a connection may sit idle before it is closed |
| `cidr` | *(not used: it never waits)* |
| `ip` | *(not used: it never waits)* |
| `ss` | *(not used: it never waits)* |
| `disk` | *(not used: `--duration` sets how long each phase runs)* |
| `speed` | *(not used: the handshake has a fixed 5 seconds, and `--duration` sets how long the test runs)* |

## Reading the output

Every command prints one line per event in the same shape:

```plain
<time>: [<module>] OK|ERROR <message> key=value key=value ...
```

```text
Fri Dec 11 08:59:54 CST 2026: [telnet] OK dns resolved host=127.0.0.1 addresses=1 ips=[127.0.0.1] time=19.625µs
Fri Dec 11 08:59:54 CST 2026: [telnet] OK connect ok host=127.0.0.1 port=9000 attempt=1/1 time=267.125µs

======================================= telnet STATISTICS =======================================
Requests sent: 1, Response received: 1, Success: 100%
Latency: minimum: 267.125µs, average: 267.125µs, maximum: 267.125µs
Fri Dec 11 08:59:54 CST 2026: [telnet] OK done total_time=474.583µs
```
- The **module** in brackets says which command spoke (`telnet`, `icmp`, `web`, `tls`, `nmap`, `udp`, `ntp`, `wol`, `rdns`, `dns`, `cidr`, `ip`, `ip-route`, `ip-arp`, `ss`, `disk`, `speed`, `listen-tcp`, `listen-udp`, `listen-http`, `listen-speed`).
- **OK, ERROR or WARN** is the level of that one line. `ERROR` means a check failed, and the run exits 1; `WARN` is advisory and does not fail it (`web -k`, a certificate expiring within `tls --warn-days`); `web` marks a line that shows a response `Response Received`.
- The `key=value` pairs are easy to `grep` and `awk`; values with spaces are quoted.
- Commands that repeat a check finish with a **statistics** block: requests sent, responses received, and minimum, average and maximum latency.

### Who runs the DNS for this name

When a command resolves a **host name**, one more line follows `dns resolved`: the zone the name belongs to and the name servers that are authoritative for it.

```text
Mon Sep 21 12:15:02 MDT 2026: [telnet] OK dns resolved host=www.github.com addresses=1 ips=[140.82.114.4] time=63.9ms
Mon Sep 21 12:15:02 MDT 2026: [telnet] OK dns authoritative zone=github.com nameservers=[dns1.p08.nsone.net,dns2.p08.nsone.net,ns-1283.awsdns-32.org,...] time=41.4ms
```

That answers "who runs the DNS for this?" at the moment you are debugging why it does not resolve as expected. `www.github.com` is not a zone of its own; it belongs to `github.com`, and the line says so. With `--json` the same information is `dns_lookup.authoritative` (`zone`, `nameservers`, `time_taken_µs`).

- **It is context, not a check.** It never changes the exit status; when no zone can be found the line is simply not printed (the JSON says why, in `authoritative.error`).
- **Only for names.** An IP address, a single-label name (`localhost`, a machine name) and a name that did not resolve have no zone to report.
- **It is bounded** by `--timeout` and never by more than three seconds, is looked up in parallel with the parent names, and is dropped as soon as the closest zone is known - usually 40 to 100 ms.
- **It is the delegation as your resolver serves it**, not proof of which server answered a query and not an "authoritative answer" flag. To ask one of those servers directly and see the `aa` flag, use [`shint dns`](dns.md): `shint dns example.com SOA @a.iana-servers.net --no-recurse`.

The full description, including every JSON field, is on the [Output formats](output.md) page.

## JSON output

`--json` replaces the log lines with a single JSON document (the listen commands print one JSON line per event instead). Pipe it into `jq`, a script, or a monitoring agent:

```bash
shint web --json https://example.com | jq '.stats[0].status_code'
```

Failed checks are still valid JSON: they appear in `stats` with `"success": false` and the reason, so `--json` output never mixes text lines into the document.

## Exit status

shint checks several things per run - every address a name resolves to, every `--count` iteration - so its exit status follows the convention of `fping`, which does the same:

| Status | Meaning |
|---|---|
| `0` | Every check passed. |
| `1` | At least one check failed: connection refused or timed out, DNS failure, no HTTP response, a UDP port reported closed, a lost ping, a scan cut short, a run stopped by `Ctrl+C` before its `--count` was done, no usable time reply, an address with no reverse name, or a Wake-on-LAN packet that could not be sent. |
| `2` | The command was used wrongly - a bad argument, flag or value - or it is not offered here: not on this system, or not to this user ([What shint offers](#what-shint-offers)). Nothing ran. |

That makes shint usable in shell conditions and CI:

```bash
if shint telnet db.internal 5432 --timeout 2; then
  echo "database reachable"
else
  echo "database NOT reachable"
fi
```

What counts as a failure, per command:

| Command | Exit `1` when |
|---|---|
| `telnet` | the lookup or any connection attempt failed |
| `ping` | the lookup failed or any echo request went unanswered |
| `web` | any attempt got no HTTP response. **A 404 or 500 is still a response** and exits `0` - read the status from the output or `--json` |
| `tls` | the lookup failed, a handshake failed, a certificate chain did not verify (an unknown authority, expired, not valid for the name), or - with `--fail-days` - a certificate expires within that many days. A `WARN` (`--warn-days`) does not fail it |
| `nmap` | the lookup failed or the scan was cut short. Finding no open ports is a completed scan and exits `0` |
| `udp` | the lookup failed, the port was reported `closed`, or the probe errored. `open|filtered` (no reply) is inconclusive, not a failure |
| `ntp` | the lookup failed, a server did not answer, an answer could not be trusted (an unsynchronized server, a mismatched reply, a "kiss-o'-death"), or - with `--max-offset` - the clock is further out than that |
| `rdns` | the name lookup failed, or an address has no PTR record (or its lookup failed or timed out) |
| `dns` | a question got no record of the type asked: `NXDOMAIN`, no data for that type, `SERVFAIL`, `REFUSED`, a malformed reply, or no server answered in time |
| `wol` | a magic packet could not be sent. A packet that was sent is a success: there is no reply to check |
| `cidr` | never. Bad input is exit `2` and nothing is printed |
| `ip` | the named interface does not exist, or the interface table (or one interface's addresses) could not be read |
| `ip route` | there is no route to the address asked about, or the routing table could not be read |
| `ip arp` | the named interface does not exist, no neighbour is known, or the table could not be read |
| `ss` | no socket matches the filters (so `ss -l --ports 5432` fails when nothing listens there), or the socket tables could not be read (`ss` is offered on Linux, Windows, FreeBSD, NetBSD and OpenBSD so far - see [ss](ss.md#platforms)) |
| `disk` | a target could not be used or was refused (too little free space, a write to a device) - the others still run - an I/O failed, or the run was stopped with `Ctrl+C` |
| `speed` | the lookup failed, nothing answered on the port, the listener refused the test (too long, too many streams, too fast, or another test running), the test failed part-way, or it was stopped with `Ctrl+C` |
| `listen` | the port could not be bound |

Results, including `ERROR` lines about failed checks, go to **stdout**; usage errors go to **stderr**, as does `listen tcp`'s line saying that [v4.8.0 is its last release](listen.md#listen-tcp-after-v4-8-0). So `shint ... --json | jq` only ever sees JSON.

## Stopping early

Press `Ctrl+C`. A run that repeats a check - `telnet`, `ping`, `web`, `tls`, `udp`, `ntp`, `rdns` and `wol` with `--count`, and `nmap` over its port range - stops and **tells you how far it got**, instead of leaving you with a bare `^C`:

```bash
shint web http://127.0.0.1:18091/ --count 100
```

```text
Fri Dec 11 08:59:54 CST 2026: [web] OK dns resolved host=127.0.0.1 addresses=1 ips=[127.0.0.1] time=14.083µs
Fri Dec 11 08:59:54 CST 2026: [web] Response Received url=http://127.0.0.1:18091/ status=200 status_text=OK bytes_sent=127 bytes_received=1370 speed=852.36KB/s attempt=1/100 time=1.569625ms
Fri Dec 11 08:59:55 CST 2026: [web] Response Received url=http://127.0.0.1:18091/ status=200 status_text=OK bytes_sent=127 bytes_received=1370 speed=467.79KB/s attempt=2/100 time=2.86ms
Fri Dec 11 08:59:56 CST 2026: [web] Response Received url=http://127.0.0.1:18091/ status=200 status_text=OK bytes_sent=127 bytes_received=1370 speed=463.32KB/s attempt=3/100 time=2.887625ms
Fri Dec 11 08:59:57 CST 2026: [web] Response Received url=http://127.0.0.1:18091/ status=200 status_text=OK bytes_sent=127 bytes_received=1370 speed=477.66KB/s attempt=4/100 time=2.800917ms
Fri Dec 11 08:59:58 CST 2026: [web] Response Received url=http://127.0.0.1:18091/ status=200 status_text=OK bytes_sent=127 bytes_received=1370 speed=356.40KB/s attempt=5/100 time=3.753875ms
Fri Dec 11 08:59:58 CST 2026: [web] ERROR interrupted attempts_completed=5 attempts_planned=100 time=4.503912083s

========================================== web STATISTICS ==========================================
Requests sent: 5, Response received: 5, Success: 100%
Latency: minimum: 1.569625ms, average: 2.774408ms, maximum: 3.753875ms
Fri Dec 11 08:59:58 CST 2026: [web] OK done total_time=4.503995s
```

The run ended after five of the hundred requests. What you get on `Ctrl+C`:

- An `ERROR interrupted` line with `attempts_completed` and `attempts_planned`.
- The usual **statistics** for the attempts that did complete (`ntp`, `rdns`, `wol` and `udp` have no statistics block: their `done` line counts what completed), and the `done` line. With `--json` you get the one complete document, whose run-level `error` reads `interrupted: 5 of 100 attempts completed`.
- **An attempt that was still in flight is dropped, not counted as a failure**: it never finished, so it neither passed nor failed. The `--delay` pause you may have been in is cut short too.
- **Exit status `1`**: the run was cut short, exactly as for an interrupted `nmap` scan. (`0` means every requested check passed.)
- **A second `Ctrl+C` ends the process at once**, for the case where something is stuck.

`disk` stops the phase it is in, prints that phase's result so far with `interrupted` (in `--json`, `"interrupted": true`), removes its files and exits `1`.

`speed` stops the test, tells the listener, prints `ERROR interrupted` and exits `1`: a test cut short has no result.

The listen commands stop and print their summary, as before.

## Next

Pick a command: [telnet](telnet.md), [ping](ping.md), [web](web.md), [nmap](nmap.md), [udp](udp.md) or [listen](listen.md) - or browse the [cookbook](cookbook.md).
