# Roadmap

New features every three months - at the end of March, June, September and December, from v4.7.0 on - and fixes and security patches as soon as they are ready, in patch releases - from v4.7.0 hotfixes and security fixes for the minor before the newest too ([supported versions](SECURITY.md#supported-versions)). **The dates hold**: features freeze two weeks before a release, and one that is not ready by then moves to the next. **A break from Dec 25 to Jan 15**: no releases, and issues and pull requests wait; the [daily vulnerability check](https://shint.dmarts.app/docs/tech-ci.html#the-daily-vulnerability-check) keeps running. Earlier releases are in the [changelog](CHANGELOG.md).

| Release | When | What it brings |
|---|---|---|
| [**v4.3.0**](releases/v4.3.0.md) | Released Nov 17 | `tls`: a server's certificate - chain, trust, names, expiry, protocol and cipher; SBOMs and security reports with every release |
| [**v4.4.0**](releases/v4.4.0.md) | Released Nov 19 | this machine's sockets, routes and neighbours (`ss`, `ip route`, `ip arp`), `nmap` port lists and subnet sweeps, `--interface` to check from a chosen interface, `web --headers-only`, `tls` showing the TLS versions it offered, sweeps of public addresses that warn and are paced by `--delay`, and `web` and `listen` hardened after an outside security review |
| [**v4.5.0**](releases/v4.5.0.md) | Released Dec 12 | shint moves onto go-net, its own network library - `ping` gains `--interface`, statistics on `Ctrl+C` and root on the BSDs and Solaris, and `--delay` now means at once (0) or strictly one at a time |
| [**v4.5.1**](releases/v4.5.1.md) | Released Dec 12 | apt and dnf packages - `sudo apt install shint`, `sudo dnf install shint` - which v4.5.0's release failed to build |
| [**v4.5.2**](releases/v4.5.2.md) | Released Dec 12 | the apt and dnf repository at pkg.dmarts.app - `sudo apt install shint`, `sudo dnf install shint` - which v4.5.1's release built the packages for but could not fill |
| [**v4.6.0**](releases/v4.6.0.md) | Released Dec 24 | `speed` - the throughput between two of your machines; `disk` - how fast a disk reads and writes; and `ss` on FreeBSD, NetBSD and OpenBSD |
| [**v4.7.0**](https://github.com/dmartsapp/shint/blob/release/v4.7.0/branch_readme.md) | Jan 1 - Mar 31 | `inspect` (one command that checks a URL or host layer by layer and says where it breaks) with path diagnostics and DNS propagation, `multipath` (the paths to SAN storage over iSCSI and NVMe over TCP: the devices on each path, which are the same device, offline paths, errors; Fibre Channel and SAS once there is hardware to test them on), bonds and their problems in `ip`, with `--detailed` for hardware details, commands and switches shown only where they work and to a user who may run them, `ipinfo` (who owns an address, answered offline), `ss` on macOS, Solaris and illumos, and `disk` writes to a raw device |
| **v4.8.0** | Apr 1 - Jun 30 | the last release with `listen tcp` - from v5.0.0 that command runs `listen http` - and what else it brings is still to be planned |
| **v5.0.0** | After v4.8.0 | Only changes that break scripts: `--timeout` and `--delay` in seconds, and `listen tcp` runs `listen http` in its place (use `listen http` now) |
| **Later** | | A Scoop package |

Everything keeps the ground rules: one small file, nothing to configure, never root. Ideas are welcome as [issues](https://github.com/dmartsapp/shint/issues).

Back to the [README](readme.md).
