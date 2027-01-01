#!/usr/bin/env python3
"""Tests for readme-generate.py: LIMITATIONS.md's platform grid, the Limitations page's
"Last run" column and open bugs, the plans for the Roadmap, and the install check.

    python3 .github/scripts/test_readme_generate.py
"""
import contextlib
import importlib.util
import io
import os
import shutil
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("readme_generate", os.path.join(HERE, "readme-generate.py"))
rg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rg)
TOP = rg.TOP


def run(name, release="v4.6.0", result="pass", passed="31", failed="0", skipped="1", privileges="normal user",
        tested_at="2026-12-20T10:00:00Z", os_name="FreeBSD 14.4", root=False):
    slug = name.replace("/", "-")
    return {"platform": name, "release": release, "result": result, "passed": passed, "failed": failed,
            "skipped": skipped, "privileges": privileges, "tested_at": tested_at, "os": os_name, "root": root,
            "file": "results/%s%s.txt" % (slug, ".root" if root else "")}


RUNS = {
    "freebsd/amd64": [run("freebsd/amd64"),
                      run("freebsd/amd64", passed="32", skipped="0", privileges="root", root=True, tested_at="2026-12-20T11:00:00Z")],
    "netbsd/amd64": [run("netbsd/amd64", result="fail", passed="30", failed="2", skipped="0", os_name="NetBSD 11.1")],
    "windows/amd64": [run("windows/amd64", release="dev-18112026170556", passed="34", skipped="0",
                          tested_at="2026-11-19T06:40:48Z", os_name="Windows 10")],
    "linux/ppc64le": [run("linux/ppc64le", os_name="Debian 13")],
}

TESTED = """<!-- generated: tested - x -->
| Platform | Binaries | Last run | Notes |
|---|---|---|---|
| macOS on Apple silicon | `shint.darwin.arm64` | old | Mac notes. |
| Linux on amd64 | `shint.linux.amd64` | old | |
| The rest of Linux; macOS on Intel | `shint.linux.arm64`, `shint.linux.arm`, `shint.linux.ppc64le`, `shint.darwin.amd64` | old | Same code. |
| Windows | `shint.windows.amd64.exe` | old | Run for v4.5.0. |
| FreeBSD | `shint.freebsd.amd64` | old | FreeBSD notes \\| with a pipe. |
| NetBSD | `shint.netbsd.amd64` | old | |
| Others | `shint.openbsd.amd64`, `shint.solaris.amd64`, `shint.freebsd.arm64`, `shint.netbsd.arm64`, `shint.openbsd.arm64`, `shint.windows.arm64.exe`, `shint.illumos.amd64`, `shint.android.arm64`, `shint.aix.ppc64` | old | |
<!-- end generated: tested -->"""

LIMITATIONS = "# Limitations\n\n" + TESTED + "\n\n## Bugs still open\n\n<!-- generated: bugs - y -->\nold bugs\n<!-- end generated: bugs -->\n"

README = """# shint

## How is shint?

```bash
brew install dmartsapp/tap/shint
winget install dmartsapp.shint
sudo apt install shint      # or: sudo dnf install shint
docker run --rm farhansabbir/shint telnet example.com 443
```

## More
"""

LIMITS = """# Limitations

<!-- generated: platforms - z -->
old
<!-- end generated: platforms -->
Everything else.
"""

WORKFLOW = "jobs:\n  homebrew:\n    x: 1\n  package-repo:\n    x: 1\n  docker-hub:\n    x: 1\n  winget:\n    x: 1\n"


def body(text, name):
    return rg.regions(text)[name]


class Platforms(unittest.TestCase):
    def setUp(self):
        self.text = rg.platforms_region(RUNS)
        self.rows = {l.split("|")[1].strip(): [c.strip() for c in l.split("|")[2:-1]]
                     for l in self.text.splitlines() if l.startswith("| ") and "Platform" not in l}

    def test_every_change_comes_from_the_continuous_platforms(self):
        self.assertEqual(self.rows["macOS"], ["⬜", "✅ every change", "-"])
        self.assertEqual(self.rows["Linux"][0], "✅ every change")

    def test_the_latest_run_names_its_release(self):
        self.assertEqual(self.rows["FreeBSD"], ["✅ v4.6.0", "⬜", "-"])
        self.assertEqual(self.rows["NetBSD"][0], "❌ v4.6.0")
        self.assertEqual(self.rows["Windows"][0], "✅ a dev build of 2026-11-19")

    def test_other_architectures_share_a_cell(self):
        self.assertEqual(self.rows["Linux"][2], "⬜ arm &nbsp; ✅ v4.6.0 (ppc64le)")
        self.assertEqual(self.rows["AIX"], ["-", "-", "⬜ ppc64"])

    def test_the_count_is_continuous_and_run_platforms(self):
        self.assertIn("Every release ships 18 binaries; the project has results for 6 of them:", self.text)

    def test_every_system_has_a_row(self):
        self.assertEqual(list(self.rows), [label for _, label in rg.SYSTEMS])


class Tested(unittest.TestCase):
    def setUp(self):
        self.text = rg.tested_region(TESTED, RUNS)
        self.rows = {l.split("|")[1].strip(): l for l in self.text.splitlines() if l.startswith("| ") and "Binaries" not in l}

    def last(self, row):
        return rg.split_row(self.rows[row])[2]

    def test_continuous_platforms_say_so(self):
        self.assertEqual(self.last("macOS on Apple silicon"), "**Every change**: `make check` on the maintainer's Mac")

    def test_a_run_links_its_file_and_says_who_ran_it(self):
        self.assertEqual(self.last("FreeBSD"),
                         "✅ [v4.6.0](%sresults/freebsd-amd64.txt), FreeBSD 14.4, as a normal user: 31 passed, 1 skipped; "
                         "✅ [v4.6.0](%sresults/freebsd-amd64.root.txt), FreeBSD 14.4, as root: 32 passed" % (rg.RESULTS_URL, rg.RESULTS_URL))
        self.assertIn("❌ [v4.6.0]", self.last("NetBSD"))
        self.assertIn("30 passed, 2 failed", self.last("NetBSD"))

    def test_a_group_names_its_runs_and_the_rest(self):
        self.assertEqual(self.last("The rest of Linux; macOS on Intel"),
                         "`linux/ppc64le`: ✅ [v4.6.0](%sresults/linux-ppc64le.txt), Debian 13, as a normal user: 31 passed, 1 skipped; "
                         "the others: no run committed." % rg.RESULTS_URL)
        self.assertEqual(self.last("Others"), "**No run committed.**")

    def test_the_other_columns_are_kept(self):
        self.assertIn("| Windows | `shint.windows.amd64.exe` | ", self.rows["Windows"])
        self.assertTrue(self.rows["Windows"].endswith("| Run for v4.5.0. |"))
        self.assertTrue(self.rows["FreeBSD"].endswith("| FreeBSD notes \\| with a pipe. |"))

    def test_it_is_idempotent(self):
        self.assertEqual(rg.tested_region(self.text, RUNS), self.text)

    def test_every_binary_once(self):
        with self.assertRaisesRegex(rg.Unreadable, "no row for shint.netbsd.amd64"):
            rg.tested_region(TESTED.replace("| NetBSD | `shint.netbsd.amd64` | old | |\n", ""), RUNS)
        with self.assertRaisesRegex(rg.Unreadable, "names shint.linux.amd64 twice"):
            rg.tested_region(TESTED.replace("`shint.netbsd.amd64`", "`shint.netbsd.amd64`, `shint.linux.amd64`"), RUNS)
        with self.assertRaisesRegex(rg.Unreadable, "names shint.plan9.amd64, which is not built"):
            rg.tested_region(TESTED.replace("`shint.netbsd.amd64`", "`shint.netbsd.amd64`, `shint.plan9.amd64`"), RUNS)

    def test_the_columns_must_be_there(self):
        with self.assertRaisesRegex(rg.Unreadable, "'Binaries' and a 'Last run' column"):
            rg.tested_region(TESTED.replace("| Last run |", "| How it is tested |"), RUNS)


class Bugs(unittest.TestCase):
    def test_none(self):
        self.assertEqual(rg.bugs_region([]), "None known.\n")

    def test_listed_in_number_order_with_titles_made_safe(self):
        issues = [{"number": 140, "title": "ping: <script> in\na title", "url": "u140"}, {"number": 12, "title": "dns", "url": "u12"}]
        self.assertEqual(rg.bugs_region(issues), "- [#12](u12): dns\n- [#140](u140): ping: &lt;script> in a title\n")


class Plans(unittest.TestCase):
    def test_a_branchs_working_page_wins_over_the_milestone(self):
        original = rg.working_page_summary
        rg.working_page_summary = lambda v: ("from the page", True) if v == "v4.6.0" else (None, False)
        try:
            out = rg.plans([
                {"title": "v4.6.0", "description": "Summary: from the milestone", "due_on": "2027-01-03T00:00:00Z", "html_url": "m6"},
                {"title": "v4.7.0", "description": "Sprint Jan 4 - Jan 17.\nSummary: inspect and fc\nmore", "due_on": None, "html_url": "m7"},
                {"title": "v4.8.0", "description": "nothing", "html_url": "m8"},
                {"title": "Later", "description": "Summary: x"}])
        finally:
            rg.working_page_summary = original
        self.assertEqual(out, [
            {"title": "v4.6.0", "summary": "from the page", "due_on": "2027-01-03T00:00:00Z", "url": "m6",
             "link": "https://github.com/dmartsapp/shint/blob/release/v4.6/branch_readme.md"},
            {"title": "v4.7.0", "summary": "inspect and fc", "due_on": None, "url": "m7", "link": None},
            {"title": "v4.8.0", "summary": None, "due_on": None, "url": "m8", "link": None}])


class Install(unittest.TestCase):
    def test_every_published_channel_is_shown(self):
        self.assertEqual(rg.install_problems(README, WORKFLOW), [])

    def test_a_missing_channel_is_a_problem(self):
        problems = rg.install_problems(README.replace("brew install dmartsapp/tap/shint\n", ""), WORKFLOW)
        self.assertEqual(problems, ["the release publishes to Homebrew (job `homebrew`), but the README's install section lacks `brew install dmartsapp/tap/shint`"])

    def test_a_channel_not_published_is_not_required(self):
        self.assertEqual(rg.install_problems(README.replace("brew install dmartsapp/tap/shint\n", ""),
                                             WORKFLOW.replace("  homebrew:\n", "  other:\n")), [])

    def test_winget_is_required_once_listed(self):
        self.assertTrue(rg.WINGET_LISTED)
        problems = rg.install_problems(README.replace("winget install dmartsapp.shint\n", ""), WORKFLOW)
        self.assertEqual(len(problems), 1)
        self.assertIn("lacks `winget install dmartsapp.shint`", problems[0])

    def test_winget_is_refused_until_listed(self):
        rg.WINGET_LISTED = False
        try:
            problems = rg.install_problems(README, WORKFLOW)
        finally:
            rg.WINGET_LISTED = True
        self.assertEqual(len(problems), 1)
        self.assertIn("winget has not listed shint yet", problems[0])

    def test_the_real_readme_and_workflow(self):
        with open(os.path.join(TOP, "readme.md")) as r, open(os.path.join(TOP, ".github", "workflows", "release.yaml")) as w:
            self.assertEqual(rg.install_problems(r.read(), w.read()), [])


class Regions(unittest.TestCase):
    def test_one_region_of_a_name(self):
        with self.assertRaisesRegex(rg.Unreadable, "expected one region 'bugs', found 0"):
            rg.replace_region("text", "bugs", "x")
        twice = LIMITATIONS + "\n<!-- generated: bugs - y -->\nmore\n<!-- end generated: bugs -->\n"
        with self.assertRaisesRegex(rg.Unreadable, "found 2"):
            rg.replace_region(twice, "bugs", "x")

    def test_generate_touches_only_the_regions(self):
        readme, limits, limitations, problems = rg.generate(README, LIMITS, LIMITATIONS, RUNS, [], WORKFLOW)
        self.assertEqual(problems, [])
        self.assertEqual(readme, README)                                    # no downloads region: kept
        self.assertEqual(limits.replace(body(limits, "platforms"), "old\n"), LIMITS)
        self.assertEqual(body(limitations, "bugs"), "None known.\n")
        self.assertEqual(rg.generate(README, limits, limitations, RUNS, [], WORKFLOW)[:3], (README, limits, limitations))

    def test_the_readme_gets_the_download_table(self):
        with_region = README.replace("## More\n", "<!-- generated: downloads - x -->\nold\n<!-- end generated: downloads -->\n\n## More\n")
        readme = rg.generate(with_region, LIMITS, LIMITATIONS, RUNS, [], WORKFLOW)[0]
        table = body(readme, "downloads")
        self.assertEqual(table, rg.downloads.readme())
        self.assertIn('<td colspan="2"><img src="docs/assets/os/windows.svg" width="16" height="16" alt=""> Windows</td>', table)
        self.assertIn('<a href="https://github.com/dmartsapp/shint/releases/latest/download/shint.aix.ppc64">', table)
        self.assertEqual(readme.replace(table, "old\n"), with_region)

    def test_the_readme_install_lines_are_checked(self):
        self.assertEqual(rg.generate(README.replace("## How is shint?", "## Install"), LIMITS, LIMITATIONS, RUNS, [], WORKFLOW)[3],
                         ["the README has no '## How is shint?' section, where it says how to install shint"])

    def test_the_real_readme_has_the_download_table(self):
        with open(os.path.join(TOP, "readme.md")) as r:
            self.assertIn("downloads", rg.regions(r.read()))

    def test_offline_leaves_the_bugs_alone(self):
        _, _, limitations, _ = rg.generate(README, LIMITS, LIMITATIONS, RUNS, None, WORKFLOW)
        self.assertEqual(body(limitations, "bugs"), "old bugs\n")


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for name, text in (("readme.md", README), ("LIMITATIONS.md", LIMITS), ("limitations-page.md", LIMITATIONS), ("release.yaml", WORKFLOW)):
            with open(os.path.join(self.tmp, name), "w") as f:
                f.write(text)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def main(self, *extra):
        args = ["--readme", os.path.join(self.tmp, "readme.md"), "--limitations-md", os.path.join(self.tmp, "LIMITATIONS.md"),
                "--limitations", os.path.join(self.tmp, "limitations-page.md"), "--roadmap", os.path.join(self.tmp, "missing.md"),
                "--workflow", os.path.join(self.tmp, "release.yaml"), "--offline"] + list(extra)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rg.main(args)
        return code, out.getvalue() + err.getvalue()

    def test_check_finds_drift_then_make_readme_fixes_it(self):
        code, out = self.main("--check")
        self.assertEqual(code, 1)
        self.assertIn("LIMITATIONS.md is not what readme-generate.py writes - run readme-generate.py", out)
        self.assertEqual(self.main()[0], 0)
        self.assertEqual(self.main("--check")[0], 0)
        with open(os.path.join(self.tmp, "readme.md")) as f:
            self.assertEqual(f.read(), README)                              # no downloads region: kept

    def test_a_missing_region_exits_2(self):
        with open(os.path.join(self.tmp, "limitations-page.md"), "w") as f:   # not limitations.md: macOS ignores case
            f.write("no regions here\n")
        code, out = self.main()
        self.assertEqual(code, 2)
        self.assertIn("readme-generate:", out)

    def test_the_repository_is_current(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rg.main(["--offline", "--check"])
        self.assertEqual(code, 0, err.getvalue())


if __name__ == "__main__":
    unittest.main()
