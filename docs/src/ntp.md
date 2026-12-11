---
title: ntp
lead: Check this machine's clock against an NTP time server - the offset, the round trip, and whether the answer can be trusted.
description: shint ntp asks an NTP server for the time over UDP and reports how far this machine's clock is from it, for IPv4 and IPv6, with an optional pass/fail threshold.
section: Commands
order: 7
nav: ntp
---

## What it does

Certificates, logs, Kerberos, TOTP codes and distributed databases all break quietly when a machine's clock drifts. `shint ntp` asks a time server what time it is, works out how far this machine's clock is from the answer, and reports it - so you can tell "my clock is 3 seconds off" from "the network is slow" in one command.

It sends a single **SNTP** (the simple form of NTP, [RFC 4330](https://www.rfc-editor.org/rfc/rfc4330)) request over UDP port 123 to each address the server name resolves to, IPv4 and IPv6. It only **reads** the time: it never changes your clock, and needs no special privileges.

## Syntax

```bash
shint ntp <server> [--port N] [--max-offset MS] [--count N] [--timeout S] [--interface NAME|ADDR] [--json]
```

| Flag | Default | Meaning |
|---|---|---|
| `--port N` | `123` | The server's UDP port. |
| `--max-offset MS` | `0` (off) | Turn the offset into a check: a server whose offset is larger than this many **milliseconds**, in either direction, fails the query and the command exits `1`. |

The other [shared flags](usage.md#flags-shared-by-every-command) apply; `--timeout` is how long each server gets to answer.

## What it reports

| Field | Meaning |
|---|---|
| `offset` | The server's time **minus this machine's time**. Positive means this clock is *behind*; negative means it is *ahead*. |
| `round_trip` | The network delay of the exchange, with the server's own processing time taken out. |
| `stratum` | How far the server is from a reference clock: `1` is attached to one (a GPS receiver, an atomic clock), `2` gets its time from a stratum 1, and so on. |
| `leap` | The server's leap-second warning: `none`, `insert` (the last minute of the day has 61 seconds), `delete` (59) or `unsynchronized`. |
| `version` | The NTP version the server answered with. |
| `reference` | What the server is synchronized to: a code such as `GPS` for stratum 1, otherwise the IPv4 address of its upstream server (or, when that one is IPv6, a hash that only looks like an address). |

How the offset is worked out is the standard NTP calculation: with T1 (request sent), T2 (server received it), T3 (server replied) and T4 (reply received),

```text
offset     = ((T2 - T1) + (T3 - T4)) / 2
round trip = (T4 - T1) - (T3 - T2)
```

which is right even though the two clocks disagree, and correct for the time the server spends between receiving and replying. Its accuracy is limited by how symmetric the network path is: an error of up to half the `round_trip` is possible, so on a fast network the offset is good to about a millisecond, on a slow or lopsided one less so.

## Examples

### A server with several addresses

```bash
shint ntp time.cloudflare.com
```

```text
Fri Dec 11 08:59:07 CST 2026: [ntp] OK dns resolved host=time.cloudflare.com addresses=4 ips=[2606:4700:f1::123,2606:4700:f1::1,162.159.200.1,162.159.200.123] time=51.312542ms
Fri Dec 11 08:59:07 CST 2026: [ntp] OK dns authoritative zone=time.cloudflare.com nameservers=[jobs.ns.cloudflare.com,meera.ns.cloudflare.com] time=83.483ms
Fri Dec 11 08:59:07 CST 2026: [ntp] OK response server=time.cloudflare.com address=2606:4700:f1::123 attempt=1/1 stratum=3 offset=+1.696879ms round_trip=12.635786ms leap=none version=4 reference=10.57.8.4 time=12.979458ms
Fri Dec 11 08:59:08 CST 2026: [ntp] OK response server=time.cloudflare.com address=2606:4700:f1::1 attempt=1/1 stratum=3 offset=+1.636157ms round_trip=13.290144ms leap=none version=4 reference=10.57.8.4 time=14.547958ms
Fri Dec 11 08:59:10 CST 2026: [ntp] OK response server=time.cloudflare.com address=162.159.200.1 attempt=1/1 stratum=3 offset=+2.358298ms round_trip=14.490905ms leap=none version=4 reference=10.57.8.4 time=15.340791ms
Fri Dec 11 08:59:11 CST 2026: [ntp] OK response server=time.cloudflare.com address=162.159.200.123 attempt=1/1 stratum=3 offset=+2.073724ms round_trip=16.435547ms leap=none version=4 reference=10.57.8.4 time=18.453292ms
Fri Dec 11 08:59:11 CST 2026: [ntp] OK done queries=4 answered=4 total_time=3.200233542s
```

All four addresses answered, and this machine's clock is within two and a half milliseconds of every one. Each address is asked in turn: the first at once, then each `--delay` (a second by default) after the previous answer, which is why four addresses took three seconds; `--delay 0` asks back to back.

### A threshold: is the clock good enough?

```bash
shint ntp pool.ntp.org --max-offset 1
```

```text
Fri Dec 11 08:59:11 CST 2026: [ntp] OK dns resolved host=pool.ntp.org addresses=4 ips=[158.69.193.108,23.132.28.58,23.128.92.19,148.113.173.205] time=73.849ms
Fri Dec 11 08:59:11 CST 2026: [ntp] OK dns authoritative zone=pool.ntp.org nameservers=[a.ntpns.org,b.ntpns.org,c.ntpns.org,d.ntpns.org,e.ntpns.org,f.ntpns.org,g.ntpns.org,h.ntpns.org,i.ntpns.org] time=195.16ms
Fri Dec 11 08:59:11 CST 2026: [ntp] ERROR query failed server=pool.ntp.org address=158.69.193.108 attempt=1/1 time=105.728084ms error="offset -28.806496ms is larger than --max-offset 1ms"
Fri Dec 11 08:59:12 CST 2026: [ntp] ERROR query failed server=pool.ntp.org address=23.132.28.58 attempt=1/1 time=116.044625ms error="offset +28.359122ms is larger than --max-offset 1ms"
Fri Dec 11 08:59:13 CST 2026: [ntp] ERROR query failed server=pool.ntp.org address=23.128.92.19 attempt=1/1 time=77.758958ms error="offset -18.85787ms is larger than --max-offset 1ms"
Fri Dec 11 08:59:14 CST 2026: [ntp] OK response server=pool.ntp.org address=148.113.173.205 attempt=1/1 stratum=2 offset=+794.884µs round_trip=51.665966ms leap=none version=4 reference=206.126.112.211 time=52.896417ms
Fri Dec 11 08:59:14 CST 2026: [ntp] OK done queries=4 answered=1 total_time=3.625806209s
```

With a limit of 1 ms, three of the four answers were further out than that - the public pool's servers can differ from each other by tens of milliseconds - so those queries are `ERROR` lines, and one is enough to make the exit status `1`; the fourth, within 0.8 ms, passes. In a script you would allow whatever suits your use; `--max-offset 500` (half a second) is plenty for lining up logs from several machines.

### No server there

```bash
shint ntp 127.0.0.1 --timeout 2
```

```text
Fri Dec 11 08:59:14 CST 2026: [ntp] OK dns resolved host=127.0.0.1 addresses=1 ips=[127.0.0.1] time=137.875µs
Fri Dec 11 08:59:14 CST 2026: [ntp] ERROR query failed server=127.0.0.1 address=127.0.0.1 attempt=1/1 time=313.5µs error="read udp 127.0.0.1:60714->127.0.0.1:123: read: connection refused"
Fri Dec 11 08:59:14 CST 2026: [ntp] OK done queries=1 answered=0 total_time=696.125µs
```

Nothing listens on UDP 123 on this machine, so the operating system reported "connection refused". A server that is simply unreachable, or a firewall that drops UDP 123, would run out the `--timeout` instead.

### JSON

```bash
shint ntp time.cloudflare.com --json
```

```json
{
  "input_params": { ... },
  "module_name": "ntp",
  "dns_lookup": { ... },
  "stats": [
    {
      "address": "2606:4700:f1::1",
      "success": true,
      "stratum": 3,
      "version": 4,
      "leap_indicator": "none",
      "reference_id": "10.153.8.152",
      "offset_µs": 187,
      "round_trip_µs": 13307,
      "server_unixtime_µs": 1789947406566820,
      "sent_unixtime_µs": 1789947406558329,
      "recv_unixtime_µs": 1789947406573287,
      "time_taken_µs": 15268
    },
    ...
  ],
  "end_time_unixtime_µs": ...,
  "start_time_unixtime_µs": ...,
  "total_time_taken_µs": ...,
  "error": ""
}
```

`stats` has one entry per address and iteration. `offset_µs` is signed, and `round_trip_µs` is the network delay; `server_unixtime_µs` is the time the server said it was. A failed query has `success: false` and the reason in `error`.

## Exit status

`0` when the name resolved and every query got a trustworthy answer (and, with `--max-offset`, none was out by more than the limit). `1` when the name could not be resolved, a server did not answer within `--timeout`, an answer could not be trusted, or an offset exceeded `--max-offset`. `2` for a bad port, a negative `--max-offset`, or a missing server.

## Good to know

- **`--interface`** sends the queries from a given interface (`--interface eth1`, or `--interface "Ethernet 2"` on Windows) or from one of this machine's addresses (`--interface 10.0.0.5`) - to check a time server as it is reached from another network. The server's name is still looked up through the system's resolver. An interface name that does not exist is a failed check (exit `1`) that lists the names that do. The first line says what the checks send from (`source interface=eth1 addresses=[...]`), and the JSON records it in `input_params.interface`. See [Sending from an interface](usage.md#sending-from-an-interface-interface).
- **`Ctrl+C` shows how far it got.** With a large `--count`, the run stops, prints an `interrupted` line and its `done` line, and exits `1` (cut short); an attempt still in flight is dropped, not counted as a failure - see [Stopping early](usage.md#stopping-early).
- **An answer that cannot be trusted is a failed query, not a result.** That covers: a reply that does not echo this request's timestamp (someone else's packet, or a spoof); a "kiss-o'-death" (stratum 0 with a code such as `RATE` - the server asks you to slow down - or `DENY`); a server that reports itself unsynchronized (leap indicator `3`, or stratum 16); and a reply with no transmit time.
- **Be gentle with public servers.** Many limit how often one address may ask; a `RATE` reply means you asked too often. The default `--delay` of a second already keeps `--count` polite; do not run it in a tight loop.
- **Firewalls** often block outbound UDP 123. If you get timeouts everywhere, that is the first thing to check.
- **This reads the clock, it does not set it.** Use your operating system's time service (`chronyd`, `systemd-timesyncd`, `w32time`, `timed`) for that.
- SNTP asks each server once. It does not do NTP's filtering across many samples, so treat a single reading as a good estimate, and use `--count` to see how much it varies.
