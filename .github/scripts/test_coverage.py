#!/usr/bin/env python3
"""Tests for coverage.py:  python3 .github/scripts/test_coverage.py"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("coverage", HERE / "coverage.py")
cov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cov)

PROFILE = """mode: set
github.com/dmartsapp/shint/v4/main.go:10.2,12.3 2 1
github.com/dmartsapp/shint/v4/main.go:13.2,14.3 2 0
github.com/dmartsapp/shint/v4/lib/handlers/disk/disk.go:1.1,2.2 6 1
github.com/dmartsapp/shint/v4/lib/handlers/disk/disk.go:3.1,4.2 2 0
github.com/dmartsapp/shint/v4/lib/handlers/disk/disk.go:3.1,4.2 2 1
"""


class Coverage(unittest.TestCase):
    def test_parse_counts_statements_per_package_and_a_repeated_block_once(self):
        p = cov.parse(PROFILE)
        self.assertEqual(p["github.com/dmartsapp/shint/v4"], [4, 2])
        self.assertEqual(p["github.com/dmartsapp/shint/v4/lib/handlers/disk"], [8, 8])

    def test_badge(self):
        self.assertEqual(cov.badge(85.71), {"schemaVersion": 1, "label": "coverage", "message": "85.7%", "color": "brightgreen"})
        self.assertEqual(cov.badge(70)["color"], "yellow")
        self.assertEqual(cov.badge(10)["color"], "red")

    def test_page(self):
        md, total = cov.page(cov.parse(PROFILE), "v4.6.0", "2026-12-14", "go1.27.5")
        self.assertAlmostEqual(total, 100 * 10 / 12)
        self.assertIn("**83.3%** of shint's statements are run by its Go tests: 10 of 12. Measured v4.6.0, 2026-12-14, with go1.27.5", md)
        self.assertIn("| `shint (main)` | 50.0% | 2 | 4 |", md)
        self.assertIn("| `lib/handlers/disk` | 100.0% | 8 | 8 |", md)
        self.assertTrue(md.startswith("---\ntitle: Test coverage\n"))
        self.assertNotIn("go tool cover -func", md)
        md, _ = cov.page(cov.parse(PROFILE), "", "2026-12-14", "go1.27.5", 85.7)
        self.assertIn("`go tool cover -func`, which counts only the statements inside named functions, says 85.7%", md)
        self.assertIn("Measured 2026-12-14, with", md)

    def test_main_writes_both_files(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "docs" / "src").mkdir(parents=True)
            prof = Path(d) / "cover.out"
            prof.write_text(PROFILE)
            self.assertEqual(cov.main(["--profile", str(prof), "--root", d, "--date", "2026-12-14"]), 0)
            self.assertEqual(json.loads((Path(d) / "docs" / "coverage.json").read_text())["message"], "83.3%")
            self.assertIn("Measured 2026-12-14", (Path(d) / "docs" / "src" / "tech-coverage.md").read_text())
            prof.write_text("mode: set\n")
            self.assertEqual(cov.main(["--profile", str(prof), "--root", d]), 1)


if __name__ == "__main__":
    unittest.main()
