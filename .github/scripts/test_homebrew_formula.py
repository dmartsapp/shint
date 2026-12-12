"""Tests for homebrew-formula.py."""
import importlib.util
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("homebrew_formula", os.path.join(os.path.dirname(os.path.abspath(__file__)), "homebrew-formula.py"))
homebrew_formula = importlib.util.module_from_spec(spec)
spec.loader.exec_module(homebrew_formula)

NAMES = ["shint.darwin.arm64", "shint.darwin.amd64", "shint.linux.arm64", "shint.linux.amd64"]


class Formula(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.sums = {}
        for i, name in enumerate(NAMES):
            self.sums[name] = ("%x" % (i + 10)) * 64
            self.write(name, "%s  %s\n" % (self.sums[name], name))

    def tearDown(self):
        self.dir.cleanup()

    def write(self, name, text):
        with open(os.path.join(self.dir.name, name + ".sha256"), "w", encoding="utf-8") as f:
            f.write(text)

    def test_every_binary_with_its_sum(self):
        out = homebrew_formula.formula("v4.5.0", self.dir.name)
        self.assertNotIn("version ", out)  # Homebrew reads it from the URLs
        for name in NAMES:
            url = "https://github.com/dmartsapp/shint/releases/download/v4.5.0/" + name
            self.assertIn('url "%s"\n      sha256 "%s"' % (url, self.sums[name]), out)

    def test_each_binary_under_its_system_and_processor(self):
        out = homebrew_formula.formula("v4.5.0", self.dir.name)
        macos, linux = out.split("  on_linux do")
        self.assertIn("on_macos do", macos)
        for block, go_os in ((macos, "darwin"), (linux, "linux")):
            arm, intel = block.split("on_intel do")
            self.assertIn("on_arm do", arm)
            self.assertIn("shint.%s.arm64" % go_os, arm)
            self.assertIn("shint.%s.amd64" % go_os, intel)
            self.assertNotIn("amd64", arm)
            self.assertNotIn("arm64", intel)

    def test_binary_mode_marker_accepted(self):
        self.write("shint.linux.amd64", "%s *shint.linux.amd64\n" % self.sums["shint.linux.amd64"])
        self.assertIn(self.sums["shint.linux.amd64"], homebrew_formula.formula("v1.2.3", self.dir.name))

    def test_refuses_a_tag_that_is_not_a_release(self):
        for tag in ("4.5.0", "v4.5", "v4.5.0-rc1", "main"):
            with self.assertRaises(SystemExit):
                homebrew_formula.formula(tag, self.dir.name)

    def test_refuses_a_missing_sum(self):
        os.remove(os.path.join(self.dir.name, "shint.darwin.amd64.sha256"))
        with self.assertRaises(SystemExit) as e:
            homebrew_formula.formula("v4.5.0", self.dir.name)
        self.assertIn("shint.darwin.amd64.sha256", str(e.exception))

    def test_refuses_a_sum_for_another_file_or_not_a_sum(self):
        for text in ("%s  shint.linux.arm64\n" % ("a" * 64), "not a sum\n", ("a" * 63) + "  shint.linux.amd64\n"):
            self.write("shint.linux.amd64", text)
            with self.assertRaises(SystemExit):
                homebrew_formula.formula("v4.5.0", self.dir.name)


if __name__ == "__main__":
    unittest.main()
