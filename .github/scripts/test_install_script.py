#!/usr/bin/env python3
"""install.sh, the one-command installer: which way it picks on each system, and that what it
installs from is what downloads.py lists. Each case runs the real script with --dry-run on a PATH
holding only fakes of uname, id, sudo and the package managers, and the few tools the script
needs, so the machine running the test does not matter and nothing is downloaded."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.join(HERE, "..", "..")
SCRIPT = os.path.join(TOP, "install.sh")
sys.path.insert(0, HERE)
import downloads as D  # noqa: E402

TOOLS = ["sed", "awk", "cat", "head", "grep", "mkdir", "rm", "mktemp", "basename", "dirname", "env", "cp", "chmod", "mv", "tr"]


class Installer(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="test-install-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.bin = os.path.join(self.dir, "bin")
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.bin)
        os.makedirs(self.home)
        for tool in TOOLS:
            path = shutil.which(tool)
            self.assertIsNotNone(path, tool)
            os.symlink(path, os.path.join(self.bin, tool))

    def fake(self, name, body):
        path = os.path.join(self.bin, name)
        with open(path, "w") as f:
            f.write("#!/bin/sh\n" + body + "\n")
        os.chmod(path, 0o755)

    def run_(self, s="Linux", m="x86_64", o="GNU/Linux", p="unknown", root=False, have=(), args=(), isainfo=None, fakes=None):
        for name in os.listdir(self.bin):                       # each run starts with no fakes
            if name not in TOOLS:
                os.remove(os.path.join(self.bin, name))
        self.fake("uname", 'case "$1" in -s) echo %s;; -m) echo %s;; -o) echo %s;; -p) echo %s;; *) echo %s;; esac' % (s, m, o, p, s))
        self.fake("id", "echo %d" % (0 if root else 1000))
        for name in have:
            self.fake(name, "exit 0")
        if isainfo:
            self.fake("isainfo", "echo %s" % isainfo)
        for name, body in (fakes or {}).items():
            self.fake(name, body)
        env = {"PATH": self.bin, "HOME": self.home, "SHELL": "/bin/sh"}
        sh = shutil.which("sh")
        # a new session has no terminal, as in CI and in a pipe from a container: sudo cannot ask
        r = subprocess.run([sh, SCRIPT, "--dry-run"] + list(args), capture_output=True, text=True, env=env, timeout=30,
                           start_new_session=True)
        return r.returncode, r.stdout + r.stderr

    def picks(self, expected, **kw):
        rc, out = self.run_(**kw)
        self.assertEqual(rc, 0, out)
        self.assertIn(expected, out)
        return out

    # --- Linux: a package manager when it can be root, else the binary -------------------------------

    def test_linux_as_root_uses_its_package_manager(self):
        self.picks("installing with apt", root=True, have=["apt-get"])
        self.picks("installing with dnf", root=True, have=["dnf"])
        self.picks("installing with zypper", root=True, have=["zypper"])

    def test_linux_through_sudo(self):
        out = self.picks("installing with apt", have=["apt-get", "sudo"])
        self.assertIn("$ sudo apt-get update", out)
        self.assertIn("$ sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -q shint", out)

    def test_linux_sudo_wanting_a_password_with_no_terminal_takes_the_binary(self):
        out = self.picks("installing the release binary", have=["apt-get"], fakes={"sudo": "exit 1"})
        self.assertNotIn("$ sudo", out)
        rc, out = self.run_(have=["apt-get"], fakes={"sudo": "exit 1"}, args=["--method", "apt"])
        self.assertEqual(rc, 0, out)                            # asked for by name: sudo is tried
        self.assertIn("$ sudo apt-get update", out)

    def test_a_profile_with_the_line_already_is_left_alone(self):
        with open(os.path.join(self.home, ".profile"), "w") as f:      # as a first run wrote it
            f.write('\ncase ":$PATH:" in *) ;; esac # shint: put on PATH by https://shint.dmarts.app/install.sh\n')
        out = self.picks("installing the release binary", have=["apt-get"])
        self.assertNotIn("adding $HOME/.local/bin to PATH", out)

    def test_linux_without_root_takes_the_binary_into_the_home(self):
        out = self.picks("installing the release binary shint.linux.amd64 (latest) into %s/.local/bin" % self.home, have=["apt-get"])
        self.assertIn("adding $HOME/.local/bin to PATH in %s/.profile" % self.home, out)

    def test_linux_other_package_managers_take_the_binary(self):
        self.picks("shint.linux.amd64", root=True, have=["apk"])
        self.picks("shint.linux.amd64", root=True, have=["pacman"])

    def test_linux_processors(self):
        self.picks("shint.linux.arm64", m="aarch64", root=True)
        self.picks("shint.linux.arm", m="armv7l", root=True)
        self.picks("shint.linux.ppc64le", m="ppc64le", root=True)
        rc, out = self.run_(m="i686", root=True)
        self.assertEqual(rc, 1)
        self.assertIn("there is no shint for linux on i686", out)

    def test_android_is_termux(self):
        self.picks("shint.android.arm64", m="aarch64", o="Android")

    # --- the rest ----------------------------------------------------------------------------------------

    def test_macos_prefers_homebrew(self):
        self.picks("installing with Homebrew", s="Darwin", m="arm64", have=["brew"])
        self.picks("shint.darwin.arm64", s="Darwin", m="arm64")
        self.picks("shint.darwin.amd64", s="Darwin", m="x86_64")

    def test_the_bsds(self):
        self.picks("shint.freebsd.amd64", s="FreeBSD", m="amd64", root=True)
        self.picks("shint.freebsd.arm64", s="FreeBSD", m="arm64", root=True)
        self.picks("shint.openbsd.amd64", s="OpenBSD", m="amd64", root=True)
        self.picks("shint.netbsd.arm64", s="NetBSD", m="evbarm", p="aarch64", root=True)

    def test_solaris_illumos_and_aix(self):
        self.picks("shint.solaris.amd64", s="SunOS", m="i86pc", o="Solaris", isainfo="amd64", root=True)
        self.picks("shint.illumos.amd64", s="SunOS", m="i86pc", o="illumos", isainfo="amd64", root=True)
        self.picks("shint.aix.ppc64", s="AIX", m="00C8D4E54C00", p="powerpc", root=True)

    def test_root_installs_into_usr_local_bin(self):
        self.picks("into /usr/local/bin", s="FreeBSD", m="amd64", root=True)

    def test_windows_is_sent_to_the_install_page(self):
        rc, out = self.run_(s="MINGW64_NT-10.0", m="x86_64")
        self.assertEqual(rc, 1)
        self.assertIn("this is Windows", out)

    # --- options --------------------------------------------------------------------------------------------

    def test_a_version_or_a_folder_means_the_binary(self):
        out = self.picks("(v4.6.0)", root=True, have=["apt-get"], args=["--version", "4.6.0"])
        self.assertIn("releases/download/v4.6.0/shint.linux.amd64", out)
        self.picks("into /opt/tools", root=True, have=["apt-get"], args=["--dir", "/opt/tools"])
        rc, out = self.run_(root=True, have=["apt-get"], args=["--version", "4.6", "--no-modify-path"])
        self.assertEqual(rc, 1)

    def test_a_package_manager_needs_root(self):
        rc, out = self.run_(have=["apt-get"], args=["--method", "apt"])
        self.assertEqual(rc, 1)
        self.assertIn("needs root, or sudo", out)

    def test_no_modify_path(self):
        out = self.picks("--no-modify-path leaves the startup files alone", have=[], args=["--no-modify-path"])
        self.assertNotIn("adding", out)

    def test_help_and_unknown_options(self):
        rc, out = self.run_(args=["--help"])
        self.assertEqual(rc, 0)
        self.assertIn("--no-modify-path", out)
        rc, out = self.run_(args=["--nope"])
        self.assertEqual(rc, 1)


class SameAsDownloads(unittest.TestCase):
    def setUp(self):
        with open(SCRIPT) as f:
            self.text = f.read().replace("$PKG", "https://pkg.dmarts.app")

    def test_every_binary_but_windows(self):
        line = [ln for ln in self.text.splitlines() if ln.startswith("BINARIES=")][0]
        self.assertEqual(line.split('"')[1].split(), ["%s/%s" % (goos, goarch) for goos, goarch, _, _ in D.BINARIES if goos != "windows"])

    def test_the_same_repositories_as_the_install_boxes(self):
        boxes = {name: lines for _, name, _, lines in D.PACKAGE_SYSTEMS}
        self.assertIn("brew install dmartsapp/tap/shint", boxes["Homebrew"])
        self.assertIn("deb [signed-by=/etc/apt/keyrings/dmarts.gpg] https://pkg.dmarts.app/apt stable main", self.text)
        self.assertIn("deb [signed-by=/etc/apt/keyrings/dmarts.gpg] https://pkg.dmarts.app/apt stable main", " ".join(boxes["apt"]))
        for url in ("https://pkg.dmarts.app/dmarts.gpg", "https://pkg.dmarts.app/rpm/dmarts.repo"):
            self.assertIn(url, self.text)
            self.assertIn(url, " ".join(boxes["apt"] + boxes["dnf"] + boxes["zypper"]))
        self.assertIn("dmartsapp/tap/shint", self.text)


if __name__ == "__main__":
    unittest.main(verbosity=1)
