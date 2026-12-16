#!/usr/bin/env python3
"""Tests for downloads.py: its list is the release's - the Release workflow's build matrix, the
Makefile's targets and linux-packages.sh's architectures - and the Downloads section it writes.

    python3 .github/scripts/test_downloads.py
"""
import importlib.util
import itertools
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location("downloads", os.path.join(HERE, "downloads.py"))
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)


def read(*path):
    with open(os.path.join(TOP, *path)) as f:
        return f.read()


def matrix_platforms(workflow):
    """(os, arch) of every job of the binaries matrix: os x arch, less exclude, plus include."""
    job = workflow[workflow.index("\n  binaries:\n"):]
    block = job[job.index("    strategy:\n"):job.index("\n    env:\n")]
    block = "\n".join(re.sub(r"\s+#.*$", "", line) for line in block.splitlines() if not line.strip().startswith("#"))

    def flow(key):
        return [x.strip() for x in re.search(r"^\s+%s: \[([^\]]*)\]" % key, block, re.M).group(1).split(",")]

    def entries(section):
        part = re.search(r"^(\s+)%s:\n((?:\1\s+.*\n?)*)" % section, block, re.M).group(2)
        return set(re.findall(r"- os: (\S+)\s*\n\s+arch: (\S+)", part))

    return (set(itertools.product(flow("os"), flow("arch"))) - entries("exclude")) | entries("include")


class TheList(unittest.TestCase):
    def test_matches_the_release_workflows_build_matrix(self):
        self.assertEqual({(o, a) for o, a, _, _ in D.BINARIES}, matrix_platforms(read(".github", "workflows", "release.yaml")))

    def test_matches_the_makefiles_targets(self):
        make = set(re.findall(r"^\tCGO_ENABLED=0 GOOS=(\S+) GOARCH=(\S+) .*go build", read("Makefile"), re.M))
        self.assertEqual({(o, a) for o, a, _, _ in D.BINARIES}, make)

    def test_packages_match_linux_packages_sh(self):
        arches = re.search(r'^ARCHES="([^"]*)"', read(".github", "scripts", "linux-packages.sh"), re.M).group(1)
        want = [tuple(line.split()) for line in arches.strip().splitlines()]
        self.assertEqual([(g, d, r) for g, d, r, _ in D.PACKAGES], want)
        for goarch, _, _, _ in D.PACKAGES:
            self.assertIn(("linux", goarch), {(o, a) for o, a, _, _ in D.BINARIES})

    def test_no_platform_twice_and_systems_stay_together(self):
        pairs = [(o, a) for o, a, _, _ in D.BINARIES]
        self.assertEqual(len(pairs), len(set(pairs)))
        order = [s for s, _ in D.systems()]
        self.assertEqual(len(order), len(set(order)), "a system's rows must be next to each other")

    def test_names(self):
        self.assertEqual(D.binary_name("windows", "arm64"), "shint.windows.arm64.exe")
        self.assertEqual(D.binary_name("linux", "arm"), "shint.linux.arm")
        self.assertEqual(D.packages("4.6.0")[0], "shint_4.6.0_amd64.deb")
        self.assertIn("shint-4.6.0-1.aarch64.rpm", D.packages("4.6.0"))
        files = D.files("4.6.0")
        self.assertEqual(len(files), 2 * (18 + 8))
        self.assertEqual(files[:2], ["shint.darwin.arm64", "shint.darwin.arm64.sha256"])


class Markdown(unittest.TestCase):
    URL = "https://github.com/o/r/releases/download/v4.6.0-rc.4/"

    def setUp(self):
        self.md = D.markdown("v4.6.0-rc.4", "4.6.0", "https://github.com/o/r")

    def test_links_every_file_of_the_tag(self):
        for name in D.binaries() + D.packages("4.6.0") + [n for n, _ in D.EXTRAS]:
            self.assertIn("](%s%s)" % (self.URL, name), self.md)
        self.assertNotIn("/v4.6.0/", self.md)

    def test_one_row_per_system_and_package_kind(self):
        rows = [line for line in self.md.splitlines() if line.startswith("| ") and not line.startswith("| System")]
        self.assertEqual(len(rows), len(D.systems()) + 2)
        self.assertIn("| macOS | [Apple silicon (arm64)](%sshint.darwin.arm64) · [Intel (amd64)](%sshint.darwin.amd64) |"
                      % (self.URL, self.URL), self.md)
        self.assertTrue(rows[-1].startswith("| Fedora, RHEL, Rocky, Alma (`.rpm`) | [x86-64](%sshint-4.6.0-1.x86_64.rpm)" % self.URL))

    def test_cli(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(D.main(["files", "--version", "v4.6.0"]), 0)
        self.assertIn("shint_4.6.0_ppc64el.deb.sha256\n", out.getvalue())


if __name__ == "__main__":
    unittest.main()
