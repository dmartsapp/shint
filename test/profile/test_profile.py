#!/usr/bin/env python3
"""Tests for profile.py: the parts that do not need a shint build.

    python3 test/profile/test_profile.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import profile as P  # noqa: E402

P.QUIET_LIMIT = 0          # the tests never wait for a quiet machine

FAKE = """#!/bin/sh
# a stand-in binary: no dns command, like a release before v4.2.0
case "$1" in
  dns) echo 'Error: unknown command "dns" for "shint"' >&2; exit 1 ;;
esac
exit 0
"""


def read_json(path):
    with open(path) as f:
        return json.load(f)


def write_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f)


def summary(tag, machine_id, wall, rss, size, kind="release", available=True, at="2026-09-27T00:00:00+00:00"):
    s = {"schema": 1, "tag": tag, "kind": kind, "run_at": at,
         "machine": {"id": machine_id, "power": "ac", "model": "Model-" + machine_id, "cpu": {"logical_cores": 8}, "load_1m_start": 1.5},
         "binary": {"host_size_bytes": size}, "scenarios": {}}
    for name, *_ in P.SCENARIOS:
        s["scenarios"][name] = {"available": available, "wall_ms": {"median": wall, "min": wall * .99, "max": wall * 1.01},
                                "cpu_ms": {"median": wall, "min": wall * .99, "max": wall * 1.01},
                                "max_rss_mib": {"median": rss, "min": rss, "max": rss}}
    return s


class Helpers(unittest.TestCase):
    def test_stats(self):
        s = P.stats([3, 1, 2, None])
        self.assertEqual((s["median"], s["min"], s["max"], s["n"]), (2, 1, 3, 3))
        self.assertEqual(P.stats([5])["stdev"], 0.0)
        self.assertIsNone(P.stats([]))

    def test_the_run_folder_name_has_no_colons(self):
        self.assertRegex(P.utc_stamp(), r"^\d{4}-\d{2}-\d{2}T\d{6}Z$")

    def test_every_release_platform_is_read_from_the_makefile(self):
        got = P.platforms()
        self.assertEqual(len(got), 18, got)
        self.assertIn(("linux", "arm", "6"), got)
        self.assertIn(("darwin", "arm64", ""), got)
        self.assertIn(("aix", "ppc64", ""), got)

    def test_the_machine_is_recorded_with_an_id_but_not_its_name(self):
        m = P.machine()
        self.assertRegex(m["id"], r"^[0-9a-f]{12}$")
        self.assertTrue(m["os"] and m["arch"] and m["cpu"]["logical_cores"])
        self.assertNotIn(os.uname().nodename, json.dumps(m))


class OtherSystems(unittest.TestCase):
    def test_the_release_binary_for_each_system(self):
        cases = [("Darwin", "arm64", "", "shint.darwin.arm64"), ("Linux", "x86_64", "", "shint.linux.amd64"),
                 ("Linux", "aarch64", "", "shint.linux.arm64"), ("Linux", "armv7l", "", "shint.linux.arm"),
                 ("Linux", "ppc64le", "", "shint.linux.ppc64le"), ("FreeBSD", "amd64", "", "shint.freebsd.amd64"),
                 ("FreeBSD", "arm64", "", "shint.freebsd.arm64"), ("NetBSD", "amd64", "", "shint.netbsd.amd64"),
                 ("OpenBSD", "amd64", "", "shint.openbsd.amd64"), ("SunOS", "i86pc", "11.4.81.193.1", "shint.solaris.amd64"),
                 ("SunOS", "i86pc", "omnios-r151052-2a2d6b5bbd", "shint.illumos.amd64"),
                 ("Windows", "AMD64", "10.0.26100", "shint.windows.amd64.exe"), ("Windows", "ARM64", "10.0.26100", "shint.windows.arm64.exe"),
                 ("AIX", "00F9C1964C00", "", "shint.aix.ppc64")]
        for system, machine, version, want in cases:
            self.assertEqual(P.host_asset(system, machine, version), want, (system, machine))
        with self.assertRaises(SystemExit):
            P.host_asset("Plan9", "386", "")

    def test_peak_memory_units(self):
        self.assertEqual(P.maxrss_bytes(2048, "darwin"), 2048)          # macOS: bytes
        self.assertEqual(P.maxrss_bytes(2048, "linux"), 2048 * 1024)    # Linux and the BSDs: KiB
        self.assertEqual(P.maxrss_bytes(2048, "freebsd14"), 2048 * 1024)
        self.assertIsNone(P.maxrss_bytes(0, "sunos5"))                  # Solaris keeps none

    def test_a_run_folder_name_from_the_binary_version(self):
        self.assertEqual(P.binary_label("v4.4.0/9b6e1f77721d/2026-11-19T17:34:53+0000 (go1.27.4 linux/amd64)"), "v4.4.0")
        self.assertEqual(P.binary_label("4.5.0-test.85c280e"), "4.5.0-test.85c280e")
        self.assertEqual(P.binary_label("a b:c"), "a")
        self.assertEqual(P.binary_label(""), "unknown")

    def test_the_load_average_or_none(self):
        v = P.load_1m()
        self.assertTrue(v is None or v >= 0)


class SelectorEcho(unittest.TestCase):
    def test_echoes_and_takes_a_burst_of_connections(self):
        import socket
        port = P.selector_echo_server()
        with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
            c.sendall(b"hello")
            self.assertEqual(c.recv(16), b"hello")
        conns = [socket.create_connection(("127.0.0.1", port), timeout=5) for _ in range(100)]
        for c in conns:
            c.close()
        with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
            c.sendall(b"again")
            self.assertEqual(c.recv(16), b"again")


class GivenBinary(unittest.TestCase):
    """--binary: a binary measured as it is, nothing built (the BSDs, Solaris, Windows)."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test-profile-")
        self.bin = os.path.join(self.tmp, "shint.test")
        with open(self.bin, "w") as f:
            f.write('#!/bin/sh\n[ "$1" = --version ] && echo "v4.5.0/abc/2026-12-12 (go1.27.5 test)"\nexit 0\n')
        os.chmod(self.bin, 0o755)
        self.out, self.scenarios = P.OUT, P.SCENARIOS
        P.OUT = os.path.join(self.tmp, ".profiling")
        P.SCENARIOS = [sc for sc in P.SCENARIOS if sc[0] in ("startup", "cidr")]

    def tearDown(self):
        P.OUT, P.SCENARIOS = self.out, self.scenarios
        shutil.rmtree(self.tmp, ignore_errors=True)

    def summary(self, run_dir):
        with open(os.path.join(run_dir, "summary.json")) as f:
            return json.load(f)

    def test_a_dev_run_named_for_the_binary_version(self):
        d = P.profile_binary(self.bin, quick=True)
        self.assertTrue(d.startswith(os.path.join(P.OUT, "dev", "v4.5.0") + os.sep), d)
        s = self.summary(d)
        self.assertEqual((s["kind"], s["tag"]), ("dev", "v4.5.0"))
        self.assertEqual(s["source"]["binary"], "shint.test")
        self.assertRegex(s["source"]["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(s["binary"]["host_size_bytes"], os.path.getsize(self.bin))
        self.assertEqual(set(s["scenarios"]), {"startup", "cidr"})
        self.assertTrue(s["scenarios"]["startup"]["ok"])
        self.assertNotIn("battery", s)                                   # --quick

    def test_a_release_run_with_a_tag(self):
        d = P.profile_binary(self.bin, tag="v4.5.0", quick=True)
        self.assertTrue(d.startswith(os.path.join(P.OUT, "v4.5.0") + os.sep), d)
        s = self.summary(d)
        self.assertEqual(s["kind"], "release")
        self.assertFalse(any("does not name" in n for n in s["notes"]))

    def test_a_tag_the_binary_does_not_name_is_noted(self):
        s = self.summary(P.profile_binary(self.bin, tag="v4.6.0", quick=True))
        self.assertTrue(any("does not name v4.6.0" in n for n in s["notes"]))

    def test_no_binary_or_no_answer_refuses(self):
        with self.assertRaises(SystemExit):
            P.profile_binary(os.path.join(self.tmp, "missing"))
        mute = os.path.join(self.tmp, "mute")
        with open(mute, "w") as f:
            f.write("#!/bin/sh\nexit 1\n")
        os.chmod(mute, 0o755)
        with self.assertRaises(SystemExit):
            P.profile_binary(mute)


class Scenarios(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test-profile-")
        self.bin = os.path.join(self.tmp, "shint")
        with open(self.bin, "w") as f:
            f.write(FAKE)
        os.chmod(self.bin, 0o755)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_failure_is_seen_in_the_output_too(self):
        self.assertTrue(P.measure(["/bin/sh", "-c", "echo 'x: [web] ERROR response'"])["failed"])     # exit 0, as before v4.0.3
        self.assertTrue(P.measure(["/bin/sh", "-c", "echo '{\"success\": false}'"])["failed"])
        self.assertFalse(P.measure(["/bin/sh", "-c", "echo 'x: [web] OK response'"])["failed"])                # before v4.3.0
        self.assertFalse(P.measure(["/bin/sh", "-c", "echo 'x: [web] Response Received status=403'"])["failed"])  # a response is not a failure

    def test_measure_reports_the_exit_code_and_the_process_resources(self):
        r = P.measure(["/bin/sh", "-c", "exit 3"])
        self.assertTrue(r["failed"])
        self.assertEqual(r["exit"], 3)
        self.assertGreater(r["wall_ms"], 0)
        self.assertGreater(r["max_rss_mib"], 0)

    def test_a_command_the_version_lacks_is_not_available(self):
        self.assertFalse(P.available(self.bin, ["dns", "x"]))
        self.assertTrue(P.available(self.bin, ["telnet", "x"]))
        self.assertTrue(P.available(self.bin, ["--version"]))

    def test_interleaved_runs_measure_every_binary_the_same_number_of_times(self):
        other = os.path.join(self.tmp, "other")
        with open(other, "w") as f:
            f.write("#!/bin/sh\nexit 0\n")                  # this one has dns
        os.chmod(other, 0o755)
        got = P.run_interleaved({"old": self.bin, "new": other}, {"dns": 1}, only=["startup", "dns"], log=False)
        self.assertEqual(set(got), {"old", "new"})
        self.assertEqual(got["old"]["startup"]["wall_ms"]["n"], got["new"]["startup"]["wall_ms"]["n"])
        self.assertFalse(got["old"]["dns"]["available"])
        self.assertTrue(got["new"]["dns"]["available"])

    def test_ab_of_two_binaries(self):
        out = P.ab(self.bin, self.bin, only=["startup", "dns"], repeat_scale=0.1)
        self.assertIn("shint(A) (ab", out)
        self.assertIn("shint(B) (ab", out)
        self.assertRegex(out, re.compile(r"^startup +\d", re.M))
        self.assertRegex(out, re.compile(r"^dns +n/a in shint\(A\), shint\(B\)$", re.M))
        with self.assertRaises(SystemExit):
            P.ab("not-a-ref", self.bin)

    def test_run_scenarios(self):
        got = P.run_scenarios(self.bin, {}, only=["startup", "dns"], log=False)
        self.assertEqual(set(got), {"startup", "dns"})
        self.assertFalse(got["dns"]["available"])
        s = got["startup"]
        self.assertTrue(s["available"] and s["ok"])
        self.assertEqual(s["repeat"], 20)
        self.assertEqual(len(s["exit_codes"]), 20)          # the warm-up is not kept
        self.assertEqual(s["wall_ms"]["n"], 20)


class Compare(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test-profile-")
        self.old_out, P.OUT = P.OUT, os.path.join(self.tmp, ".profiling")

    def tearDown(self):
        P.OUT = self.old_out
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_(self, s, stamp=None, dev=False):
        self.n = getattr(self, "n", 0) + 1
        d = os.path.join(P.OUT, "dev" if dev else "", s["tag"], stamp or "2026-09-27T0000%02dZ" % self.n)
        os.makedirs(d)
        with open(os.path.join(d, "summary.json"), "w") as f:
            json.dump(s, f)

    def write(self, name, s):
        d = os.path.join(self.tmp, name)
        os.makedirs(d)
        with open(os.path.join(d, "summary.json"), "w") as f:
            json.dump(s, f)
        return d

    def test_changes_are_shown_in_percent(self):
        a = self.write("a", summary("v4.2.3", "m1", 10.0, 20.0, 1000))
        b = self.write("b", summary("v4.3.0", "m1", 15.0, 10.0, 900))
        out = P.compare(a, b)
        self.assertIn("v4.2.3 (release", out)
        self.assertIn("+50.0%", out)
        self.assertIn("-50.0%", out)
        self.assertIn("1000 -> 900 bytes -10.0%", out)
        self.assertNotIn("WARNING", out)

    def test_different_machines_are_called_out(self):
        a = self.write("a", summary("v4.2.3", "m1", 10.0, 20.0, 1000))
        b = self.write("b", summary("v4.3.0", "m2", 10.0, 20.0, 1000))
        self.assertIn("WARNING: different machines", P.compare(a, b))

    def test_a_scenario_missing_from_one_side_is_na(self):
        a = self.write("a", summary("v4.0.0", "m1", 10.0, 20.0, 1000, available=False))
        b = self.write("b", summary("v4.3.0", "m1", 10.0, 20.0, 1000))
        self.assertRegex(P.compare(a, b), re.compile(r"^dns +n/a in v4\.0\.0$", re.M))

    def test_a_tag_resolves_to_its_latest_run(self):
        self.run_(summary("v4.2.3", "m1", 1.0, 1.0, 1, at="2026-09-01T00:00:00+00:00"), "2026-09-01T000000Z")
        self.run_(summary("v4.2.3", "m1", 2.0, 1.0, 1, at="2026-09-02T00:00:00+00:00"), "2026-09-02T000000Z")
        self.assertTrue(P.resolve("v4.2.3").endswith("2026-09-02T000000Z/summary.json"))
        with self.assertRaises(SystemExit):
            P.resolve("v9.9.9")

    def test_two_tags_are_compared_on_the_same_machine(self):
        self.run_(summary("v4.0.0", "m1", 10.0, 1.0, 1, at="2026-09-01T00:00:00+00:00"), "2026-09-01T000000Z")
        self.run_(summary("v4.0.0", "m2", 99.0, 1.0, 1, at="2026-09-02T00:00:00+00:00"), "2026-09-02T000000Z")
        self.run_(summary("v4.1.0", "m1", 20.0, 1.0, 1))
        self.assertNotIn("WARNING", P.compare("v4.0.0", "v4.1.0", "m1"))
        self.assertIn("+100.0%", P.compare("v4.0.0", "v4.1.0", "m1"))
        self.assertIn("load (1 min) at the start: 1.5, 1.5", P.compare("v4.0.0", "v4.1.0", "m1"))
        # neither build ran on this machine and none is named: each tag's latest run, and a warning
        self.assertIn("WARNING: different machines", P.compare("v4.0.0", "v4.1.0"))

    def test_history_of_one_machine(self):
        self.run_(summary("v4.0.0", "m1", 10.0, 1.0, 1000, kind="backfill"))
        self.run_(summary("v4.10.0", "m1", 20.0, 1.0, 1100))
        self.run_(summary("v4.9.0", "m1", 15.0, 1.0, 1050))
        self.run_(summary("v4.9.0", "m2", 5.0, 1.0, 1050))
        out = P.history()                                   # this machine has no runs: the busiest one
        self.assertIn("machine m1: Model-m1", out)
        self.assertRegex(out, r"scenario +v4\.0\.0\* +v4\.9\.0 +v4\.10\.0")   # version order, * = backfill
        self.assertRegex(out, re.compile(r"^startup +10\.0 +15\.0 +20\.0 +\S+ +\+100\.0%$", re.M))
        self.assertRegex(out, re.compile(r"^binary MiB .*\+10\.0%$", re.M))
        self.assertRegex(out, re.compile(r"^load 1m +1\.50 +1\.50 +1\.50", re.M))
        self.assertIn("v4.10.0", P.history(last=1))
        self.assertNotIn("v4.9.0", P.history(last=1))
        m2 = P.history("m2")
        self.assertIn("machine m2", m2)
        self.assertNotIn("v4.0.0", m2)
        with self.assertRaises(SystemExit):
            P.history("m")                                  # ambiguous: m1 and m2

    def test_a_failed_scenario_is_marked_not_charted_as_a_result(self):
        s = summary("v4.0.0", "m1", 10.0, 1.0, 1)
        s["scenarios"]["web"]["ok"] = False
        self.run_(s)
        self.run_(summary("v4.1.0", "m1", 10.0, 1.0, 1))
        self.assertRegex(P.history(), re.compile(r"^web +10\.0! +10\.0", re.M))
        self.assertRegex(P.compare("v4.0.0", "v4.1.0", "m1"), re.compile(r"^web .*FAILED in v4\.0\.0$", re.M))


    def test_dev_runs_only_when_asked(self):
        self.run_(summary("v4.0.0", "m1", 10.0, 1.0, 1))
        self.run_(summary("v4.0.0-3-gabc", "m1", 12.0, 1.0, 1, kind="dev"), dev=True)
        self.assertNotIn("gabc", P.history())
        self.assertIn("v4.0.0-3-gabc", P.history(dev=True))

    def test_machines_table(self):
        self.run_(summary("v4.0.0", "m1", 10.0, 1.0, 1))
        self.run_(summary("v4.1.0", "m1", 10.0, 1.0, 1))
        self.run_(summary("v4.1.0", "m2", 10.0, 1.0, 1))
        out = P.machines_table()
        self.assertIn("m1  2 runs, 2 builds (v4.0.0 .. v4.1.0)", out)
        self.assertIn("m2  1 run, 1 build (v4.1.0 .. v4.1.0)", out)
        self.assertIn("Model-m2, 8 cores", out)

    def test_a_busy_machine_is_noted(self):
        self.assertIn("busy", P.busy_note({"load_1m_start": 9.0, "cpu": {"logical_cores": 10}}))
        self.assertEqual(P.busy_note({"load_1m_start": 3.0, "cpu": {"logical_cores": 10}}), "")

    def test_spark_and_noise(self):
        self.assertEqual(P.spark([1, None, 3]), "\u2581 \u2588")
        self.assertEqual(P.spark([None]), "")
        a = {"w": {"median": 10, "min": 8, "max": 12}}
        self.assertTrue(P.noisy(a, {"w": {"median": 11, "min": 11, "max": 11}}, "w"))
        self.assertFalse(P.noisy(a, {"w": {"median": 20, "min": 20, "max": 20}}, "w"))




class Import(unittest.TestCase):
    """make profile IMPORT=: a run from another platform, filed under its release (#132)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"] + list(a),
                                        cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()
        self.git = git
        git("init", "-q")
        with open(os.path.join(self.repo, "main.go"), "w") as f:
            f.write("package main\n")
        git("add", "-A")
        git("commit", "-qm", "code")
        self.built = git("rev-parse", "--short", "HEAD")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_dir(self, version, at="2026-12-13T07:00:14+00:00"):
        d = os.path.join(self.tmp, "run-%d" % len(os.listdir(self.tmp)))
        os.makedirs(d)
        s = summary("4.6.0-test." + self.built, "abc123", 10.0, 12.0, 1000, kind="dev", at=at)
        s["source"] = {"binary": "shint.freebsd.amd64", "version_output": version}
        with open(os.path.join(d, "summary.json"), "w") as f:
            json.dump(s, f)
        with open(os.path.join(d, "cmd-cpu-web.top.txt"), "w") as f:
            f.write("top\n")
        return d

    def commit(self, name, text):
        with open(os.path.join(self.repo, name), "w") as f:
            f.write(text)
        self.git("add", "-A")
        self.git("commit", "-qm", name)

    def test_the_commit_a_run_measured(self):
        self.assertEqual(P.run_commit({"source": {"version_output": "4.6.0-test.8c43821 (go1.27.5 freebsd/amd64)"}}), "8c43821")
        self.assertEqual(P.run_commit({"source": {"version_output": "v4.5.2-12122026190443 (go1.27.5 netbsd/amd64)"}}), "v4.5.2")
        self.assertEqual(P.run_commit({"source": {"version_output": "v4.5.2/91744fd8/2026-12-12T19:16:11+0000 (go1.27.5 freebsd/amd64)"}}), "v4.5.2")
        self.assertIsNone(P.run_commit({"source": {"version_output": "dev-01012026 (go1.27.5)"}}))

    def test_a_run_of_this_code_is_filed_under_the_release(self):
        self.commit("readme.md", "docs only\n")   # no code changed since the build
        out = os.path.join(self.repo, ".profiling")
        dest = P.import_run(self.run_dir("4.6.0-test.%s (go1.27.5 freebsd/amd64)" % self.built), "v4.6.0", self.repo, out)
        self.assertEqual(dest, os.path.join(out, "v4.6.0", "2026-12-13T070014Z-abc123"))
        s = read_json(os.path.join(dest, "summary.json"))
        self.assertEqual((s["tag"], s["kind"]), ("v4.6.0", "release"))
        self.assertEqual(s["imported"], {"from_tag": "4.6.0-test." + self.built, "from_kind": "dev", "commit": self.built})
        self.assertTrue(os.path.exists(os.path.join(dest, "cmd-cpu-web.top.txt")))

    def test_a_backfill_is_filed_under_its_own_release_only(self):
        self.commit("main.go", "package main // changed since the release\n")
        out = os.path.join(self.repo, ".profiling")
        run = self.run_dir("v4.5.2-12122026190443 (go1.27.5 freebsd/amd64)")
        s = read_json(os.path.join(run, "summary.json"))
        s["kind"] = "backfill"
        write_json(os.path.join(run, "summary.json"), s)
        with self.assertRaises(SystemExit) as e:
            P.import_run(run, "v4.6.0", self.repo, out)
        self.assertIn("measured v4.5.2's published binary, not v4.6.0", str(e.exception))
        dest = P.import_run(run, "v4.5.2", self.repo, out)
        self.assertEqual(read_json(os.path.join(dest, "summary.json"))["kind"], "backfill")

    def test_two_machines_in_the_same_second_get_two_folders(self):
        out = os.path.join(self.repo, ".profiling")
        a = self.run_dir("4.6.0-test.%s (go1.27.5)" % self.built)
        b = self.run_dir("4.6.0-test.%s (go1.27.5)" % self.built)
        s = read_json(os.path.join(b, "summary.json"))
        s["machine"]["id"] = "def456"
        write_json(os.path.join(b, "summary.json"), s)
        self.assertNotEqual(P.import_run(a, "v4.6.0", self.repo, out), P.import_run(b, "v4.6.0", self.repo, out))

    def test_refused_when_the_code_changed_since(self):
        run = self.run_dir("4.6.0-test.%s (go1.27.5 freebsd/amd64)" % self.built)
        self.commit("main.go", "package main // changed\n")
        with self.assertRaises(SystemExit) as e:
            P.import_run(run, "v4.6.0", self.repo, os.path.join(self.repo, ".profiling"))
        self.assertIn("the code changed since", str(e.exception))

    def test_refused_without_a_known_commit_a_tag_or_a_new_folder(self):
        out = os.path.join(self.repo, ".profiling")
        for version, tag, want in (("dev-01012026 (go1.27.5)", "v4.6.0", "cannot tell which commit"),
                                   ("4.6.0-test.0123abc (go1.27.5)", "v4.6.0", "not in this repository"),
                                   ("4.6.0-test.%s (go1.27.5)" % self.built, "4.6.0", "TAG must be vX.Y.Z")):
            with self.assertRaises(SystemExit) as e:
                P.import_run(self.run_dir(version), tag, self.repo, out)
            self.assertIn(want, str(e.exception))
        run = self.run_dir("4.6.0-test.%s (go1.27.5)" % self.built)
        P.import_run(run, "v4.6.0", self.repo, out)
        with self.assertRaises(SystemExit) as e:
            P.import_run(run, "v4.6.0", self.repo, out)
        self.assertIn("already exists", str(e.exception))

if __name__ == "__main__":
    unittest.main(verbosity=2)
