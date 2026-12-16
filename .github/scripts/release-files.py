#!/usr/bin/env python3
"""The release's files beyond its binaries and packages, made from what the Release run built,
so the release page lists what people download and four files for everything else:

    SHA256SUMS          the SHA-256 of every binary, package and of the three files below
    shint.intoto.jsonl  every attestation, as Sigstore bundles: each binary's three (provenance,
                        CycloneDX SBOM, SPDX SBOM), then the packages' provenance
    shint.sboms.zip     binaries/<binary>.cdx.json and .spdx.json;
                        images/image.<registry>.linux.<arch>.cdx.json and .spdx.json
    shint.reports.zip   govulncheck.txt; images/image.<registry>.linux.<arch>.grype.json and
                        .dockle.json; logs/make-check.log.gz; logs/build/ (every build job's log,
                        and INDEX.tsv)

    python3 .github/scripts/release-files.py --tag v4.6.0 --out DIR --binaries DIR
        [--packages DIR] [--packages-attestation FILE] [--images DIR] [--registries dockerhub,ghcr]
        [--govulncheck FILE] [--check-log FILE] [--build-logs FILE]

--binaries holds each binary with its .sha256, .cdx.json, .spdx.json and .intoto.jsonl (the
binaries jobs' artifacts); --packages the .deb and .rpm files with their .sha256 (linux-packages);
--images each registry's image.* files (docker-hub, ghcr); --build-logs build-logs.sh's archive.
Every .sha256 is checked against its file, and every attestation line must be a Sigstore bundle.

Each binary and package downloads.py names must be there, and the image files of each registry
in --registries. Whatever is missing is listed and the exit status is 1 - but the files are
written from what there is all the same, so a failed run's logs still reach its draft. In each
zip everything is under one folder, shint-<tag>-sboms/ or shint-<tag>-reports/, beside a
README.txt; entries are sorted and dated SOURCE_DATE_EPOCH (else 1980-01-01), so the same inputs
make the same zip. Standard library only, like the other scripts here.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import tarfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("downloads", os.path.join(HERE, "downloads.py"))
downloads = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(downloads)

BUNDLE_TYPE = "application/vnd.dev.sigstore.bundle"
BINARY_SBOMS = (".cdx.json", ".spdx.json")
IMAGE_RE = re.compile(r"^image\.([a-z0-9]+)\.linux\.([a-z0-9]+)\.(cdx|spdx|grype|dockle)\.json$")
IMAGE_KINDS = ("cdx", "spdx", "grype", "dockle")
IMAGE_ARCHES = ("amd64", "arm64")
LOG_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def check_sha256(path):
    """None when path's .sha256 names it and matches; else what is wrong."""
    name, sums = os.path.basename(path), path + ".sha256"
    if not os.path.isfile(sums):
        return "%s has no %s.sha256" % (name, name)
    with open(sums) as f:
        parts = f.read().split()
    if len(parts) != 2 or parts[1].lstrip("*") != name:
        return "%s.sha256 is not one line naming %s" % (name, name)
    if parts[0].lower() != sha256(path):
        return "%s does not match its .sha256" % name
    return None


def bundle_lines(path, want=None):
    """The Sigstore bundles in a .jsonl file, one per line, each checked to be one."""
    with open(path) as f:
        lines = [line.strip() for line in f if line.strip()]
    for n, line in enumerate(lines, 1):
        try:
            media = json.loads(line).get("mediaType", "")
        except (ValueError, AttributeError):
            media = ""
        if not media.startswith(BUNDLE_TYPE):
            raise ValueError("%s line %d is not a Sigstore bundle" % (os.path.basename(path), n))
    if want is not None and len(lines) != want:
        raise ValueError("%s has %d attestations, not %d" % (os.path.basename(path), len(lines), want))
    if not lines:
        raise ValueError("%s has no attestations" % os.path.basename(path))
    return lines


def zip_date():
    epoch = os.environ.get("SOURCE_DATE_EPOCH", "")
    if epoch.isdigit():
        t = time.gmtime(max(int(epoch), 315532800))   # a zip cannot say anything before 1980
        return t[:6]
    return (1980, 1, 1, 0, 0, 0)


def write_zip(path, folder, entries):
    """entries: {path inside folder: bytes}. Sorted, dated zip_date(), 0644."""
    date = zip_date()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(entries):
            info = zipfile.ZipInfo("%s/%s" % (folder, name), date_time=date)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, entries[name])


def read(path):
    with open(path, "rb") as f:
        return f.read()


def build_logs(path):
    """The files in build-logs.sh's archive (build-logs/<name>), as {name: bytes}: plain files
    with plain names only."""
    out = {}
    with tarfile.open(path, "r:gz") as t:
        for m in t.getmembers():
            if m.isdir() and m.name.rstrip("/") == "build-logs":
                continue
            folder, _, name = m.name.partition("/")
            if folder != "build-logs" or not m.isfile() or not LOG_NAME_RE.match(name):
                raise ValueError("%s holds %r, not a build-logs/<file>" % (os.path.basename(path), m.name))
            out[name] = t.extractfile(m).read()
    if "INDEX.tsv" not in out:
        raise ValueError("%s has no INDEX.tsv" % os.path.basename(path))
    return out


def readme(kind, tag, repo):
    if kind == "sboms":
        return ("shint %s - software bills of materials\n\n"
                "binaries/  each release binary's SBOM, CycloneDX 1.6 (<binary>.cdx.json) and SPDX 2.3\n"
                "           (<binary>.spdx.json): the Go release and every module it is built from.\n"
                "images/    each Docker image's, per registry and platform, made by Syft from the pushed\n"
                "           image (it lists the distroless base's packages too).\n\n"
                "Each is attested. The attestation holds the SBOM and ties it to the file it describes:\n"
                "  gh attestation verify shint.linux.amd64 --repo %s --predicate-type https://cyclonedx.org/bom\n"
                "(https://spdx.dev/Document/v2.3 for SPDX; add --bundle shint.intoto.jsonl to check against\n"
                "the release's own copy of the attestations).\n" % (tag, repo))
    return ("shint %s - reports and logs\n\n"
            "govulncheck.txt     the vulnerability check that gated the release\n"
            "images/             each Docker image's Grype vulnerability report (.grype.json) and Dockle\n"
            "                    check against the CIS Docker Benchmark (.dockle.json); they report and\n"
            "                    do not gate\n"
            "logs/make-check.log.gz\n"
            "                    the whole make check the release was approved on; its SHA-256 is signed\n"
            "                    in the check report (git notes refs/notes/checks of the release commit)\n"
            "logs/build/         every job of the release run, one log each, results in INDEX.tsv\n" % tag)


def make(a):
    """Writes the files into a.out; returns (what is missing or wrong, a summary)."""
    tag, version = a.tag, a.tag[1:]
    os.makedirs(a.out, exist_ok=True)
    problems, summary = [], []

    # ---- the binaries: each with its checksum, SBOMs and three attestations
    sboms, bundles, sums = {}, [], {}
    for name in downloads.binaries():
        path = os.path.join(a.binaries, name)
        if not os.path.isfile(path):
            problems.append("the binary %s" % name)
            continue
        wrong = check_sha256(path)
        if wrong:
            problems.append(wrong)
        sums[name] = sha256(path)
        for ext in BINARY_SBOMS:
            if os.path.isfile(path + ext):
                sboms["binaries/" + name + ext] = read(path + ext)
            else:
                problems.append("%s%s" % (name, ext))
        try:
            bundles += bundle_lines(path + ".intoto.jsonl", want=3)
        except (OSError, ValueError) as e:
            problems.append(str(e) if isinstance(e, ValueError) else "%s.intoto.jsonl" % name)

    # ---- the packages, and their attestation
    for name in downloads.packages(version):
        path = os.path.join(a.packages or "", name)
        if not a.packages or not os.path.isfile(path):
            problems.append("the package %s" % name)
            continue
        wrong = check_sha256(path)
        if wrong:
            problems.append(wrong)
        sums[name] = sha256(path)
    if a.packages_attestation and os.path.isfile(a.packages_attestation):
        try:
            bundles += bundle_lines(a.packages_attestation)
        except ValueError as e:
            problems.append(str(e))
    else:
        problems.append("the packages' attestation")

    # ---- the images' SBOMs and reports
    reports = {}
    found = set()
    if a.images and os.path.isdir(a.images):
        for name in sorted(os.listdir(a.images)):
            m = IMAGE_RE.match(name)
            if not m:
                problems.append("%s: not an image SBOM or report" % name)
                continue
            found.add(m.groups())
            (sboms if m.group(3) in ("cdx", "spdx") else reports)["images/" + name] = read(os.path.join(a.images, name))
    for registry in a.registries:
        for arch in IMAGE_ARCHES:
            for kind in IMAGE_KINDS:
                if (registry, arch, kind) not in found:
                    problems.append("image.%s.linux.%s.%s.json" % (registry, arch, kind))

    # ---- the reports and logs
    if a.govulncheck and os.path.isfile(a.govulncheck):
        reports["govulncheck.txt"] = read(a.govulncheck)
    else:
        problems.append("govulncheck.txt")
    if a.check_log and os.path.isfile(a.check_log):
        reports["logs/make-check.log.gz"] = read(a.check_log)
    else:
        problems.append("make-check.log.gz")
    if a.build_logs and os.path.isfile(a.build_logs):
        try:
            for name, data in build_logs(a.build_logs).items():
                reports["logs/build/" + name] = data
        except (ValueError, tarfile.TarError) as e:
            problems.append(str(e))
    else:
        problems.append("the build logs")

    # ---- the four files
    out = {n: os.path.join(a.out, n) for n, _ in downloads.EXTRAS}
    with open(out["shint.intoto.jsonl"], "w") as f:
        f.write("".join(line + "\n" for line in bundles))
    sboms["README.txt"] = readme("sboms", tag, a.repo).encode()
    reports["README.txt"] = readme("reports", tag, a.repo).encode()
    write_zip(out["shint.sboms.zip"], "shint-%s-sboms" % tag, sboms)
    write_zip(out["shint.reports.zip"], "shint-%s-reports" % tag, reports)
    for name in ("shint.intoto.jsonl", "shint.sboms.zip", "shint.reports.zip"):
        sums[name] = sha256(out[name])
    with open(out["SHA256SUMS"], "w") as f:
        f.write("".join("%s  %s\n" % (sums[n], n) for n in sorted(sums)))

    summary = [
        "| File | Holds |", "|---|---|",
        "| `SHA256SUMS` | %d files' SHA-256 |" % len(sums),
        "| `shint.intoto.jsonl` | %d attestations |" % len(bundles),
        "| `shint.sboms.zip` | %d SBOMs |" % (len(sboms) - 1),
        "| `shint.reports.zip` | %d reports and logs |" % (len(reports) - 1),
    ]
    return problems, summary


def main(argv):
    ap = argparse.ArgumentParser(description="SHA256SUMS, shint.intoto.jsonl, shint.sboms.zip and shint.reports.zip.")
    ap.add_argument("--tag", required=True, help="the release: v4.6.0 (not the rc: its files become the release's)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--binaries", required=True)
    ap.add_argument("--packages")
    ap.add_argument("--packages-attestation")
    ap.add_argument("--images")
    ap.add_argument("--registries", default="", help="whose image files must be there: dockerhub,ghcr")
    ap.add_argument("--govulncheck")
    ap.add_argument("--check-log")
    ap.add_argument("--build-logs")
    ap.add_argument("--repo", default="dmartsapp/shint")
    a = ap.parse_args(argv)
    if not re.match(r"^v\d+\.\d+\.\d+$", a.tag):
        print("release-files.py: --tag must be vX.Y.Z, not %r" % a.tag, file=sys.stderr)
        return 2
    a.registries = [r for r in a.registries.split(",") if r]
    problems, summary = make(a)
    lines = summary + ([""] + ["Missing or wrong: " + p for p in problems] if problems else [])
    print("\n".join(lines))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("## The release's other files\n\n" + "\n".join(lines) + "\n")
    for p in problems:
        print("::error title=Release files::%s" % p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
