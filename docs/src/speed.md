---
title: speed
lead: Measure the throughput between two of your machines - TCP, or UDP with loss and jitter - with shint on both ends.
description: shint speed measures the TCP or UDP throughput between two machines running shint, in each direction or both at once, with several streams, loss and jitter, as iperf3 does.
section: Commands
order: 16
nav: speed
---

## What it does

"Is the network slow, or is it the application?" usually takes `iperf3`, which has to be installed on both machines. `shint speed` answers it with the binary you already have: start `shint listen speed` on one machine, run `shint speed <host>` on the other, and it reports how many bits a second got through, each second and in total.

```bash
# on the far machine
shint listen speed

# on this one
shint speed far-host
```

By default this machine sends for 10 seconds over one TCP connection, and the far one counts what arrives. `--reverse` makes the far machine send, `--bidir` sends both ways at once, and `--streams` opens several connections. `--udp` sends datagrams at a fixed rate and reports how many were lost, how many came out of order, and the jitter.

It is **not an internet speed test**: there is no public server, only the path between two machines you run shint on. And it is **not iperf3-compatible**: `shint speed` talks to `shint listen speed` only.

## Syntax

```bash
shint speed <host> [port] [--reverse|--bidir] [--streams N] [--duration S] [--interval S] [--omit S] [--udp --bitrate RATE] [--bitrate RATE] [--bs SIZE] [--json]
shint listen speed [port] [--bind ADDR] [--count N] [--max-duration S] [--max-streams N] [--max-bitrate RATE] [--json]
```

The port is `5201` on both sides unless you give another. It is the port iperf3 uses, so a firewall rule made for iperf3 already lets it through.

### `shint speed`

| Flag | Default | Meaning |
|---|---|---|
| `-R`, `--reverse` | off | The far machine sends and this one receives: the **download** direction. |
| `--bidir` | off | Both directions at once, each on its own connections. Not with `--reverse`. |
| `-P`, `--streams N` | `1` | Connections at once in each direction (for UDP, flows from their own ports), 1 to 128. One TCP connection often cannot fill a long, fast path; several usually can. |
| `--duration S` | `10` | Seconds to send for. The listener refuses a test longer than its `--max-duration` (60 by default). |
| `--interval S` | `1` | Seconds between `interval` lines, at least `0.1`. `0.5` works. |
| `--omit S` | `0` | Seconds at the start left out of the totals, while TCP's slow start ramps up. Their `interval` lines are still printed, marked `omitted=true`. Must be less than `--duration`. |
| `-u`, `--udp` | off | UDP datagrams instead of TCP. Needs `--bitrate`: without a rate it would flood the path. |
| `-b`, `--bitrate RATE` | none | Bits a second in each direction: `100M`, `1.5G`, `800K` (thousands, as rates are counted, not 1024s). Required with `--udp`; with TCP it paces the sender instead of letting it go as fast as it can. The listener refuses a rate over its `--max-bitrate`. |
| `--bs SIZE` | `128K` TCP, `1400` UDP | TCP: the size of each write, up to `1M`. UDP: each datagram's payload, 32 to 65507 bytes. `1400` fits in a 1500-byte Ethernet frame with room for the headers; bigger datagrams are split into IP fragments, and losing one fragment loses the datagram. |

Of the [shared flags](usage.md#flags-shared-by-every-command), `--json`, `-4` and `-6` apply. `--timeout` does not: the handshake has a fixed 5 seconds, and the test itself lasts `--duration`.

### `shint listen speed`

| Flag | Default | Meaning |
|---|---|---|
| `--bind ADDR` | `0.0.0.0` | Address to listen on: `127.0.0.1` keeps it to this machine. Bound to anything else, it says so as it starts. |
| `--count N` | `0` | Stop after N tests (`0`: until Ctrl+C). A refused test does not count. |
| `--max-duration S` | `60` | The longest test it allows, in seconds. |
| `--max-streams N` | `16` | The most streams it allows in each direction, 1 to 128. |
| `--max-bitrate RATE` | `1G` | The highest rate it allows for UDP and for paced TCP, in each direction. A TCP test with no `--bitrate` is not limited: TCP slows itself down when the path is full. |

It runs one test at a time: a second client while one runs is refused, and told to try again when it ends. `--echo` and `--timeout` do not apply.

## What it reports

On `shint speed`'s side:

| Line | Meaning |
|---|---|
| `start` | The server, the direction (`upload`, `download` or `both`), `protocol`, `streams`, `duration` and `interval`. |
| `interval` | Each `--interval`: the time span, `bytes` received in it and the `bitrate`. For UDP also `datagrams`, `lost`, `loss`, `out_of_order` and `jitter`. |
| `stream` | With `--streams` above 1: each stream's total at the end. |
| `result` | Each direction's total: `duration`, `bytes`, `bitrate`, and `sent`, what the sender sent. For UDP also the datagram fields and `sent_datagrams`. |

On the listener's side, one `test` line per test with the client, the settings and the rate in each direction (and the loss, for UDP), a `WARN refused` line for each refused test, and a `done` line with `tests`, `failed` and `refused` when it stops.

### How it measures

- **It counts what the receiving program got** - the bytes `read` returned - not what the sender wrote or what the network card saw. That is goodput: what an application on that machine would get. It leaves out TCP's and IP's own headers and anything sent again after a loss.
- **The receiver times it.** Each direction's rate is the bytes received over the receiver's time, from the first byte to the last. That is why a TCP `duration` can be a little longer than `--duration` (`5.129s` for 5 seconds): the sender stops on time, and the receiver keeps counting what was still in the buffers and on the wire.
- **`sent` includes everything the sender sent**, the `--omit` seconds too. Without `--omit`, a TCP `sent` equals `bytes`: TCP delivers all of it. A UDP `sent` larger than `bytes` is the loss.
- **The data is random**, so a link or VPN that compresses cannot make the path look faster than it is.
- **UDP loss is counted per datagram.** Each datagram carries a sequence number. A gap is counted as lost and a late datagram as out of order. `jitter` is the RFC 3550 estimate: how much the time between datagrams varied on the way, smoothed so that one late datagram moves it only a little.
- **`--bitrate` paces the sender** evenly through each second rather than sending in bursts. A sender that falls behind - a timer that woke late, as on a busy machine or a system whose clock ticks only 100 times a second - sends at once until it has caught up; a stall longer than its timers' lateness (10 to 100 ms) is lost, not made up in one burst. A machine that cannot send as fast as `--bitrate` sends what it can: `sent` shows how much went out, so a rate short of `--bitrate` with no loss is the sender's limit, not the path's. So a UDP test at `200M` on a path that carries 200M shows no loss, and one over the path's capacity shows the excess as loss.
- **`bits_per_s` is in bits, `bytes` in bytes**: `bytes=52.4MiB` in one second is `bitrate=439.6Mbit/s` (52.4 × 1,048,576 × 8). Rates use thousands (`M` is 1,000,000); byte counts use 1024s (`MiB`), as `disk` does.

## Examples

### Upload: this machine to the far one

```bash
shint speed 192.168.1.110 --duration 5
```

```text
Sun Dec 13 11:05:23 CST 2026: [speed] OK dns resolved host=192.168.1.110 addresses=1 ips=[192.168.1.110] time=20.208µs
Sun Dec 13 11:05:23 CST 2026: [speed] OK start server=192.168.1.110:5201 direction=upload protocol=tcp streams=1 duration=5s interval=1s
Sun Dec 13 11:05:24 CST 2026: [speed] OK interval direction=upload time=0.00-1.00s bytes=39.7MiB bitrate=333.0Mbit/s
Sun Dec 13 11:05:25 CST 2026: [speed] OK interval direction=upload time=1.00-2.00s bytes=62.8MiB bitrate=526.8Mbit/s
Sun Dec 13 11:05:26 CST 2026: [speed] OK interval direction=upload time=2.00-3.00s bytes=51.6MiB bitrate=432.7Mbit/s
Sun Dec 13 11:05:27 CST 2026: [speed] OK interval direction=upload time=3.00-4.00s bytes=52.4MiB bitrate=439.6Mbit/s
Sun Dec 13 11:05:28 CST 2026: [speed] OK interval direction=upload time=4.00-5.13s bytes=59.8MiB bitrate=444.6Mbit/s
Sun Dec 13 11:05:28 CST 2026: [speed] OK result direction=upload duration=5.129s bytes=266.3MiB bitrate=435.6Mbit/s sent=266.3MiB
```

A Mac to a Linux virtual machine on the same home network: about 435 Mbit/s. The first second is lower while TCP ramps up; `--omit 1` would leave it out of the total.

### Download, four streams

```bash
shint speed 192.168.1.110 --duration 3 --reverse --streams 4
```

```text
Sun Dec 13 11:05:28 CST 2026: [speed] OK start server=192.168.1.110:5201 direction=download protocol=tcp streams=4 duration=3s interval=1s
Sun Dec 13 11:05:29 CST 2026: [speed] OK interval direction=download time=0.00-1.00s bytes=51.6MiB bitrate=432.6Mbit/s
Sun Dec 13 11:05:30 CST 2026: [speed] OK interval direction=download time=1.00-2.00s bytes=51.1MiB bitrate=428.9Mbit/s
Sun Dec 13 11:05:31 CST 2026: [speed] OK interval direction=download time=2.00-3.25s bytes=64.1MiB bitrate=428.6Mbit/s
Sun Dec 13 11:05:31 CST 2026: [speed] OK stream direction=download stream=1 bytes=53.5MiB bitrate=137.8Mbit/s
Sun Dec 13 11:05:31 CST 2026: [speed] OK stream direction=download stream=2 bytes=43.7MiB bitrate=112.5Mbit/s
Sun Dec 13 11:05:31 CST 2026: [speed] OK stream direction=download stream=3 bytes=24.8MiB bitrate=63.82Mbit/s
Sun Dec 13 11:05:31 CST 2026: [speed] OK stream direction=download stream=4 bytes=44.9MiB bitrate=115.7Mbit/s
Sun Dec 13 11:05:31 CST 2026: [speed] OK result direction=download duration=3.254s bytes=166.8MiB bitrate=429.9Mbit/s sent=166.8MiB
```

Four streams get the same 430 Mbit/s as one, so one connection already fills this path: the limit is the path, not TCP. On a long path - another continent, a VPN - more streams often get more.

### UDP at 200 Mbit/s

```bash
shint speed 192.168.1.110 --duration 3 --udp --bitrate 200M
```

```text
Sun Dec 13 11:05:31 CST 2026: [speed] OK start server=192.168.1.110:5201 direction=upload protocol=udp streams=1 duration=3s interval=1s
Sun Dec 13 11:05:32 CST 2026: [speed] OK interval direction=upload time=0.00-1.00s bytes=23.4MiB bitrate=196.0Mbit/s datagrams=17503 lost=0 loss=0.00% out_of_order=0 jitter=50µs
Sun Dec 13 11:05:33 CST 2026: [speed] OK interval direction=upload time=1.00-2.00s bytes=23.8MiB bitrate=199.8Mbit/s datagrams=17836 lost=0 loss=0.00% out_of_order=0 jitter=186µs
Sun Dec 13 11:05:34 CST 2026: [speed] OK interval direction=upload time=2.00-3.01s bytes=24.0MiB bitrate=200.3Mbit/s datagrams=18010 lost=0 loss=0.00% out_of_order=0 jitter=75µs
Sun Dec 13 11:05:34 CST 2026: [speed] OK result direction=upload duration=3.007s bytes=71.2MiB bitrate=198.7Mbit/s datagrams=53349 lost=0 loss=0.00% out_of_order=0 jitter=75µs sent=71.2MiB sent_datagrams=53349
```

Every datagram arrived, in order, and the time between them varied by well under a millisecond. A voice or video call needs low loss and low jitter far more than a high rate; this is how to check a path for one.

### Both ways at once

```bash
shint speed 192.168.1.110 --duration 3 --bidir
```

```text
Sun Dec 13 11:05:37 CST 2026: [speed] OK result direction=upload duration=3.019s bytes=119.2MiB bitrate=331.3Mbit/s sent=119.2MiB
Sun Dec 13 11:05:37 CST 2026: [speed] OK result direction=download duration=3.07s bytes=55.9MiB bitrate=152.7Mbit/s sent=55.9MiB
```

Together the two directions get about what one got alone, so something on this path is shared between them - Wi-Fi, which uses one channel for both directions, or a busy machine. On a wired, full-duplex path between fast machines each direction gets its full rate.

### What the listener shows

```bash
shint listen speed
```

```text
Sun Dec 13 11:05:19 CST 2026: [listen-speed] OK listening address=0.0.0.0:5201 max_tests=6 max_duration=1m0s max_streams=16 max_bitrate=1.00Gbit/s
Sun Dec 13 11:05:19 CST 2026: [listen-speed] WARN reachable from other machines address=0.0.0.0:5201 note="no authentication: anyone who can reach this port can use it; --bind 127.0.0.1 keeps it to this machine"
Sun Dec 13 11:05:28 CST 2026: [listen-speed] OK test client=192.168.1.205:60029 direction=upload protocol=tcp streams=1 duration=5s upload=435.6Mbit/s
Sun Dec 13 11:05:31 CST 2026: [listen-speed] OK test client=192.168.1.205:60031 direction=download protocol=tcp streams=4 duration=3s download=429.9Mbit/s
Sun Dec 13 11:05:34 CST 2026: [listen-speed] OK test client=192.168.1.205:60036 direction=upload protocol=udp streams=1 duration=3s upload=198.7Mbit/s upload_loss=0.00%
Sun Dec 13 11:05:37 CST 2026: [listen-speed] OK test client=192.168.1.205:60037 direction=both protocol=tcp streams=1 duration=3s upload=331.3Mbit/s download=152.7Mbit/s
Sun Dec 13 11:05:38 CST 2026: [listen-speed] WARN refused client=192.168.1.205:60040 reason="a test may last at most 1m0s here, not 1m30s"
Sun Dec 13 11:05:46 CST 2026: [listen-speed] OK done tests=5 failed=0 refused=1 total_time=27.857199616s
```

`upload` is always from the client to the listener, whichever side runs the command. The refused test asked for 90 seconds; the client was told the same reason and exited `1`.

### JSON

```bash
shint speed 192.168.1.110 --duration 3 --udp --bitrate 100M --json
```

```json
{
  "input_params": {
    "module_name": "speed",
    "host": "192.168.1.110",
    "from_port": 5201,
    "to_port": 5201,
    "protocol": "udp",
    "speed": {
      "direction": "upload",
      "protocol": "udp",
      "streams": 1,
      "duration_ms": 3000,
      "interval_ms": 1000,
      "bitrate_bits_per_s": 100000000,
      "block_size_bytes": 1400
    }
  },
  "module_name": "speed",
  "stats": [
    {
      "direction": "upload",
      "bytes": 37415000,
      "duration_µs": 3007006,
      "bits_per_s": 99540841,
      "datagrams": 26725,
      "lost": 0,
      "loss_percent": 0,
      "out_of_order": 0,
      "jitter_µs": 170.516,
      "sent_bytes": 37415000,
      "sent_datagrams": 26725,
      "intervals": [
        {
          "index": 0,
          "start_µs": 0,
          "end_µs": 1000000,
          "bytes": 12321400,
          "duration_µs": 1000000,
          "bits_per_s": 98571200,
          "datagrams": 8801,
          "lost": 0,
          "loss_percent": 0,
          "out_of_order": 0,
          "jitter_µs": 150.182
        }
      ]
    }
  ],
  "error": ""
}
```

(Shortened: the other shared fields, the DNS lookup and the other two intervals are left out.) `stats` has one entry per direction, upload first. With `--streams` above 1, each direction and each interval also has `streams`, one entry per stream. TCP has no datagram fields. An interval left out by `--omit` has `"omitted": true`. A refused or failed test has an empty `stats` and the reason in `error`.

`listen speed --json` prints one line per test: `client`, `unixtime_µs`, `settings`, `stats` as above, and for a refused test `"refused": true` with the reason in `error`.

## Who can reach it

`listen speed` has no password: **anyone who can reach the port can run a test**, which costs the listener's machine bandwidth and CPU for up to `--max-duration`. So:

- **It only sends to the machine that asked.** Over TCP it sends on the connections the client opened. Over UDP it sends only to the address and ports the client's own datagrams came from, after the client proved, over TCP, that it holds a random token for this test. It cannot be used to send traffic at someone else.
- **Its limits bound the cost.** A test longer, with more streams, or faster than the limits is refused before any data moves, and only one test runs at a time.
- **`--bind 127.0.0.1`** keeps it to this machine; otherwise bind it to the one interface the test should use, and stop it when you are done (`--count 1` stops after one test).

It needs no privileges: as a normal user any port above 1024 works.

## Good to know

- **Run it from both ends.** `--reverse` measures the other direction without moving the command, but a path is often not the same both ways: an asymmetric link, a shaper on one side, a firewall that inspects one direction.
- **One stream lower than several?** One TCP connection is limited by its window: on a path with a long round trip it cannot keep enough data in flight. If `--streams 4` gets much more than `--streams 1`, the path is fine and a single-connection application on it will be slow; tuning the TCP buffers on both machines helps.
- **Loss at a rate the path should carry?** Try a smaller `--bitrate` until the loss stops: that is what the path carries for UDP. Loss at every rate points to a bad link; loss above a rate, to a shaper or a full queue. A receiving machine that is too slow to keep up also shows as loss - watch its CPU.
- **Faster than the network card?** Over loopback (`shint speed 127.0.0.1`) it measures memory and the network stack: tens of Gbit/s, which says nothing about any network.
- **Wi-Fi varies.** Its rate changes second by second, as the `interval` lines show. Use `--duration 30` or more, or wired machines, for a number to compare.
- **A firewall in the way.** If the `start` line is followed by `failed` with `connection refused`, nothing listens there; with a timeout, a firewall is dropping the connection. A UDP test also needs UDP to the same port: if a TCP test works and a UDP test fails, open UDP 5201 too.

## Platforms

`speed` and `listen speed` work on every platform shint is built for: Linux, macOS, Windows, FreeBSD, NetBSD, OpenBSD, Solaris, illumos and AIX. Neither needs privileges.

## Next

Check the path itself with [ping](ping.md) (round trip and loss) and [telnet](telnet.md) (can the port be reached), or see what holds the port with [ss](ss.md).
