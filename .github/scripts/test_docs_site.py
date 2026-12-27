#!/usr/bin/env python3
"""Tests of docs-site.py: the guard (which pull requests may go into docs and main) and the
draft marking (a page of a line not released yet, as the site serves it)."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("docs_site", Path(__file__).with_name("docs-site.py"))
ds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ds)

DOC = ["docs/src/telnet.md", "docs/telnet.html", "drafts/v4.7/docs/src/ping.md", "ROADMAP.md"]


class Guard(unittest.TestCase):
    def test_a_topic_into_docs(self):
        self.assertEqual(ds.guard("docs", "dev/docs/telnet-timeout", DOC), [])

    def test_docs_into_main(self):
        self.assertEqual(ds.guard("main", "docs", DOC + [".github/workflows/docs.yaml"]), [])

    def test_other_branch_names_are_refused(self):
        for base, head in [("docs", "telnet-fix"), ("docs", "dev/v4.6.1/web"), ("docs", "dev/docs/Upper"),
                           ("main", "dev/docs/x"), ("main", "release/v4.6"), ("main", "dependabot/x")]:
            self.assertTrue(ds.guard(base, head, DOC), (base, head))

    def test_only_docs_and_main(self):
        self.assertTrue(ds.guard("release/v4.6", "dev/docs/x", DOC))

    def test_files_outside_the_docs_are_refused(self):
        for f in ["main.go", "README.md", ".github/workflows/release.yaml", ".github/scripts/release.py", "lib/x.go", "docs.go"]:
            problems = ds.guard("docs", "dev/docs/x", DOC + [f])
            self.assertEqual(len(problems), 1, f)
            self.assertIn(f, problems[0])

    def test_the_old_wiki_folder_counts_as_documentation(self):
        self.assertEqual(ds.guard("docs", "dev/docs/x", ["wiki/Home.md", "docs/src/project.md"]), [])

    def test_its_own_tooling_may_change(self):
        self.assertEqual(ds.guard("docs", "dev/docs/x", [".github/scripts/docs-site.py", ".github/scripts/test_docs_site.py"]), [])


PAGE = '<!DOCTYPE html>\n<html>\n<head>\n<title>x</title>\n</head>\n<body class="page">\n<main>hi</main>\n</body>\n</html>\n'


class Draft(unittest.TestCase):
    def test_a_draft_page_is_noindex_and_says_so(self):
        out = ds.mark_draft(PAGE, "4.7")
        self.assertIn('<meta name="robots" content="noindex">\n</head>', out)
        self.assertIn('<body class="page">\n<div class="draft-banner"', out)
        self.assertIn("shint 4.7 is not released yet", out)
        self.assertIn('href="/docs/"', out)

    def test_marking_twice_changes_nothing(self):
        once = ds.mark_draft(PAGE, "4.7")
        self.assertEqual(ds.mark_draft(once, "4.7"), once)
        self.assertEqual(once.count("draft-banner"), 1)


class AfterARelease(unittest.TestCase):
    def test_the_releases_page_gives_the_roadmaps_words(self):
        self.assertEqual(ds.release_facts("# shint v4.6.1\n\nSummary: a fix \nIncludes: v4.4.0, v4.4.1\n"), ("a fix", ["v4.4.0", "v4.4.1"]))
        self.assertEqual(ds.release_facts("Summary: a fix\nIncludes:\n\n> v4.6.0 is not folded\n"), ("a fix", []))
        self.assertEqual(ds.release_facts("nothing"), ("", []))

    def test_the_roadmap_row_links_to_the_releases_page(self):
        want = "| [**v4.6.1**](releases/v4.6.1.md) | Released | x |\n| **v4.7.0** | y | z |\n"
        for row in ("**v4.6.1**", "[**v4.6.1**](https://github.com/o/r/blob/release/v4.6/branch_readme.md)", "[**v4.6.1**](releases/v4.6.1.md)"):
            self.assertEqual(ds.link_release("| %s | Released | x |\n| **v4.7.0** | y | z |\n" % row, "v4.6.1"), want)

    def test_what_it_cannot_do_it_says(self):
        self.assertIn("not a release tag", ds.after_release("v4.6.1-rc.1")[0])
        original, ds.releases = ds.releases, lambda: {(4, 6): "v4.6.1", (9, 9): "v9.9.0"}
        try:
            self.assertIn("not the newest release of its line", ds.after_release("v4.6.0")[0])
            self.assertIn("docs/v4.6 is not here", ds.after_release("v4.6.1")[0])   # an older line without its folder
        finally:
            ds.releases = original


if __name__ == "__main__":
    unittest.main(verbosity=1)
