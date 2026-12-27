---
title: ping
lead: Send ICMP echo requests to see whether a host is reachable and how long it takes to answer, over IPv4 and IPv6.
description: shint ping sends ICMP echo requests to a host over IPv4 and IPv6 and reports latency, loss and standard deviation.
section: Commands
order: 2
nav: ping
---

## What it does

`shint ping` sends ICMP echo requests (the same as the classic `ping`) and reports the round-trip time of each reply. A name that resolves to both IPv4 and IPv6 addresses is pinged over **both** in the same run, and each reply is labelled `(ipv4)` or `(ipv6)`.

## Syntax

```bash
shint ping <host> [--count N] [--delay MS] [--payload BYTES] [--throttle] [--interface NAME] [--json]
```

The [shared flags](usage.md#flags-shared-by-every-command) apply. `--timeout` bounds the name lookup, and then how long each echo request waits for its reply before it counts as lost (default 5 seconds) ([#14](https://github.com/dmartsapp/shint/issues/14)). `--payload` must be between 0 and 1448 bytes.

**Pacing.** Requests go out in rounds, one request to every address, and `--delay` is the time from the start of one round to the start of the next - the first round goes out at once, and a round does not wait for the replies of the one before, as with the classic `ping`. So `--count 3 --delay 1000` to a host that never answers takes about 2 seconds plus `--timeout`, not three timeouts. `--delay 0` floods, as `ping -f` does: each round goes as soon as the one before is answered, and at most 10 ms after it, so a fast host is pinged as fast as it answers - sending them all at once would overrun the system's buffers and lose replies that did come back. (macOS limits ICMPv6 echo replies to a few hundred a second, even from `::1`, so an IPv6 flood there loses some.) `--throttle` makes each wait a random 0-10 seconds instead.

## Examples

### Ping the local machine

```bash
shint ping 127.0.0.1 --count 2 --delay 500
```

```text
Sun Sep 20 15:37:48 MDT 2026: [icmp] OK dns resolved host=127.0.0.1 addresses=1 ips=[127.0.0.1] time=20.375µs
Sun Sep 20 15:37:48 MDT 2026: [icmp] OK received reply for request #1 from 127.0.0.1 (ipv4) in 0ms bytes=4
Sun Sep 20 15:37:48 MDT 2026: [icmp] OK received reply for request #2 from 127.0.0.1 (ipv4) in 0ms bytes=4

========================================= icmp STATISTICS =========================================
Requests sent: 2, Response received: 2, Success: 100%
Latency: minimum: 0s, average: 0s, maximum: 0s
Sun Sep 20 15:37:48 MDT 2026: [icmp] OK done packets_lost=0 stddev_ms=0.000 resolve_time=20.375µs total_time=501.641667ms
```
### A dual-stack host

Every iteration pings every address:

```bash
shint ping google.com --count 2 --delay 500
```

```text
Sun Sep 20 15:37:48 MDT 2026: [icmp] OK dns resolved host=google.com addresses=2 ips=[2607:f8b0:400a:803::200e,142.251.45.142] time=3.208084ms
Sun Sep 20 15:37:48 MDT 2026: [icmp] OK dns authoritative zone=google.com nameservers=[ns1.google.com,ns2.google.com,ns3.google.com,ns4.google.com] time=41.446ms
Sun Sep 20 15:37:48 MDT 2026: [icmp] OK received reply for request #1 from 142.251.45.142 (ipv4) in 27ms bytes=4
Sun Sep 20 15:37:48 MDT 2026: [icmp] OK received reply for request #1 from 2607:f8b0:400a:803::200e (ipv6) in 32ms bytes=4
Sun Sep 20 15:37:49 MDT 2026: [icmp] OK received reply for request #2 from 2607:f8b0:400a:803::200e (ipv6) in 28ms bytes=4
Sun Sep 20 15:37:49 MDT 2026: [icmp] OK received reply for request #2 from 142.251.45.142 (ipv4) in 29ms bytes=4

========================================= icmp STATISTICS =========================================
Requests sent: 4, Response received: 4, Success: 100%
Latency: minimum: 27ms, average: 29ms, maximum: 32ms
Sun Sep 20 15:37:49 MDT 2026: [icmp] OK done packets_lost=0 stddev_ms=1.871 resolve_time=3.208084ms total_time=562.66075ms
```
### JSON

```bash
shint ping 127.0.0.1 --json
```

```json
{
  "input_params": { ... },
  "module_name": "icmp",
  "dns_lookup": { ... },
  "stats": [
    {
      "address": "127.0.0.1",
      "success": true,
      "sequence": 1,
      "payload_size_bytes": 4,
      "recv_unixtime_ms": 1789940269446,
      "sent_unixtime_ms": 1789940269446,
      "time_taken_ms": 0
    }
  ],
  "end_time_unixtime_µs": 1789940269446986,
  "start_time_unixtime_µs": 1789940269446342,
  "total_time_taken_µs": 644,
  "error": ""
}
```
Ping times in JSON are in **milliseconds**, unlike the other commands, which use microseconds. A request that got no reply has `"success": false`, `"time_taken_ms": 0` and an `error` saying why (a timeout, a send error, a socket that would not open).

### A host that does not answer

A request that gets no reply counts as lost once `--timeout` has passed - here 2 seconds, so the run takes about 2 seconds:

```bash
shint ping 192.0.2.1 --count 1 --delay 0 --timeout 2
```

```text
Sun Sep 20 10:27:13 MDT 2026: [icmp] OK dns resolved host=192.0.2.1 addresses=1 ips=[192.0.2.1] time=92.917µs
Sun Sep 20 10:27:15 MDT 2026: [icmp] ERROR no reply for request #1 from 192.0.2.1: no reply within 2s

========================================= icmp STATISTICS =========================================
Requests sent: 1, Response received: 0
Latency: minimum: 0, average: 0, maximum: 0
Sun Sep 20 10:27:15 MDT 2026: [icmp] OK done packets_lost=1 stddev_ms=0.000 resolve_time=92.917µs total_time=2.002622083s
```

The lost request is logged as an `ERROR` line, like any other failed check, and the exit status is `1`. So is a request the system refuses to send at all (`ERROR error sending request #1 to ...`, for an unspecified or unreachable destination). A router or the host that answers with an ICMP error instead of a reply - destination unreachable, time exceeded - is a lost request too, and its line says which: `ERROR no reply for request #1 from 10.0.0.9: host unreachable from 10.0.0.1`. (`192.0.2.1` is a reserved documentation address that never answers.)

## Reading the results

- **`received reply ... in 29ms bytes=4`** - one echo request was answered; the time is the round trip, and `bytes` is the size of the echo payload (see below).
- **`bytes=N`** is the **payload size** of the echo: what `--payload` sets (default 4). It does not count the 8-byte ICMP header or the IP header, so it reads like Windows `ping` (`bytes=32`); Unix `ping` prints payload + 8, so its familiar `64 bytes` is `--payload 56` here. shint shows the size it sent: RFC 792 requires an echo reply to return the request's data unchanged, so the two are the same. A lost request has no reply, so it shows no size.
- **Statistics block** - requests sent, replies received, and minimum, average and maximum latency.
- **`packets_lost`, `stddev_ms`** - on the final line: how many requests went unanswered and how much the latency varied (jitter).

The exit status is `0` only if every echo request was answered, and `1` if any went unanswered or the name could not be resolved.

## Permissions

ICMP normally needs privileges. shint uses the unprivileged ICMP sockets some systems offer instead, so it needs no root - where such a socket exists. Where it does not, shint tries a raw socket, which works for root, as the system's own `ping` does; it never asks for privileges itself:

- **macOS:** works for a normal user.
- **Linux:** depends on the `net.ipv4.ping_group_range` setting. If `ping` fails with `permission denied`, run it as root (or with `CAP_NET_RAW`) or widen the range with `sudo sysctl -w net.ipv4.ping_group_range="0 2147483647"`.
- **FreeBSD, NetBSD, OpenBSD, DragonFly, Solaris, illumos and AIX:** only as root. None of them has an unprivileged ICMP socket, so a normal user gets `protocol not supported` (or `permission denied`); root gets the raw socket their own `ping` is setuid root for ([#112](https://github.com/dmartsapp/shint/issues/112)).
- **Windows:** works for a normal user (seen on Windows 10, with and without administrator rights). shint uses a raw ICMP socket there, which Windows lets a normal user open for ICMP.
- **Docker:** the same rules apply as on the host.

From v4.7.0, shint shows `ping` only to a user who can run it there: a normal user on FreeBSD, NetBSD, OpenBSD, DragonFly, Solaris, illumos and AIX, or on Linux outside `ping_group_range`, does not see it, and typed anyway it says in one line that it needs root ([#151](https://github.com/dmartsapp/shint/issues/151)).

If a socket still cannot be opened when the run starts - shint opened one for IPv4, say, and the address is IPv6 - the run says so before its statistics - `ERROR ping failed host=127.0.0.1 error="cannot open an ICMP socket for IPv4: ...; raw socket: ..." note="could not open an ICMP socket: ..."` - with why each kind of socket was refused, and exits `1`. It says so at once, without waiting `--delay` between the requests it cannot send (up to v4.5.2 it waited, [#153](https://github.com/dmartsapp/shint/issues/153)). With `--json`, the document's `error` holds the same reason.

## Good to know

- **`--interface` sends the echo requests from an interface or address** ([#70](https://github.com/dmartsapp/shint/issues/70)), as for the other commands ([Sending from an interface](usage.md#sending-from-an-interface-interface)): each address is pinged from the interface's address of its own family, and an address with none fails, saying so (`ERROR error sending request #1 to ::1: --interface 127.0.0.1 has no IPv6 address to send from`).
- **A link-local IPv6 address needs its interface**, as with the classic `ping`: `shint ping fe80::1%eth0` (or `--interface eth0`). Without either it is a failed check that says so, since the system cannot tell which link to send on.
- **`Ctrl+C` stops the run and still prints its statistics** ([#25](https://github.com/dmartsapp/shint/issues/25)), with an `ERROR interrupted` line, like the other commands ([Stopping early](usage.md#stopping-early)). A request still waiting for its reply is left out.
- The size of each request's payload is `--payload` (default 4 bytes). It can be at most 1448 bytes, so an echo request never has to fragment; a larger or negative value is a usage error (exit status `2`) rather than being quietly changed.
- Some networks block ICMP entirely. A failed ping does not always mean a host is down - try [`telnet`](telnet.md) against a port you know should be open.
