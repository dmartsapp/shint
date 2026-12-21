Bugs in the current release that are confirmed and not yet fixed, with a way around each until the fix ships. Fixes come out in patch releases as soon as they are ready; each entry links to its issue and is removed when the fix is released. Permanent limits - what shint does not do by design - are in [Limitations](https://shint.dmarts.app/docs/limitations.html), not here.

Found something that is not listed? Check the [open issues](https://github.com/dmartsapp/shint/issues), then [open one](https://github.com/dmartsapp/shint/issues/new). A security problem goes to the [security policy](https://github.com/dmartsapp/shint/blob/main/SECURITY.md) instead.

*Last checked: Dec 21, 2026 - v4.5.2, the current release.*

## The BSDs, Solaris and illumos: `ping` without an ICMP socket waits before failing ([#153](https://github.com/dmartsapp/shint/issues/153))

**What you see.** In v4.5.0 to v4.5.2, `shint ping` run as a normal user on FreeBSD, NetBSD, OpenBSD, Solaris or illumos - where only root can open an ICMP socket - waits `--delay` (1 second by default) between requests before it reports that it cannot ping, so `--count 5` takes about 4 seconds to fail. The same happens on Linux when the user's group is outside `net.ipv4.ping_group_range`. The output and the exit code are right; only the wait is wrong.

**Why.** go-net's ping kept its pace between requests even when no request could be sent ([go-net#14](https://github.com/dmartsapp/go-net/issues/14)).

**Until it is fixed** (in v4.6.0):

- Run `ping` as root, or use `--count 1`.

## Windows: a closed UDP port reads as `open|filtered` ([#141](https://github.com/dmartsapp/shint/issues/141))

**What you see.** On Windows, `shint udp <host> <port>` reports a port that is closed as `open|filtered` and exits `0`; Linux, macOS and the BSDs say `closed` and exit `1`. In the same way, a DNS server with nothing listening on its port times out (`i/o timeout`) instead of failing at once with `connection refused` - in `shint dns @server`, and in the look-up of the authoritative servers that `telnet` and `web` make.

**Why.** Go switches off Windows' "port unreachable" reports on every UDP socket it opens ([golang/go#5834](https://github.com/golang/go/issues/5834)), so the message that says a port is closed never reaches shint.

**Until it is fixed** (in v4.6.0):

- On Windows, read `open|filtered` as "no answer" - it cannot tell you the port is open. To be sure, run the same check from a Linux or macOS machine, where `closed` is reported.
- For a DNS server, a timeout on Windows can mean "nothing is listening". Lower `--timeout` so that case fails quickly.
