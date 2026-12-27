---
title: listen
lead: Start a TCP, UDP or HTTP server on your own machine, so you can test firewalls, load balancers, monitoring and the other shint commands without touching anything real.
description: shint listen runs a local TCP, UDP or minimal JSON HTTP listener that reports every connection, packet or request, with byte counts.
section: Commands
order: 14
nav: listen
---

## What it does

`shint listen` opens a port and reports everything that arrives. It is the counterpart of the other commands: point [`telnet`](telnet.md), [`nmap`](nmap.md), [`udp`](udp.md) or [`web`](web.md) at it (from the same machine or another one) and you get a known, controllable target to check your network, firewall rules, proxies and health checks against.

There are four modes:

| Command | Behaviour |
|---|---|
| `shint listen tcp <port>` | Accepts TCP connections, reports each chunk received, optionally echoes it back. **v4.8.0 is the last release with it**: see [`listen tcp` after v4.8.0](#listen-tcp-after-v4-8-0). |
| `shint listen udp <port>` | Receives UDP datagrams, reports each one, optionally echoes it back. |
| `shint listen http <port>` | A minimal HTTP server: any method on `/` answers `{"status":"ok"}`; any other path answers 404 `{"status":"not found"}`. |
| `shint listen speed [port]` | Answers [`shint speed`](speed.md) throughput tests from another machine, on port 5201 unless another is given. See [Speed](#speed). |

### `listen tcp` after v4.8.0

**v4.8.0 is the last release in which `listen tcp` is a TCP listener of its own** ([#48](https://github.com/dmartsapp/shint/issues/48)). From v5.0.0, `shint listen tcp <port>` runs [`listen http`](#http) on that port, with the same `--bind`, `--count`, `--timeout` and `--json`, and says so on stderr - so a script or CI job that only needs a port that accepts connections (`telnet`, `nmap`, a health check) keeps working. What changes is what comes back: HTTP answers instead of an echo of the bytes received, and JSON lines of `listen http`'s shape. Use `listen http` in anything new; for a raw echo of TCP bytes, `nc -l <port>`. `listen udp` and its `--echo` stay.

Until then, from v4.6.0, `listen tcp` says so each time it starts: one `WARN` line on **stderr**, in text and `--json` mode alike, so stdout - the lines and the JSON a script reads - is exactly what it was. Its help line says it too.

```text
Wed Dec 16 20:08:17 CST 2026: [listen-tcp] WARN v4.8.0 is the last release with listen tcp use="shint listen http 9000" note="from v5.0.0 listen tcp runs listen http on its port" see=https://shint.dmarts.app/docs/listen.html#listen-tcp-after-v4-8-0
```

## Syntax

```bash
shint listen tcp|udp|http <port> [--bind ADDR] [--echo] [--count N] [--timeout S] [--json]
```

| Flag | Default | Meaning |
|---|---|---|
| `--bind ADDR` | `0.0.0.0` | Address to listen on. Use `127.0.0.1` for this machine only, or `::` for IPv6. Bound to anything but loopback, the listener says so as it starts: see [Who can reach it](#who-can-reach-it). |
| `--echo` | off | Send received data back to the sender (`tcp` and `udp`). |
| `--count N` | `0` | Stop after N connections / packets / requests. `0` means keep going until `Ctrl+C`; a negative value is a usage error. |
| `--timeout S` | `5` | `tcp` and `http`: close a connection that has been quiet this long (`http`: also bounds reading a request). `0` disables it; at most 86400 (a day). **No effect on `udp`**: there is no connection to close, so a UDP listener waits for the next datagram however long that takes. |
| `--json` | off | Print one JSON line per event instead of log lines. |

Unlike every other command, `listen` runs until you stop it (its `--count` defaults to `0`), because leaving a server up is usually the point. A summary is printed when it exits.

## TCP

```bash
shint listen tcp 9002 --echo --count 1
```

Send it something from another terminal:

```bash
printf 'hello shint\n' | nc 127.0.0.1 9002
```

```text
Sun Sep 20 01:50:27 MDT 2026: [listen-tcp] OK listening address=0.0.0.0:9002 max_connections=1 echo=true
Sun Sep 20 01:50:27 MDT 2026: [listen-tcp] OK connection accepted remote=127.0.0.1:59324 local=127.0.0.1:9002
Sun Sep 20 01:50:27 MDT 2026: [listen-tcp] OK data received remote=127.0.0.1:59324 bytes_received=12 bytes_sent=12 time_taken=28.708µs preview="hello shint"
Sun Sep 20 01:50:27 MDT 2026: [listen-tcp] OK connection closed remote=127.0.0.1:59324 bytes_received=12 bytes_sent=12
Sun Sep 20 01:50:27 MDT 2026: [listen-tcp] OK done connections=1 bytes_received=12 bytes_sent=12 total_time=410.53875ms
```
`bytes_received` is what arrived, `bytes_sent` is what was echoed back (0 without `--echo`), and `time_taken` is how long handling it took.

**A transfer is a few lines, not thousands.** Data that arrives as one burst - reads that follow each other closely - is logged as **one line**, printed once the connection has been quiet for a tenth of a second (or after a megabyte, so a transfer that never pauses still logs as it goes), and `reads=N` says how many reads it covered. The `preview` is that of the first read, and the totals are exact: a 20 MB upload to `listen tcp` is about twenty lines, the last of which is `connection closed ... bytes_received=20000000`; it used to be nearly five thousand, one for every 4 KB read. Data sent at different moments - typed at a prompt, say - is still one line each, and a single read is logged as shown above, without `reads=`. Echoing is not delayed: every read is echoed as it arrives.

With `--json` every read is one line, unchanged, for whoever consumes them (this run listened on port 9003 and was sent `hello-json`) (this run listened on port 9003 and was sent `hello-json`):

```json
{"protocol":"tcp","remote_address":"127.0.0.1:59327","local_address":"127.0.0.1:9003","bytes_read":11,"bytes_sent":11,"processing_time_µs":25,"preview":"hello-json","unixtime_µs":1789890629205451}
```
A plain `shint telnet 127.0.0.1 9002` connects and closes without sending anything, so it shows up as a connection with zero bytes.

## UDP

```bash
shint listen udp 9001 --echo --count 2
```

Probe it from another terminal (`shint udp 127.0.0.1 9001 --data hello`, and again with `--payload 16`):

```text
Sun Sep 20 01:50:30 MDT 2026: [listen-udp] OK listening address=0.0.0.0:9001 max_packets=2 echo=true
Sun Sep 20 01:50:31 MDT 2026: [listen-udp] OK packet received remote=127.0.0.1:56126 bytes=5 preview=hello
Sun Sep 20 01:50:32 MDT 2026: [listen-udp] OK packet received remote=127.0.0.1:52727 bytes=16 preview=dddddddddddddddd
Sun Sep 20 01:50:32 MDT 2026: [listen-udp] OK done packets=2 bytes_received=21 total_time=2.434746875s
```
## HTTP

```bash
shint listen http 8080
```

Call it with `curl`, a browser, a load balancer's health check, or [`shint web`](web.md):

```bash
shint web http://127.0.0.1:8080/
shint web http://127.0.0.1:8080/missing
shint web -X POST -P '{"name":"shint"}' -H 'Content-Type: application/json' http://127.0.0.1:8080/
```

Each request is reported once it is complete:

```text
Sun Sep 20 01:50:18 MDT 2026: [listen-http] OK listening address=0.0.0.0:8080 max_requests=6
Sun Sep 20 01:50:19 MDT 2026: [listen-http] OK request method=GET path=/ status=200 status_text=OK remote=127.0.0.1:59313 bytes_received=97 bytes_sent=160 time_taken=504.375µs
Sun Sep 20 01:50:20 MDT 2026: [listen-http] OK request method=GET path=/missing status=404 status_text="Not Found" remote=127.0.0.1:59314 bytes_received=104 bytes_sent=175 time_taken=340.042µs
Sun Sep 20 01:50:21 MDT 2026: [listen-http] OK request method=POST path=/ status=200 status_text=OK remote=127.0.0.1:59315 bytes_received=189 bytes_sent=160 time_taken=85.583µs
Sun Sep 20 01:50:21 MDT 2026: [listen-http] OK request method=GET path=/ status=200 status_text=OK remote=127.0.0.1:59316 bytes_received=97 bytes_sent=160 time_taken=73.291µs
Sun Sep 20 01:50:22 MDT 2026: [listen-http] OK request method=GET path=/ status=200 status_text=OK remote=127.0.0.1:59317 bytes_received=97 bytes_sent=160 time_taken=150.042µs
Sun Sep 20 01:50:23 MDT 2026: [listen-http] OK request method=GET path=/ status=200 status_text=OK remote=127.0.0.1:59318 bytes_received=97 bytes_sent=160 time_taken=139.875µs
Sun Sep 20 01:50:23 MDT 2026: [listen-http] OK done requests=6 bytes_received=681 bytes_sent=975 total_time=5.459357042s
```
`bytes_received` and `bytes_sent` are the raw bytes on the connection - request line, headers and body in; status line, headers and body out - counted the same way [`web`](web.md#bytes-sent-and-received) counts its own. Compare the first request above (97 in, 160 out) with the client's output for the same request: they match exactly. `time_taken` is how long the server spent handling the request.

With `--json`, one line per request:

```json
{"method":"GET","path":"/","status_code":200,"status_text":"OK","remote_address":"127.0.0.1:59321","bytes_received":97,"bytes_sent":160,"processing_time_µs":189,"unixtime_µs":1789890626321434}
```
### A request that was not served

A connection that sends bytes but does not become a request the listener answers is still a request somebody sent - a broken client, a proxy, a probe - so it is an `ERROR` line and it counts towards `--count`:

```text
[listen-http] ERROR request rejected status=400 status_text="Bad Request" remote=127.0.0.1:59420 bytes_received=11 bytes_sent=103 error="the request could not be read: answered 400 Bad Request"
[listen-http] ERROR request rejected method=POST path=/c status=400 status_text="Bad Request" remote=127.0.0.1:59421 bytes_received=93 bytes_sent=103 error="the request body could not be read: invalid byte in chunk length"
[listen-http] ERROR request incomplete method=POST path=/up remote=127.0.0.1:59422 bytes_received=57 bytes_sent=0 error="the client did not finish sending the request: i/o timeout"
```

| Line | It means |
|---|---|
| `request rejected` | What arrived could not be read as HTTP - a request line that is not one, a header that is too large, framing that cannot be parsed - and the client was answered `400` (or the `431` and the like Go's HTTP server picks). `method` and `path` are there when the request line was read. |
| `request incomplete` | The client stopped before it finished: the header or the body was cut off (the connection closed, was reset, or went quiet for `--timeout`). Nothing was answered, so `bytes_sent` is 0 - it is never logged as an answered request. |

A connection that sends nothing at all - `telnet`, `nmap`, a load balancer's TCP check - is not a request: it is not logged and does not count. With `--json` each of these is an event with `error` set (see [Output formats](output.md#listener-events)), so `--count 1` ends after the first request of any kind.

### What the HTTP listener does not do

It is deliberately dumb, so it behaves the same every time:

- It uses only the request line (method and path) to decide between `200` and `404`. **It never parses or acts on headers or bodies** - conditional headers such as `If-None-Match`, `Range` or `Accept-Encoding` change nothing, and the response carries no `ETag` or `Last-Modified`. The request body is read and discarded unseen, so a large upload finishes before the answer and the byte count is complete.
- Every response closes the connection (`Connection: close`), so each connection carries exactly one request.
- There is no request echo: the answer is always the small fixed status document.

## Speed

`shint listen speed` is the far end of [`shint speed`](speed.md): it answers throughput tests, one at a time, TCP and - while a UDP test runs - UDP on the same port number. Its own flags set the limits a test must stay within; a test over them is refused before any data moves, and the client is told why:

```bash
shint listen speed [port] [--bind ADDR] [--count N] [--max-duration S] [--max-streams N] [--max-bitrate RATE] [--json]
```

| Flag | Default | Meaning |
|---|---|---|
| `--max-duration S` | `60` | The longest test allowed, in seconds. |
| `--max-streams N` | `16` | The most streams allowed in each direction, 1 to 128. |
| `--max-bitrate RATE` | `1G` | The highest rate allowed for UDP and paced TCP, in bits a second in each direction (`100M`, `1G` ...). |

`--count` counts tests (a refused one does not count); `--echo` and `--timeout` do not apply. It prints one `test` line per test, a `WARN refused` line per refusal and a `done` line at the end; [speed](speed.md#what-the-listener-shows) has an example and [Who can reach it](speed.md#who-can-reach-it) what it does and does not send.

## Who can reach it

By default a listener binds every interface (`0.0.0.0`) - checking that a port can be reached *from another machine* is what `listen` is for - and it has no authentication: anyone who can reach the port can use it. So, bound to anything but loopback, it says so as it starts:

```text
Tue Nov 17 16:02:11 CST 2026: [listen-http] WARN reachable from other machines address=0.0.0.0:8080 note="no authentication: anyone who can reach this port can use it; --bind 127.0.0.1 keeps it to this machine"
```

`--bind 127.0.0.1` keeps it to this machine. `--timeout` (5 seconds by default) closes a connection that has gone quiet - for `http`, it also bounds reading a request - so nobody holds one open; `--timeout 0` removes that, so keep it for a listener only you can reach.

## Good to know

- **The `preview` is always one safe line.** Plain text is shown as it is; anything else is shown escaped - `\n`, `\r`, `\t`, `\xNN` for other control characters and for bytes that are not valid text, `\uNNNN` for other non-printable characters - and long payloads are cut at 120 bytes with `...`. A binary packet (see [`wol`](wol.md) for a real one) cannot garble your terminal, and a payload cannot pass off a line break or an escape sequence as your terminal's or the log's own.
- **Ports below 1024** normally need administrator rights (or a capability) on Linux; other systems vary. Use a high port such as 8080 or 9000 to avoid the question.
- **Firewalls.** macOS and Windows may ask whether to allow incoming connections the first time; choose the network scope you intend. Bind to `127.0.0.1` when you only want to test locally.
- **IPv6.** `--bind ::` listens on IPv6 (and, on macOS and Linux, IPv4 as well).
- **Docker.** Publish the port so it is reachable from outside: `docker run --rm -p 8080:8080 farhansabbir/shint listen http 8080`.
- **Exit status** is `0` when the listener finishes normally (its `--count` reached, or `Ctrl+C`) and `1` if the port cannot be bound, for example because it is already in use.
