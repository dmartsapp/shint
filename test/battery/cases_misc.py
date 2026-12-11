"""cidr, ntp, rdns and wol: subnets worked out offline, NTP servers on loopback that
answer, lie, refuse and go silent, reverse lookups from the hosts file, and magic
packets caught by a loopback sink."""
import json
import re

import servers
from runner import add, add_func, fmt, spawn

FAST = ["--delay", "0", "--timeout", "2"]


def doc(r):
    return json.loads(r["out"])


# ---------------- T: cidr (no network at all)
def cidr(cid, args, **kw):
    add("T." + cid, ["cidr"] + args, group="T cidr", max=5, **kw)


cidr("v4-host-bits", ["192.168.1.10/24"], rc=0, contains=["network=192.168.1.0/24", "netmask=255.255.255.0", "broadcast=192.168.1.255",
     "addresses=256", "hosts=254", "first_host=192.168.1.1", "last_host=192.168.1.254", "kind=private", "prefixes=1"])
cidr("v4-slash-31", ["10.0.0.0/31"], rc=0, contains=["addresses=2", "hosts=2"])
cidr("v4-slash-32", ["192.0.2.7/32"], rc=0, contains=["addresses=1", "hosts=1", "kind=documentation"])
cidr("v4-bare-address", ["192.168.1.10"], rc=0, contains=["network=192.168.1.10/32"])
cidr("v4-slash-0", ["0.0.0.0/0"], rc=0, contains=["addresses=4294967296"])
cidr("cgnat", ["100.64.0.0/10"], rc=0, contains=["kind=shared"])
cidr("loopback", ["127.0.0.0/8"], rc=0, contains=["kind=loopback"])
cidr("v6", ["2001:db8::/32"], rc=0, contains=["family=ipv6", "addresses=79228162514264337593543950336"])
cidr("v6-link-local", ["fe80::/10"], rc=0, contains=["kind=link-local"])
cidr("several", ["10.0.0.0/8", "2001:db8::/32", "192.168.0.0/16"], rc=0, contains=["prefixes=3"])
cidr("json", ["2001:db8::/32", "10.0.0.0/8", "--json"], rc=0,
     check=lambda r: None if [s["network"] for s in doc(r)["stats"]] == ["2001:db8::/32", "10.0.0.0/8"] else "unexpected JSON stats")
cidr("zone-refused", ["fe80::1%eth0/64"], rc=2)
cidr("length-33", ["10.0.0.0/33"], rc=2)
cidr("length-129", ["2001:db8::/129"], rc=2)
cidr("garbage", ["not-a-prefix"], rc=2)
cidr("no-arg", [], rc=2)
cidr("one-bad-of-two", ["10.0.0.0/8", "10.0.0.0/99"], rc=2)


# ---------------- Q: ntp against loopback servers
def ntp(cid, port, extra=(), **kw):
    kw.setdefault("max", 10)
    add("Q." + cid, ["ntp", "127.0.0.1", "--port", "{%s}" % port] + FAST + list(extra), group="Q ntp", **kw)


ntp("answers", "ntp_ok", rc=0, contains=["OK response", "stratum=2", "reference=192.0.2.123", "queries=1 answered=1"])
ntp("max-offset-passes", "ntp_ok", ["--max-offset", "500"], rc=0)


def ten_seconds_ahead(r):
    m = re.search(r"offset=\+([0-9.]+)s ", r["out"])
    return None if m and 9.9 < float(m.group(1)) < 10.1 else "the offset is not about +10s"


ntp("far-clock-reported", "ntp_far", rc=0, check=ten_seconds_ahead)
ntp("far-clock-over-max-offset", "ntp_far", ["--max-offset", "500"], rc=1, contains=["is larger than --max-offset 500ms"])
ntp("kiss-of-death", "ntp_kod", rc=1, contains=["kiss-o'-death", "RATE"])
ntp("unsynchronized", "ntp_unsync", rc=1, contains=["unsynchronized"])
ntp("wrong-origin", "ntp_wrong_origin", rc=1, contains=["originate timestamp"])
ntp("silent", "udp_silent", rc=1, contains=["ERROR query failed"], max=8)
ntp("closed", "udp_closed", rc=1, contains=["ERROR query failed"])
ntp("count-3", "ntp_ok", ["--count", "3"], rc=0, contains=["attempt=3/3", "queries=3 answered=3"])
ntp("json", "ntp_ok", ["--json"], rc=0,
    check=lambda r: None if doc(r)["stats"][0]["success"] and doc(r)["stats"][0]["stratum"] == 2 else "unexpected JSON stats")
ntp("first-attempt-at-once", "ntp_ok", [], rc=0, max=2)  # --delay 0 in FAST; see Q.default-delay-first-at-once
add("Q.default-delay-first-at-once", ["ntp", "127.0.0.1", "--port", "{ntp_ok}", "--timeout", "2"], rc=0, group="Q ntp", max=0.9)
add("Q.port-0", ["ntp", "127.0.0.1", "--port", "0"], rc=2, group="Q ntp", max=5)
add("Q.port-65536", ["ntp", "127.0.0.1", "--port", "65536"], rc=2, group="Q ntp", max=5)
add("Q.no-arg", ["ntp"], rc=None, group="Q ntp", max=60, timeout=60)  # a public pool by default, or a usage error
add("Q.ipv6-only-ipv4-literal", ["ntp", "127.0.0.1", "-6"], rc=2, group="Q ntp", max=5)


# ---------------- R: rdns from the hosts file (127.0.0.1 is localhost everywhere)
def rdns(cid, args, **kw):
    kw.setdefault("max", 10)
    add("R." + cid, ["rdns"] + args + ["--delay", "0"], group="R rdns", **kw)


rdns("localhost", ["127.0.0.1"], rc=0, contains=["query=1.0.0.127.in-addr.arpa.", "localhost", "lookups=1 resolved=1"])
rdns("count-2", ["127.0.0.1", "--count", "2"], rc=0, contains=["attempt=2/2", "lookups=2 resolved=2"])
rdns("json", ["127.0.0.1", "--json"], rc=0,
     check=lambda r: None if doc(r)["stats"][0]["success"] and any("localhost" in n for n in doc(r)["stats"][0]["names"]) else "unexpected JSON stats")
rdns("documentation-address-has-no-name", ["192.0.2.1", "--timeout", "3"], rc=1, contains=["ERROR reverse lookup failed"], max=20)
rdns("bad-name", ["no-such-host.invalid"], rc=1, contains=["ERROR"], max=20)
add("R.default-delay-first-at-once", ["rdns", "127.0.0.1"], rc=0, group="R rdns", max=0.9)
add("R.no-arg", ["rdns"], rc=2, group="R rdns", max=5)
add("R.two-args", ["rdns", "127.0.0.1", "extra"], rc=2, group="R rdns", max=5)


# ---------------- S: wol, caught by a loopback sink
def wol(cid, args, **kw):
    add("S." + cid, ["wol"] + args + ["--delay", "0"], group="S wol", max=5, **kw)


W = ["--broadcast", "127.0.0.1", "--port", "{wol_sink}"]
wol("sent", ["aa:bb:cc:dd:ee:ff"] + W, rc=0, contains=["magic packet sent", "mac=aa:bb:cc:dd:ee:ff", "bytes=102", "packets_sent=1"])
wol("dash-form", ["AA-BB-CC-DD-EE-FF"] + W, rc=0, contains=["mac=aa:bb:cc:dd:ee:ff"])
wol("count-3", ["aa:bb:cc:dd:ee:ff", "--count", "3"] + W, rc=0, contains=["packets_sent=3"])
wol("json", ["aa:bb:cc:dd:ee:ff", "--json"] + W, rc=0,
    check=lambda r: None if doc(r)["stats"][0]["success"] and doc(r)["stats"][0]["bytes_sent"] == 102 else "unexpected JSON stats")
wol("bad-mac", ["zz:bb"] + W, rc=2)
wol("short-mac", ["aa:bb:cc:dd:ee"] + W, rc=2)
wol("ipv6-refused", ["aa:bb:cc:dd:ee:ff", "-6"] + W, rc=2)
wol("ipv6-broadcast-refused", ["aa:bb:cc:dd:ee:ff", "--broadcast", "::1"], rc=2)
wol("port-0", ["aa:bb:cc:dd:ee:ff", "--broadcast", "127.0.0.1", "--port", "0"], rc=2)
add("S.no-arg", ["wol"], rc=2, group="S wol", max=5)
add("S.default-delay-first-at-once", ["wol", "aa:bb:cc:dd:ee:ff"] + W, rc=0, group="S wol", max=0.9)


def magic_packet():
    """The packet itself: six 0xff bytes, then the MAC sixteen times."""
    before = len(servers.WOL_RECEIVED)
    rc, out, err, _ = spawn(fmt(["wol", "01:23:45:67:89:ab", "--delay", "0"] + W), 10, None, None)
    if rc != 0:
        return ["wol exited %r: %s" % (rc, (out + err)[:200])]
    import time
    for _ in range(50):
        if len(servers.WOL_RECEIVED) > before:
            break
        time.sleep(0.02)
    got = [p for p in servers.WOL_RECEIVED[before:] if p[6:12] == bytes.fromhex("0123456789ab")]
    if not got:
        return ["the sink caught no packet for 01:23:45:67:89:ab"]
    want = b"\xff" * 6 + bytes.fromhex("0123456789ab") * 16
    return None if got[0] == want else ["not a magic packet: %r" % got[0][:24]]


add_func("S.magic-packet-bytes", magic_packet, group="S wol")
