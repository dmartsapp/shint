#!/usr/bin/env python3
"""Tests for release-files.py, on a made-up release: what goes into SHA256SUMS,
shint.intoto.jsonl and the two zips, where, and what is refused.

    python3 .github/scripts/test_release_files.py
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import tarfile
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("release_files", os.path.join(HERE, "release-files.py"))
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
D = R.downloads

BUNDLE = json.dumps({"mediaType": "application/vnd.dev.sigstore.bundle.v0.3+json", "n": 0})


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb" if isinstance(data, bytes) else "w") as f:
        f.write(data)


def slurp(path):
    with open(path, "rb") as f:
        return f.read()


def with_sha(path, data):
    write(path, data)
    write(path + ".sha256", "%s  %s\n" % (hashlib.sha256(data).hexdigest(), os.path.basename(path)))


class ReleaseFiles(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.p = lambda *a: os.path.join(self.dir, *a)
        for name in D.binaries():
            b = self.p("bin", name)
            with_sha(b, ("binary " + name).encode())
            write(b + ".cdx.json", '{"bomFormat": "CycloneDX"}')
            write(b + ".spdx.json", '{"spdxVersion": "SPDX-2.3"}')
            write(b + ".intoto.jsonl", "\n".join([BUNDLE] * 3) + "\n")
        for name in D.packages("4.6.0"):
            with_sha(self.p("pkg", name), ("package " + name).encode())
        write(self.p("pkg-bundle", "shint.packages.intoto.jsonl"), BUNDLE + "\n")
        for reg in ("dockerhub", "ghcr"):
            for arch in ("amd64", "arm64"):
                for kind in ("cdx", "spdx", "grype", "dockle"):
                    write(self.p("images", "image.%s.linux.%s.%s.json" % (reg, arch, kind)), "{}")
        write(self.p("govulncheck.txt"), "No vulnerabilities found.\n")
        write(self.p("make-check.log.gz"), b"\x1f\x8bgzipped log")
        self.tar(("build-logs/INDEX.tsv", b"file\tresult\tjob\n01-Build.log\tsuccess\tBuild\n"),
                 ("build-logs/01-Build.log", b"built\n"))

    def tar(self, *members, name="build-logs.tar.gz"):
        with tarfile.open(self.p(name), "w:gz") as t:
            d = tarfile.TarInfo("build-logs")
            d.type = tarfile.DIRTYPE
            t.addfile(d)
            for path, data in members:
                info = tarfile.TarInfo(path)
                info.size = len(data)
                t.addfile(info, io.BytesIO(data))

    def run_it(self, *extra, registries="dockerhub,ghcr"):
        args = ["--tag", "v4.6.0", "--out", self.p("out"), "--binaries", self.p("bin"), "--packages", self.p("pkg"),
                "--packages-attestation", self.p("pkg-bundle", "shint.packages.intoto.jsonl"),
                "--images", self.p("images"), "--registries", registries, "--govulncheck", self.p("govulncheck.txt"),
                "--check-log", self.p("make-check.log.gz"), "--build-logs", self.p("build-logs.tar.gz")] + list(extra)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = R.main(args)
        return rc, out.getvalue()

    def names(self, zipname):
        with zipfile.ZipFile(self.p("out", zipname)) as z:
            return z.namelist()

    def test_a_whole_release(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        self.assertEqual(sorted(os.listdir(self.p("out"))), ["SHA256SUMS", "shint.intoto.jsonl", "shint.reports.zip", "shint.sboms.zip"])

        sums = dict(reversed(line.split("  ")) for line in slurp(self.p("out", "SHA256SUMS")).decode().splitlines())
        self.assertEqual(set(sums), set(D.binaries() + D.packages("4.6.0") + ["shint.intoto.jsonl", "shint.sboms.zip", "shint.reports.zip"]))
        for name, digest in sums.items():
            path = self.p("out", name) if name.startswith("shint.") and name.endswith((".zip", ".jsonl")) else (
                self.p("bin", name) if name in D.binaries() else self.p("pkg", name))
            self.assertEqual(hashlib.sha256(slurp(path)).hexdigest(), digest, name)

        self.assertEqual(len(slurp(self.p("out", "shint.intoto.jsonl")).splitlines()), 3 * 18 + 1)

        sboms = self.names("shint.sboms.zip")
        self.assertTrue(all(n.startswith("shint-v4.6.0-sboms/") for n in sboms))
        self.assertIn("shint-v4.6.0-sboms/binaries/shint.windows.arm64.exe.spdx.json", sboms)
        self.assertIn("shint-v4.6.0-sboms/images/image.ghcr.linux.arm64.cdx.json", sboms)
        self.assertIn("shint-v4.6.0-sboms/README.txt", sboms)
        self.assertEqual(len(sboms), 18 * 2 + 8 + 1)
        self.assertEqual(sboms, sorted(sboms))

        reports = self.names("shint.reports.zip")
        self.assertEqual(sorted(n.split("/", 1)[1] for n in reports), sorted([
            "README.txt", "govulncheck.txt", "logs/make-check.log.gz", "logs/build/INDEX.tsv", "logs/build/01-Build.log"]
            + ["images/image.%s.linux.%s.%s.json" % (r, a, k) for r in ("dockerhub", "ghcr") for a in ("amd64", "arm64")
               for k in ("grype", "dockle")]))
        with zipfile.ZipFile(self.p("out", "shint.reports.zip")) as z:
            self.assertEqual(z.read("shint-v4.6.0-reports/logs/make-check.log.gz"), b"\x1f\x8bgzipped log")
        self.assertIn("| `shint.intoto.jsonl` | 55 attestations |", out)

    def test_the_same_inputs_make_the_same_zips(self):
        os.environ["SOURCE_DATE_EPOCH"] = "1765000000"
        self.addCleanup(os.environ.pop, "SOURCE_DATE_EPOCH")
        self.run_it()
        first = {n: slurp(self.p("out", n)) for n in os.listdir(self.p("out"))}
        shutil.rmtree(self.p("out"))
        self.run_it()
        self.assertEqual(first, {n: slurp(self.p("out", n)) for n in os.listdir(self.p("out"))})
        with zipfile.ZipFile(self.p("out", "shint.sboms.zip")) as z:
            self.assertEqual(z.infolist()[0].date_time[:3], (2025, 12, 6))

    def test_a_missing_image_is_named_and_the_files_are_still_written(self):
        os.remove(self.p("images", "image.ghcr.linux.amd64.grype.json"))
        rc, out = self.run_it()
        self.assertEqual(rc, 1)
        self.assertIn("image.ghcr.linux.amd64.grype.json", out)
        self.assertIn("logs/build/01-Build.log", [n.split("/", 1)[1] for n in self.names("shint.reports.zip")])

    def test_a_registry_that_did_not_run_is_not_missing(self):
        for n in os.listdir(self.p("images")):
            if ".dockerhub." in n:
                os.remove(self.p("images", n))
        self.assertEqual(self.run_it(registries="ghcr")[0], 0)
        self.assertEqual(self.run_it(registries="dockerhub,ghcr")[0], 1)

    def test_a_checksum_that_does_not_match(self):
        write(self.p("bin", "shint.linux.amd64"), b"something else")
        rc, out = self.run_it()
        self.assertEqual(rc, 1)
        self.assertIn("shint.linux.amd64 does not match its .sha256", out)

    def test_missing_packages_and_logs(self):
        shutil.rmtree(self.p("pkg"))
        os.remove(self.p("build-logs.tar.gz"))
        rc, out = self.run_it()
        self.assertEqual(rc, 1)
        self.assertIn("the package shint_4.6.0_amd64.deb", out)
        self.assertIn("the build logs", out)

    def test_an_attestation_file_that_is_not_bundles(self):
        write(self.p("bin", "shint.aix.ppc64.intoto.jsonl"), BUNDLE + "\nnot json\n" + BUNDLE + "\n")
        rc, out = self.run_it()
        self.assertEqual(rc, 1)
        self.assertIn("shint.aix.ppc64.intoto.jsonl line 2 is not a Sigstore bundle", out)
        write(self.p("bin", "shint.aix.ppc64.intoto.jsonl"), BUNDLE + "\n")
        self.assertIn("has 1 attestations, not 3", self.run_it()[1])

    def test_a_build_log_archive_with_a_path_out_of_it(self):
        self.tar(("build-logs/INDEX.tsv", b"x"), ("build-logs/../../evil", b"x"))
        rc, out = self.run_it()
        self.assertEqual(rc, 1)
        self.assertIn("not a build-logs/<file>", out)
        self.assertFalse(any("evil" in n for n in self.names("shint.reports.zip")))

    def test_an_unknown_file_among_the_images(self):
        write(self.p("images", "notes.txt"), "x")
        rc, out = self.run_it()
        self.assertEqual(rc, 1)
        self.assertIn("notes.txt: not an image SBOM or report", out)

    def test_the_tag_must_be_a_release(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(R.main(["--tag", "v4.6.0-rc.4", "--out", self.p("o"), "--binaries", self.p("bin")]), 2)


if __name__ == "__main__":
    unittest.main()
