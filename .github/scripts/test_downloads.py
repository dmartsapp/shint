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
        listed = re.search(r"^PLATFORMS\s*:?=(.*)$", read("Makefile").replace("\\\n", " "), re.M).group(1).split()
        make = {tuple(p.split("/")) for p in listed}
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
        self.final = D.markdown("v4.6.0", "4.6.0", "https://github.com/o/r")

    def test_links_every_file_of_the_tag(self):
        for name in D.binaries() + D.packages("4.6.0"):
            self.assertIn('<a href="%s%s">' % (self.URL, name), self.md)
        for name, _ in D.EXTRAS:
            self.assertIn("](%s%s)" % (self.URL, name), self.md)
        self.assertNotIn("/v4.6.0/", self.md)

    def test_the_readmes_table_with_each_package_file(self):
        icon = '<img src="https://raw.githubusercontent.com/o/r/docs/docs/assets/os/%s.svg" width="16" height="16" alt="">'
        self.assertIn('<tr><td colspan="2">%s macOS</td><td><a href="%sshint.darwin.arm64">arm64</a> · <a href="%sshint.darwin.amd64">amd64</a></td>'
                      % (icon % "macos", self.URL, self.URL), self.md)
        rows = [line for line in self.md.splitlines() if line.startswith("<tr><td")]
        self.assertEqual(len(rows), len(D.systems()) + len(D.LINUX_FAMILIES))
        self.assertIn('(<code>.rpm</code>: <a href="%sshint-4.6.0-1.x86_64.rpm">x86_64</a> · ' % self.URL, self.md)
        self.assertIn('(<code>.deb</code>: <a href="%sshint_4.6.0_amd64.deb">amd64</a> · ' % self.URL, self.md)

    def test_an_rc_shows_only_go_and_the_binaries(self):
        # before it is published, Homebrew, apt, dnf, zypper and Docker still serve the last release
        for _, name, _, _ in D.PACKAGE_SYSTEMS:
            self.assertNotIn("**%s** - " % name, self.md)
        self.assertIn("get this version when it is published", self.md)
        self.assertIn("go install github.com/dmartsapp/shint/v4@v4.6.0-rc.4", self.md)
        self.assertIn("curl -fLo shint %sshint.linux.amd64" % self.URL, self.md)

    def test_the_release_shows_every_way_in_pinned_to_it(self):
        for _, name, _, _ in D.PACKAGE_SYSTEMS:
            self.assertIn("**%s** - " % name, self.final)
        self.assertIn("docker run --rm farhansabbir/shint:v4.6.0 telnet", self.final)
        self.assertIn("go install github.com/dmartsapp/shint/v4@v4.6.0", self.final)
        self.assertNotIn("get this version when it is published", self.final)
        order = [self.final.index(x) for x in ("<table>", "**Homebrew**", "**apt**", "**dnf**", "**zypper**",
                                                "**Docker**", "**Go**", "**Download a binary**", "Everything else")]
        self.assertEqual(order, sorted(order))

    def test_icons_come_from_the_docs_branch(self):
        # a release line has no docs/, so its tag's tree has no icons
        self.assertNotIn('src="docs/', self.md)
        self.assertIn("https://raw.githubusercontent.com/o/r/docs/docs/assets/os/go.svg", self.md)
        self.assertEqual(D.tree_url("https://git.example/o/r", "v1.0.0", "a/b.svg"), "https://git.example/o/r/raw/v1.0.0/a/b.svg")


HAS_DOCS = os.path.isdir(os.path.join(TOP, "docs", "src"))
needs_docs = unittest.skipUnless(HAS_DOCS, "no docs/ here: the branch docs checks this (docs-site.py)")


@needs_docs
class Icons(unittest.TestCase):
    def test_every_system_and_distribution_has_its_icon(self):
        keys = {goos for goos, _, _, _ in D.BINARIES}
        self.assertEqual(set(D.ICONS), keys)
        for key in keys | {icon for distros in D.DISTROS.values() for icon, _ in distros}:
            path = os.path.join(TOP, D.icon_path(key))
            self.assertTrue(os.path.isfile(path), path)
            with open(path) as f:
                self.assertTrue(f.read().startswith("<svg "), path)

    def test_every_icon_file_is_credited(self):
        with open(os.path.join(TOP, D.ICON_DIR, "README.md")) as f:
            credits = f.read()
        for name in sorted(f for f in os.listdir(os.path.join(TOP, D.ICON_DIR)) if f.endswith(".svg")):
            self.assertIn("| `%s` |" % name, credits)


class Readme(unittest.TestCase):
    def test_a_row_per_system_and_linux_spans_three(self):
        md = D.readme("https://github.com/o/r")
        self.assertTrue(md.startswith("<table>\n<tr><th colspan=\"2\">System</th><th>Binary</th><th>Package</th></tr>\n"))
        rows = [line for line in md.splitlines() if line.startswith("<tr><td")]
        self.assertEqual(len(rows), len(D.systems()) + len(D.LINUX_FAMILIES))
        for name in D.binaries():
            self.assertIn('<a href="https://github.com/o/r/releases/latest/download/%s">' % name, md)
        for name in D.packages("4.6.0"):
            self.assertNotIn(name, md)                                  # their names carry the version
        linux = [r for r in rows if "rowspan" in r]
        self.assertEqual(len(linux), 1)
        self.assertIn('<td rowspan="3"><img src="docs/assets/os/linux.svg" width="16" height="16" alt=""> Linux</td>'
                      '<td><img src="docs/assets/os/linux.svg" width="16" height="16" alt="">&nbsp;Any&nbsp;distribution</td>', linux[0])
        self.assertTrue(linux[0].endswith("<td>-</td></tr>"))
        at = rows.index(linux[0])
        rpm, deb = rows[at + 1], rows[at + 2]
        line = '<img src="docs/assets/os/%s.svg" width="16" height="16" alt="">&nbsp;%s'
        self.assertIn("<td>%s<br>%s<br>" % (line % ("redhat", "RHEL"), line % ("fedora", "Fedora")), rpm)  # one per line
        self.assertIn("%s<br>%s</td>" % (line % ("linux", "Amazon"), line % ("opensuse", "openSUSE")), rpm)
        self.assertIn("<td>%s<br>%s</td>" % (line % ("debian", "Debian"), line % ("ubuntu", "Ubuntu")), deb)
        self.assertIn('<a href="%s#opensuse-zypper">zypper</a> (<code>.rpm</code>)</td>' % D.INSTALL_URL, rpm)
        self.assertIn('<a href="%s#debian-and-ubuntu-apt">apt</a> (<code>.deb</code>)</td>' % D.INSTALL_URL, deb)
        for row in (rpm, deb):                                          # the same binaries as any distribution
            self.assertIn('<a href="https://github.com/o/r/releases/latest/download/shint.linux.ppc64le">ppc64le</a>', row)
            self.assertNotIn("<img", row.split("</td>")[-2])            # no icons beside the packages
        self.assertIn('<td colspan="2"><img src="docs/assets/os/server.svg" width="16" height="16" alt=""> AIX</td>', md)
        macos = [r for r in rows if "> macOS</td>" in r][0]
        self.assertTrue(macos.endswith('<td><img src="docs/assets/os/homebrew.svg" width="16" height="16" alt=""> '
                                       '<a href="https://github.com/dmartsapp/homebrew-tap">Homebrew</a></td></tr>'))

    def test_then_every_way_in_the_latest(self):
        md = D.readme("https://github.com/o/r")
        order = [md.index(x) for x in ("</table>", "**Homebrew**", "**apt**", "**dnf**", "**zypper**", "**Docker**",
                                        "**Go**", "**Download a binary**")]
        self.assertEqual(order, sorted(order))
        apt = md[md.index("**apt**"):md.index("**dnf**")]                # its distributions, then its commands
        self.assertLess(apt.index('<img src="docs/assets/os/debian.svg" width="16" height="16" alt="">&nbsp;Debian, '), apt.index("```bash"))
        self.assertIn("docker run --rm farhansabbir/shint:latest telnet", md)
        self.assertIn("go install github.com/dmartsapp/shint/v4@latest", md)
        self.assertIn("curl.exe -fLo shint.exe https://github.com/o/r/releases/latest/download/shint.windows.amd64.exe", md)

    @needs_docs
    def test_every_install_link_has_its_section(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "..", "docs", "install.html")) as f:
            page = f.read()
        for managers, _, _ in D.LINUX_FAMILIES:
            for _, url in managers:
                self.assertIn('id="%s"' % url.split("#")[1], page)

    @needs_docs
    def test_every_icon_it_names_exists(self):
        import re
        for src in re.findall(r'<img src="([^"]+)"', D.readme()):
            self.assertTrue(os.path.exists(os.path.join(os.path.dirname(__file__), "..", "..", src)), src)

    def test_cli(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(D.main(["files", "--version", "v4.6.0"]), 0)
        self.assertIn("shint_4.6.0_ppc64el.deb.sha256\n", out.getvalue())


if __name__ == "__main__":
    unittest.main()
