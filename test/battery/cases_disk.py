"""disk: short runs in a throw-away directory (direct I/O where the filesystem allows it, buffered
where it does not), every flag at its limits, and the targets it must refuse. Raw devices need a
spare disk and privileges, so they are tested by hand (docs/src/disk.md)."""
import json
import os

from runner import add, add_func, fmt, spawn

QUICK = ["--size", "4M", "--duration", "1"]


def doc(r):
    return json.loads(r["out"])


def disk(cid, args, **kw):
    kw.setdefault("max", 10)
    add("U." + cid, ["disk", "{disk_dir}"] + args, group="U disk", **kw)


def phases(*want):
    def check(r):
        got = [(s["phase"], s["direction"]) for s in doc(r)["stats"]]
        return None if got == list(want) else "phases %s, want %s" % (got, list(want))
    return check


def left_nothing(r):
    left = [n for n in os.listdir(fmt(["{disk_dir}"])[0]) if n.startswith("shint-disk-")]
    return "left behind: %s" % left if left else None


disk("default-write-then-read", QUICK, rc=0, max=12,
     contains=["write ", "read ", "iops=", "p99=", "removed "], absent=["kept "])
disk("json-two-phases", QUICK + ["--json"], rc=0, max=12,
     check=phases(("write", "write"), ("read", "read")))
disk("read-only", QUICK + ["--read", "--json"], rc=0, check=phases(("read", "read")))
disk("write-only", QUICK + ["--write", "--json"], rc=0, check=phases(("write", "write")))
disk("mix-70", QUICK + ["--mix", "70", "--json"], rc=0, check=phases(("mixed", "read"), ("mixed", "write")))
disk("read-and-write-is-both", QUICK + ["--read", "--write", "--json"], rc=0, max=12,
     check=phases(("write", "write"), ("read", "read")))
disk("mix-0", QUICK + ["--mix", "0"], rc=0)
disk("mix-100", QUICK + ["--mix", "100"], rc=0)
disk("seq", QUICK + ["--seq", "--json"], rc=0,
     check=lambda r: None if all(s["pattern"] == "sequential" and s["block_size_bytes"] == 1 << 20 for s in doc(r)["stats"])
     else "sequential runs use 1M blocks by default")
disk("rand-4k-default", QUICK + ["--write", "--json"], rc=0,
     check=lambda r: None if doc(r)["stats"][0]["pattern"] == "random" and doc(r)["stats"][0]["block_size_bytes"] == 4096
     else "random runs use 4K blocks by default")
disk("jobs-4", QUICK + ["--jobs", "4", "--write", "--json"], rc=0,
     check=lambda r: None if doc(r)["stats"][0]["jobs"] == 4 and doc(r)["stats"][0]["working_set_bytes"] == 4 << 20 else "jobs or working set wrong")
disk("bs-64k", QUICK + ["--bs", "64K", "--read"], rc=0)
disk("latency-ordered", QUICK + ["--write", "--json"], rc=0,
     check=lambda r: None if (lambda l: l["min"] <= l["p50"] <= l["p90"] <= l["p99"] <= l["p99_9"] <= l["max"])(doc(r)["stats"][0]["latency_µs"])
     else "latency percentiles out of order")
disk("cleans-up", QUICK + ["--write"], rc=0, check=left_nothing, serial=True)


def keep_leaves_files():
    rc, out, err, _ = spawn(fmt(["disk", "{disk_dir}", "--keep", "--write"] + QUICK + ["--json"]), timeout=30)
    if rc != 0:
        return ["exit %s: %s" % (rc, err.strip()[-200:])]
    kept = [n for n in os.listdir(fmt(["{disk_dir}"])[0]) if n.startswith("shint-disk-")]
    for n in kept:
        d = os.path.join(fmt(["{disk_dir}"])[0], n)
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        os.rmdir(d)
    return None if len(kept) == 1 else ["--keep left %d directories, want 1" % len(kept)]


add_func("U.keep-leaves-files", keep_leaves_files, group="U disk")


def targets(*want):
    def check(r):
        got = [(s["phase"], s["kind"]) for s in doc(r)["stats"]]
        return None if got == list(want) else "stats %s, want %s" % (got, list(want))
    return check


def totals_add_up(r):
    st = doc(r)["stats"]
    if len(st) != 3:
        return "%d stats, want two folders and a total" % len(st)
    a, b, t = st
    if t["target"] != "total" or t["targets"] != 2 or t["ops"] != a["ops"] + b["ops"] or t["jobs"] != a["jobs"] + b["jobs"]:
        return "total %s does not add up %s and %s" % (t, a["ops"], b["ops"])
    return None


def stat_check(test, why):
    return lambda r: None if all(test(s) for s in doc(r)["stats"]) else why


# several folders at once; --rate; --randombs; --smallfiles
disk("two-folders-at-once", ["{disk_dir}"] + QUICK + ["--write", "--json"], rc=0, check=totals_add_up)
disk("two-folders-both-phases", ["{disk_dir}"] + QUICK + ["--json"], rc=0, max=12,
     check=targets(("write", "directory"), ("write", "directory"), ("write", "total"),
                   ("read", "directory"), ("read", "directory"), ("read", "total")))
disk("rate-50", QUICK + ["--rate", "50", "--jobs", "2", "--write", "--json"], rc=0,
     check=stat_check(lambda s: 50 <= s["ops"] <= 102 and s["rate_per_job"] == 50, "--rate 50 for 2 jobs and 1s should make about 100 writes"))
disk("randombs", QUICK + ["--randombs", "4K-64K", "--json"], rc=0, max=12,
     check=stat_check(lambda s: s["block_size_bytes"] == 0 and s["block_size_min_bytes"] == 4096 and s["block_size_max_bytes"] == 65536
                      and 4096 < s["bytes"] // s["ops"] < 65536 and s["bytes"] % 4096 == 0, "I/O sizes not spread across 4K-64K"))
disk("randombs-seq", QUICK + ["--randombs", "8K-1M", "--seq", "--read"], rc=0)
disk("randombs-one-size", QUICK + ["--randombs", "16K-16K", "--write", "--json"], rc=0,
     check=stat_check(lambda s: s["bytes"] == s["ops"] * 16384, "--randombs 16K-16K is always 16K"))
disk("smallfiles", ["--smallfiles", "--duration", "1", "--json"], rc=0, max=12,
     check=phases(("create", "write"), ("read", "read"), ("delete", "delete")))
disk("smallfiles-cleans-up", ["--smallfiles", "--duration", "1"], rc=0, max=12, check=left_nothing, serial=True)
disk("smallfiles-sizes", ["--smallfiles", "--size", "1500", "--jobs", "3", "--duration", "1", "--json"], rc=0, max=12,
     check=stat_check(lambda s: s["io"] == "buffered" and s["file_size_bytes"] == 1500 and (s["phase"] == "delete" or s["bytes"] == s["ops"] * 1500),
                      "1500-byte files are written whole, buffered"))
disk("smallfiles-rate", ["--smallfiles", "--rate", "20", "--duration", "1", "--json"], rc=0, max=12,
     check=lambda r: None if 10 <= doc(r)["stats"][0]["ops"] <= 21 else "--rate 20 should create about 20 files")
disk("smallfiles-two-folders", ["{disk_dir}", "--smallfiles", "--duration", "1"], rc=0, max=12,
     contains=["create target=total targets=2", "read target=total targets=2", "delete target=total targets=2", "files_per_s="])

# usage errors (2)
disk("seq-and-rand", ["--seq", "--rand"], rc=2)
disk("mix-and-read", ["--mix", "50", "--read"], rc=2)
disk("mix-101", ["--mix", "101"], rc=2)
disk("mix-negative", ["--mix", "-1"], rc=2)
disk("bs-0", ["--bs", "0"], rc=2)
disk("bs-not-4k-multiple", ["--bs", "1000"], rc=2)
disk("bs-too-big", ["--bs", "128M"], rc=2)
disk("bs-garbage", ["--bs", "lots"], rc=2)
disk("jobs-0", ["--jobs", "0"], rc=2)
disk("jobs-too-many", ["--jobs", "100000"], rc=2)
disk("duration-0", ["--duration", "0"], rc=2)
disk("duration-too-long", ["--duration", "100000"], rc=2)
disk("size-0", ["--size", "0"], rc=2)
disk("rate-negative", ["--rate", "-1"], rc=2)
disk("rate-too-high", ["--rate", "2000000"], rc=2)
disk("randombs-no-range", ["--randombs", "64K"], rc=2)
disk("randombs-upside-down", ["--randombs", "64K-4K"], rc=2)
disk("randombs-not-4k-multiple", ["--randombs", "4K-5000"], rc=2)
disk("randombs-and-bs", ["--randombs", "4K-64K", "--bs", "8K"], rc=2)
disk("smallfiles-and-read", ["--smallfiles", "--read"], rc=2)
disk("smallfiles-and-mix", ["--smallfiles", "--mix", "50"], rc=2)
disk("smallfiles-and-bs", ["--smallfiles", "--bs", "8K"], rc=2)
disk("smallfiles-too-big", ["--smallfiles", "--size", "2M"], rc=2)
add("U.no-arg", ["disk"], rc=2, group="U disk", max=5)

# refusals (1)
disk("size-under-one-block-per-job", ["--size", "8K", "--jobs", "4", "--duration", "1"], rc=1, contains=["refused"])
add("U.missing-target", ["disk", "{disk_dir}/no-such-dir", "--duration", "1"], rc=1, group="U disk", max=5, contains=["cannot use"])
add("U.one-good-one-missing", ["disk", "{disk_dir}", "{disk_dir}/no-such-dir", "--write"] + QUICK, rc=1, group="U disk", max=10,
    contains=["cannot use", "write target="], absent=["target=total"])
add("U.regular-file", ["disk", "{not_pem}", "--duration", "1"], rc=1, group="U disk", max=5, contains=["not a directory or a device"])
