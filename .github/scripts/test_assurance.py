#!/usr/bin/env python3
"""Tests for assurance.py's own logic, offline: reading checksums, version strings and build
information, the rebuild command, the suppressions, the verdict and the report.

    python3 .github/scripts/test_assurance.py

The checks against a real release (downloads, gh attestation verify, the rebuild) need the
network and GitHub; run make assurance VERSION=X.Y.Z for those.
"""
import importlib.util
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("assurance", os.path.join(HERE, "assurance.py"))
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)

COMMIT = "91744fd8693d3067ac9c9aa179e724635d2602bd"
VS = "v4.5.2/%s/2026-12-12T19:16:10+0000" % COMMIT


def settings(**kv):
    base = {"-buildmode": "exe", "-compiler": "gc", "-trimpath": "true", "CGO_ENABLED": "0", "GOARCH": "amd64",
            "GOOS": "linux", "GOAMD64": "v1", "vcs": "git", "vcs.revision": COMMIT, "vcs.modified": "false",
            "DefaultGODEBUG": "x=1"}
    base.update(kv)
    return {"GoVersion": "go1.27.5", "Settings": [{"Key": k, "Value": v} for k, v in base.items() if v is not None]}


def ok(detail="fine"):
    return {"ok": True, "detail": detail}


def result(**over):
    """A made-up result of a passing run: one binary, one package."""
    res = {
        "version": "4.5.2", "tag": "v4.5.2", "repo": A.REPO, "generated": "2026-12-18T14:42:07Z",
        "generator": {"script_commit": "37e09c5e28f5aaaa", "host": "darwin/arm64", "go": "go version go1.27.5 darwin/arm64",
                      "gh": "gh version 2.108.0 (2026-12-16)"},
        "commit": {"commit": COMMIT, "tree": "80e7f3cc658f" + "0" * 28, "time": "2026-12-12T19:09:05Z", "subject": "release"},
        "layout": "separate", "notes": [],
        "artifacts": [
            {"file": "shint.linux.amd64", "kind": "binary", "sha256": "c6" * 32, "size": 1, "checksum": ok(), "origin": ok(),
             "attestations": {"provenance": ok(), "CycloneDX": ok(), "SPDX": ok()}, "rebuilt": ok("identical"),
             "build": {"go": "go1.27.5", "env": {"CGO_ENABLED": "0", "GOOS": "linux", "GOARCH": "amd64", "GOAMD64": "v1"},
                       "tags": None, "version_string": VS}},
            {"file": "shint_4.5.2_amd64.deb", "kind": "package", "sha256": "d0" * 32, "size": 1, "checksum": ok(),
             "attestations": {"provenance": ok()}, "rebuilt": {"ok": None, "detail": "not rebuilt: a package"}},
        ],
        "extras": [{"file": "govulncheck.txt", "sha256": "ab" * 32, "checksum": ok()},
                   {"file": "shint.linux.amd64.cdx.json", "sha256": "cd" * 32, "checksum": ok()}],
        "sboms": [{"file": "shint.linux.amd64.cdx.json", "binary": "shint.linux.amd64", "format": "CycloneDX", "sha256": "cd" * 32, "attested": ok()}],
        "check_report": {"present": True, "check": ok("signed by farhansabbir on darwin/arm64 at 2026-12-12T19:13:33Z, tree 80e7f3cc658f"),
                         "created": "2026-12-12T19:13:33Z", "host": {"os": "darwin", "arch": "arm64"}, "tools": {"go": "go1.27.5"},
                         "stages": [{"name": "govulncheck", "ok": True, "detail": "No vulnerabilities found"},
                                    {"name": "black-box battery", "ok": True, "detail": "621 cases: 621 passed"}],
                         "log_kept": False, "principal": "farhansabbir", "key": "SHA256:abc", "key_on_github": "none"},
        "suppressions": [{"file": "lib/x.go", "line": 3, "text": "//nolint:gosec // G304: the path is the user's own"}],
        "vulns": {"at_release": ok("No vulnerabilities found"),
                  "now": {"ok": True, "detail": {"called": [], "imported": ["GO-2026-0001"], "tool": "govulncheck@v1.11.0"}},
                  "now_on": "shint.linux.amd64"},
    }
    res.update(over)
    res["verdict"] = A.verdict(res)
    return res


class Small(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(A.norm_version("v4.6.0"), "4.6.0")
        self.assertEqual(A.norm_version(" 4.6.0-rc.4 "), "4.6.0-rc.4")
        self.assertEqual(A.base_version("4.6.0-rc.4"), "4.6.0")
        for bad in ("", "4.6", "4.6.0-beta", "latest", "v4.6.0.1"):
            with self.assertRaises(A.Usage):
                A.norm_version(bad)

    def test_parse_sums_reads_both_marks_and_skips_junk(self):
        text = "%s  shint.linux.amd64\n%s *shint.windows.amd64.exe\nnot a line\n%s  \n" % ("a" * 64, "b" * 64, "c" * 63)
        self.assertEqual(A.parse_sums(text), {"shint.linux.amd64": "a" * 64, "shint.windows.amd64.exe": "b" * 64})

    def test_version_strings(self):
        data = b"\x00junk" + VS.encode() + b"\x00more" + VS.encode() + b"\x00"
        self.assertEqual(A.version_strings(data), [VS])
        rc = "v4.6.0-rc.4/%s/2026-12-16T23:08:18-0600" % COMMIT
        self.assertEqual(A.version_strings(rc.encode()), [rc])
        self.assertEqual(A.version_strings(b"v4.5.2/short/2026"), [])

    def test_govulncheck_summary(self):
        self.assertEqual(A.govulncheck_summary("=== Symbol Results ===\n\nNo vulnerabilities found.\n"), "No vulnerabilities found")
        self.assertEqual(A.govulncheck_summary("Your code is affected by 2 vulnerabilities from 1 module."), "affected by 2 vulnerabilities")
        self.assertEqual(A.govulncheck_summary("Your code is affected by 1 vulnerability from the Go standard library."), "affected by 1 vulnerability")
        self.assertEqual(A.govulncheck_summary("Vulnerability #1: GO-1\nVulnerability #2: GO-2\n"), "2 vulnerabilities listed")
        self.assertEqual(A.govulncheck_summary("something else"), "no summary line found")

    def test_rule_counts(self):
        sup = [{"file": "a.go", "text": "//nolint:gosec // G115: fits"}, {"file": "b.go", "text": "//nolint:gosec // G115 and G304"},
               {"file": "c_test.go", "text": "#nosec G304 -- test file"}]
        self.assertEqual(A.rule_counts(sup), "By gosec rule: G115 x2, G304 x2; 1 in tests.")
        self.assertEqual(A.rule_counts([]), "")


class Build(unittest.TestCase):
    def test_plan_takes_the_environment_from_the_build_information(self):
        p = A.build_plan(settings(GOARM="6", GOARCH="arm", GOAMD64=None))
        self.assertEqual(p["go"], "go1.27.5")
        self.assertEqual(p["env"], {"CGO_ENABLED": "0", "GOARCH": "arm", "GOARM": "6", "GOOS": "linux"})
        self.assertEqual((p["revision"], p["modified"], p["problems"]), (COMMIT, "false", []))

    def test_plan_names_what_release_yaml_would_not_have_done(self):
        p = A.build_plan(settings(**{"-trimpath": None, "-gcflags": "all=-N", "-compiler": "gccgo"}))
        self.assertEqual(p["problems"], ["not built with -trimpath", "built with the gccgo compiler",
                                         "built with flags release.yaml does not use: -gcflags"])
        self.assertEqual(A.build_plan(settings(**{"-tags": "netgo"}))["tags"], "netgo")
        self.assertIn("no Go version in its build information", A.build_plan({"Settings": []})["problems"])

    def test_go_version_with_experiments(self):
        info = settings()
        info["GoVersion"] = "go1.27.5 X:nocoverageredesign"
        self.assertEqual(A.build_plan(info)["go"], "go1.27.5")

    def test_plan_keeps_the_module_version(self):
        info = settings()
        info["Main"] = {"Path": "github.com/dmartsapp/shint/v4", "Version": "v4.6.0-rc.6"}
        self.assertEqual(A.build_plan(info)["module_version"], "v4.6.0-rc.6")
        self.assertEqual(A.build_plan(settings())["module_version"], "")

    def test_module_tag_is_the_tag_the_build_saw(self):
        for v in ("v4.6.0-rc.6", "v4.6.0", "v4.6.10-beta.1"):
            self.assertEqual(A.module_tag(v), v)
        # no tag on the commit: Go wrote (devel), a pseudo-version or a dirty mark
        for v in ("", None, "(devel)", "v4.6.1-0.20261218154224-5718f6b5620d", "v4.6.0-rc.6.0.20261218154224-5718f6b5620d",
                  "v4.0.0-20261218154224-5718f6b5620d", "v4.6.0+dirty", "4.6.0"):
            self.assertIsNone(A.module_tag(v), v)

    def test_build_tree_has_the_commit_and_only_the_tag_the_build_saw(self):
        g = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgSign=false", "-c", "tag.gpgSign=false"]
        with tempfile.TemporaryDirectory() as d:
            repo = os.path.join(d, "repo")
            subprocess.run(["git", "init", "-q", repo], check=True)
            for n in ("one", "two"):
                open(os.path.join(repo, n), "w").write(n)
                subprocess.run(g + ["-C", repo, "add", n], check=True)
                subprocess.run(g + ["-C", repo, "commit", "-q", "-m", n], check=True)
            head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD~1"], capture_output=True, text=True, check=True).stdout.strip()
            for t in ("v1.0.0-rc.1", "v1.0.0"):
                subprocess.run(g + ["-C", repo, "tag", t, head], check=True)
            tags = lambda t: subprocess.run(["git", "-C", t, "tag", "--list"], capture_output=True, text=True, check=True).stdout.split()
            at = lambda t: subprocess.run(["git", "-C", t, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
            t = A.build_tree(d, head, "v1.0.0-rc.1", repo=repo)
            self.assertEqual((tags(t), at(t)), (["v1.0.0-rc.1"], head))
            self.assertFalse(os.path.exists(os.path.join(t, "two")))
            # made again, it starts over
            t = A.build_tree(d, head, None, repo=repo)
            self.assertEqual((tags(t), at(t)), ([], head))

    def test_build_command(self):
        self.assertEqual(A.build_argv(VS, "/o/x"), ["go", "build", "-buildvcs=true", "-trimpath",
                                                    "-ldflags=-s -w -X main.Version=" + VS, "-o", "/o/x", "."])
        self.assertIn("-tags", A.build_argv(VS, "x", "netgo"))
        line = A.shell_line({"GOOS": "linux", "CGO_ENABLED": "0"}, "go1.27.5", VS, "rebuilt")
        self.assertEqual(line, "CGO_ENABLED=0 GOOS=linux GOTOOLCHAIN=go1.27.5 GOFLAGS= GOENV=off go build -buildvcs=true "
                               "-trimpath -ldflags='-s -w -X main.Version=%s' -o rebuilt ." % VS)


class Suppressions(unittest.TestCase):
    def test_finds_them_with_their_reasons(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "lib"))
            os.makedirs(os.path.join(d, "vendor"))
            os.makedirs(os.path.join(d, "testdata"))
            with open(os.path.join(d, "lib", "a.go"), "w") as f:
                f.write("package lib\n"
                        "x := 1 //nolint:gosec // G115: fits\n"
                        "c := tls.Config{InsecureSkipVerify: true} // #nosec G402 -- verification is done by verifyChain:\n"
                        "\t// skipping it here is what lets an expired certificate be shown.\n"
                        "\t// A Third sentence that is not part of it.\n"
                        "y := 2\n")
            for skipped in ("vendor", "testdata"):
                with open(os.path.join(d, skipped, "b.go"), "w") as f:
                    f.write("z := 1 //nolint:gosec\n")
            with open(os.path.join(d, "lib", "notes.txt"), "w") as f:
                f.write("#nosec in prose\n")
            found = A.scan_suppressions(d)
        self.assertEqual([(s["file"], s["line"]) for s in found], [("lib/a.go", 2), ("lib/a.go", 3)])
        self.assertEqual(found[0]["text"], "//nolint:gosec // G115: fits")
        self.assertEqual(found[1]["text"], "#nosec G402 -- verification is done by verifyChain: "
                                           "skipping it here is what lets an expired certificate be shown.")


class Verdict(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(result()["verdict"], {"result": "PASS", "failed": 0, "not_checked": 0})

    def test_a_failure_is_a_fail(self):
        res = result()
        res["artifacts"][0]["rebuilt"] = {"ok": False, "detail": "differs: 00"}
        self.assertEqual(A.verdict(res), {"result": "FAIL", "failed": 1, "not_checked": 0})

    def test_what_could_not_run_makes_it_incomplete_but_a_package_never_does(self):
        res = result()
        res["vulns"]["now"] = {"ok": None, "detail": "govulncheck is not installed"}
        self.assertEqual(A.verdict(res), {"result": "INCOMPLETE", "failed": 0, "not_checked": 1})
        res = result()
        res["artifacts"][0]["rebuilt"] = {"ok": None, "detail": "not rebuilt"}
        self.assertEqual(A.verdict(res)["result"], "INCOMPLETE")


class Report(unittest.TestCase):
    def test_a_passing_report(self):
        md = A.render(result())
        for want in ("# shint v4.5.2 - release assurance report", "**Result: PASS** - every check below passed.",
                     "| Rebuilt from source | 1 of 1 binaries identical, byte for byte |",
                     "github.com/farhansabbir lists no SSH signing keys to compare it with",
                     "black-box battery: 621 cases: 621 passed",
                     "| `shint.linux.amd64` | `%s` | ok | provenance ok, CycloneDX ok, SPDX ok | identical |" % ("c6" * 32),
                     "| `shint_4.5.2_amd64.deb` | `%s` | ok | provenance ok | - |" % ("d0" * 32),
                     "| `govulncheck.txt` |", "### Checks that did not pass\n\nNone.",
                     "By gosec rule: G304 x1.", "make assurance VERSION=4.5.2",
                     "-ldflags='-s -w -X main.Version=%s'" % VS,
                     "in modules or packages it contains but does not call: GO-2026-0001"):
            self.assertIn(want, md)
        # an SBOM file is listed under SBOMs, not again under Artifacts
        self.assertNotIn("| `shint.linux.amd64.cdx.json` | `%s` | ok | - | - |" % ("cd" * 32), md)

    def test_the_reproduce_commands_tag_the_clone_as_the_build_saw_it(self):
        res = result()
        res["artifacts"][0]["build"]["module_version"] = "v4.5.2-rc.1"
        md = A.render(res)
        self.assertIn("git clone --no-tags %s src && cd src && git checkout %s && git tag v4.5.2-rc.1" % (A.REPO_URL, COMMIT), md)
        self.assertIn("The clone has no tags but `v4.5.2-rc.1`", md)
        self.assertIn("built as its release candidate", md)
        res["artifacts"][0]["build"]["module_version"] = "v4.5.2"
        self.assertIn("the release's own", A.render(res))
        res["artifacts"][0]["build"]["module_version"] = "(devel)"
        md = A.render(res)
        self.assertIn("git checkout %s\n" % COMMIT, md)
        self.assertNotIn("The clone has no tags", md)

    def test_a_failing_report_says_what_failed(self):
        res = result()
        res["artifacts"][0]["attestations"]["SPDX"] = {"ok": False, "detail": "no matching attestation"}
        res["verdict"] = A.verdict(res)
        md = A.render(res)
        self.assertIn("**Result: FAIL** - 1 check did not pass", md)
        self.assertIn("- `shint.linux.amd64` - attestation (SPDX): **FAILED** - no matching attestation", md)


if __name__ == "__main__":
    unittest.main(verbosity=1)
