# Known issues

Bugs in the current release that are confirmed and not yet fixed, with a way around each until the fix ships. Fixes come out in patch releases as soon as they are ready; each entry links to its issue and is removed when the fix is released. Permanent limits - what shint does not do by design - are in [Limitations](https://shint.dmarts.app/docs/limitations.html), not here.

Found something that is not listed? Check the [open issues](https://github.com/dmartsapp/shint/issues), then [open one](https://github.com/dmartsapp/shint/issues/new). A security problem goes to the [security policy](https://github.com/dmartsapp/shint/blob/main/SECURITY.md) instead.

*Last checked: Dec 18, 2026 - v4.5.2, the current release.*

## Windows: a closed UDP port reads as `open|filtered` ([#141](https://github.com/dmartsapp/shint/issues/141))

**What you see.** On Windows, `shint udp <host> <port>` reports a port that is closed as `open|filtered` and exits `0`; Linux, macOS and the BSDs say `closed` and exit `1`. In the same way, a DNS server with nothing listening on its port times out (`i/o timeout`) instead of failing at once with `connection refused` - in `shint dns @server`, and in the look-up of the authoritative servers that `telnet` and `web` make.

**Why.** Go switches off Windows' "port unreachable" reports on every UDP socket it opens ([golang/go#5834](https://github.com/golang/go/issues/5834)), so the message that says a port is closed never reaches shint.

**Until it is fixed:**

- On Windows, read `open|filtered` as "no answer" - it cannot tell you the port is open. To be sure, run the same check from a Linux or macOS machine, where `closed` is reported.
- For a DNS server, a timeout on Windows can mean "nothing is listening". Lower `--timeout` so that case fails quickly.
