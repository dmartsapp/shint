Which commands and libraries came into shint, and in which release - from the first commit in August 2023, when it was a telnet client, to today. What each command does is in the [documentation](https://shint.dmarts.app/).

## The graph

Read it from the top, oldest first. Each box is a release, with what it brought in:

- a rounded box is a command;
- a box with bars on its sides is a library that shint's networking runs on;
- a dashed box is a change, not a new command.

```mermaid
flowchart TB
  start(["2023-08-20 · first commit, as telnet"])

  subgraph r100["v1.0 · 2023-11-30"]
    direction TB
    c_telnet("telnet")
    c_web("web")
    c_nmap("nmap")
  end

  subgraph r101["v1.0.1 · 2024-07-15"]
    direction TB
    c_ping("ping")
    l_icmp[["shint's own ICMP code"]]
  end

  subgraph r110["v1.1.0 · 2024-07-16"]
    direction TB
    n_pingoff["ping switched off, until its library is complete"]:::note
  end

  subgraph r120["v1.2.0 · 2025-02-01"]
    direction TB
    n_pingon["ping back on"]:::note
    l_gp09[["go-ping v0.9.0"]]
  end

  subgraph r200["v2.0.0 · 2025-06-30"]
    direction TB
    n_sub["flags become subcommands"]:::note
  end

  subgraph r222["v2.2.2e · 2025-09-11"]
    direction TB
    l_gp11[["go-ping v1.1.0, under dmartsapp"]]
  end

  subgraph r300["v3.0.0 · 2026-09-19"]
    direction TB
    c_udp("udp")
    c_ltcp("listen tcp")
    c_ludp("listen udp")
    l_gp111[["go-ping v1.1.1, by version tag"]]
  end

  subgraph r310["v3.1.0 · 2026-09-19"]
    direction TB
    c_lhttp("listen http")
  end

  subgraph r400["v4.0.0 · 2026-09-19"]
    direction TB
    l_gp2[["go-ping/v2 v2.0.0"]]
  end

  subgraph r420["v4.2.0 · 2026-09-21"]
    direction TB
    c_dns("dns")
    c_rdns("rdns")
    c_ip("ip")
    c_cidr("cidr")
    c_ntp("ntp")
    c_wol("wol")
  end

  subgraph r430["v4.3.0 · 2026-11-17"]
    direction TB
    c_tls("tls")
  end

  subgraph r440["v4.4.0 · 2026-11-19"]
    direction TB
    c_route("ip route")
    c_arp("ip arp")
    c_ss("ss")
  end

  subgraph r450["v4.5.0 · 2026-12-12 · go-net v0.3 replaces go-ping"]
    direction TB
    l_gn_dns[["go-net/dns"]]
    l_gn_iface[["go-net/iface"]]
    l_gn_neigh[["go-net/neigh"]]
    l_gn_netlink[["go-net/netlink"]]
    l_gn_ping[["go-net/ping"]]
    l_gn_route[["go-net/route"]]
    l_gn_telnet[["go-net/telnet"]]
    l_gn_udp[["go-net/udp"]]
    l_gn_web[["go-net/web"]]
    l_gn_dns ~~~ l_gn_route
    l_gn_iface ~~~ l_gn_telnet
    l_gn_neigh ~~~ l_gn_udp
    l_gn_netlink ~~~ l_gn_web
    l_gn_ping ~~~ l_gn_web
  end

  subgraph r460["v4.6.0 · 2026-12-24, planned"]
    direction TB
    c_speed("speed")
    c_lspeed("listen speed")
    c_disk("disk")
    l_speed[["go-net/speed v0.3.2"]]
  end

  start --> r100 --> r101 --> r110 --> r120 --> r200 --> r222 --> r300
  r300 --> r310 --> r400 --> r420 --> r430 --> r440 --> r450 --> r460

  classDef note stroke-dasharray: 5 4
  style r460 stroke-dasharray: 5 4
```

## Commands

| Command | First commit | First release |
|---|---|---|
| telnet | [2023&#8209;08&#8209;20](https://github.com/dmartsapp/shint/commit/ce47d2a) | [v1.0](https://github.com/dmartsapp/shint/releases/tag/v1.0), 2023&#8209;11&#8209;30 |
| web | [2023&#8209;08&#8209;23](https://github.com/dmartsapp/shint/commit/bd26272) | [v1.0](https://github.com/dmartsapp/shint/releases/tag/v1.0) |
| nmap | [2023&#8209;11&#8209;05](https://github.com/dmartsapp/shint/commit/ebd39e2) | [v1.0](https://github.com/dmartsapp/shint/releases/tag/v1.0) |
| ping | [2024&#8209;01&#8209;22](https://github.com/dmartsapp/shint/commit/e222f93) | [v1.0.1](https://github.com/dmartsapp/shint/releases/tag/v1.0.1), 2024&#8209;07&#8209;15 - switched off in [v1.1.0](https://github.com/dmartsapp/shint/releases/tag/v1.1.0) the next day, back in [v1.2.0](https://github.com/dmartsapp/shint/releases/tag/v1.2.0), 2025&#8209;02&#8209;01 |
| udp, listen tcp, listen udp | [2026&#8209;09&#8209;19](https://github.com/dmartsapp/shint/commit/4ffd8c5) | [v3.0.0](https://github.com/dmartsapp/shint/releases/tag/v3.0.0), 2026&#8209;09&#8209;19 |
| listen http | [2026&#8209;09&#8209;19](https://github.com/dmartsapp/shint/commit/8bdc075) | [v3.1.0](https://github.com/dmartsapp/shint/releases/tag/v3.1.0), 2026&#8209;09&#8209;19 |
| cidr, ntp, wol | [2026&#8209;09&#8209;20](https://github.com/dmartsapp/shint/commit/9fe6294) | [v4.2.0](https://github.com/dmartsapp/shint/releases/tag/v4.2.0), 2026&#8209;09&#8209;21 |
| rdns | [2026&#8209;09&#8209;20](https://github.com/dmartsapp/shint/commit/fca06fc) | [v4.2.0](https://github.com/dmartsapp/shint/releases/tag/v4.2.0) |
| dns | [2026&#8209;09&#8209;21](https://github.com/dmartsapp/shint/commit/47dd568) | [v4.2.0](https://github.com/dmartsapp/shint/releases/tag/v4.2.0) |
| ip | [2026&#8209;09&#8209;21](https://github.com/dmartsapp/shint/commit/c1ce7c7) | [v4.2.0](https://github.com/dmartsapp/shint/releases/tag/v4.2.0) |
| tls | [2026&#8209;11&#8209;09](https://github.com/dmartsapp/shint/commit/eab0903) | [v4.3.0](https://github.com/dmartsapp/shint/releases/tag/v4.3.0), 2026&#8209;11&#8209;17 |
| ip route, ip arp | [2026&#8209;11&#8209;18](https://github.com/dmartsapp/shint/commit/f332f23) | [v4.4.0](https://github.com/dmartsapp/shint/releases/tag/v4.4.0), 2026&#8209;11&#8209;19 |
| ss | [2026&#8209;11&#8209;18](https://github.com/dmartsapp/shint/commit/65da11b) | [v4.4.0](https://github.com/dmartsapp/shint/releases/tag/v4.4.0) |
| speed, listen speed | [2026&#8209;12&#8209;13](https://github.com/dmartsapp/shint/commit/6ee24b9) | v4.6.0, planned for 2026&#8209;12&#8209;24 |
| disk | [2026&#8209;12&#8209;13](https://github.com/dmartsapp/shint/commit/3dd0731) | v4.6.0, planned for 2026&#8209;12&#8209;24 |

v2.0.0 brought no new command: it turned the flags (`-web`, `-nmap`, `-ping`) into the subcommands shint has today ([d0e5a17](https://github.com/dmartsapp/shint/commit/d0e5a17)).

## Libraries

| Library | First release | Notes |
|---|---|---|
| shint's own ICMP code | [v1.0.1](https://github.com/dmartsapp/shint/releases/tag/v1.0.1), 2024&#8209;07&#8209;15 | For `ping`; switched off in v1.1.0 "until the library is complete" ([95a10dc](https://github.com/dmartsapp/shint/commit/95a10dc)) |
| go-ping v0.9.0 | [v1.2.0](https://github.com/dmartsapp/shint/releases/tag/v1.2.0), 2025&#8209;02&#8209;01 | The library ping waited for; a git submodule from 2025&#8209;02&#8209;05 ([77a6acd](https://github.com/dmartsapp/shint/commit/77a6acd)) |
| go-ping v1.1.0, under dmartsapp | [v2.2.2e](https://github.com/dmartsapp/shint/releases/tag/v2.2.2e), 2025&#8209;09&#8209;11 | The same library, moved to the dmartsapp organization |
| go-ping v1.1.1, by version tag | [v3.0.0](https://github.com/dmartsapp/shint/releases/tag/v3.0.0), 2026&#8209;09&#8209;19 | No longer a submodule: "go-ping is now developed separately and version tags help keep things in order for shint" ([403d51a](https://github.com/dmartsapp/shint/commit/403d51a)) |
| go-ping/v2 v2.0.0 | [v4.0.0](https://github.com/dmartsapp/shint/releases/tag/v4.0.0), 2026&#8209;09&#8209;19 | |
| [go-net](https://go-net.dmarts.app/) v0.3: dns, iface, neigh, netlink, ping, route, telnet, udp, web | [v4.5.0](https://github.com/dmartsapp/shint/releases/tag/v4.5.0), 2026&#8209;12&#8209;12 | Replaces go-ping: one module per capability, shared with theLB ([#70](https://github.com/dmartsapp/shint/issues/70)) |
| go-net/speed v0.3.2 | v4.6.0, planned for 2026&#8209;12&#8209;24 | For `speed` and `listen speed` |

## How the dates were found

- **First commit** is the first commit whose code has the command.
- **First release** is the earliest release tag that has it. Release candidates don't count.
- For `ping`, the releases were also checked for working code, not only the flag: v1.1.0 to v1.1.2 shipped with it switched off.
- A library's first release is the first release whose `go.mod` names it.

The reasons behind these changes are on [Decisions](Decisions).
