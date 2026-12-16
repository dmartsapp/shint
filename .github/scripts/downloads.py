#!/usr/bin/env python3
"""What a shint release offers for download, in one list: every binary and Linux package, with
the names people know them by. The release page's Downloads table and the Install page's are
made from it, and release-files.py refuses a release that lacks a file it names.

    python3 .github/scripts/downloads.py markdown --tag v4.6.0-rc.4 --version 4.6.0 [--repo-url URL]
    python3 .github/scripts/downloads.py files --version 4.6.0

`markdown` writes the release page's Downloads section, its links to the files of the release
named --tag (an rc's page links to the rc's files); --version names the packages
(shint_4.6.0_amd64.deb). `files` lists every binary and package of that version, each with its
.sha256, one per line.

test_downloads.py keeps the list in step with the Release workflow's build matrix, the
Makefile's targets and linux-packages.sh's architectures. Standard library only, like the
other scripts here.
"""
import argparse
import sys

REPO_URL = "https://github.com/dmartsapp/shint"
INSTALL_URL = "https://shint.dmarts.app/docs/install.html"

# (GOOS, GOARCH, the system, its architecture as people say it), in the order the tables show them.
BINARIES = [
    ("darwin", "arm64", "macOS", "Apple silicon (arm64)"),
    ("darwin", "amd64", "macOS", "Intel (amd64)"),
    ("linux", "amd64", "Linux", "x86-64 (amd64)"),
    ("linux", "arm64", "Linux", "arm64 (aarch64)"),
    ("linux", "arm", "Linux", "32-bit ARM (ARMv6 and later)"),
    ("linux", "ppc64le", "Linux", "IBM Power (ppc64le)"),
    ("windows", "amd64", "Windows", "x86-64 (amd64)"),
    ("windows", "arm64", "Windows", "arm64"),
    ("freebsd", "amd64", "FreeBSD", "amd64"),
    ("freebsd", "arm64", "FreeBSD", "arm64"),
    ("openbsd", "amd64", "OpenBSD", "amd64"),
    ("openbsd", "arm64", "OpenBSD", "arm64"),
    ("netbsd", "amd64", "NetBSD", "amd64"),
    ("netbsd", "arm64", "NetBSD", "arm64"),
    ("solaris", "amd64", "Solaris", "amd64"),
    ("illumos", "amd64", "illumos (OmniOS, SmartOS)", "amd64"),
    ("aix", "ppc64", "AIX", "IBM POWER (ppc64)"),
    ("android", "arm64", "Android (Termux)", "arm64"),
]

# The Linux packages: (GOARCH of the binary inside, Debian's name for it, RPM's, as people say it).
PACKAGES = [
    ("amd64", "amd64", "x86_64", "x86-64"),
    ("arm64", "arm64", "aarch64", "arm64"),
    ("arm", "armhf", "armv7hl", "32-bit ARM"),
    ("ppc64le", "ppc64el", "ppc64le", "IBM Power (ppc64le)"),
]
DEB_SYSTEMS = "Debian, Ubuntu"
RPM_SYSTEMS = "Fedora, RHEL, Rocky, Alma"

# The rest of a release, made by release-files.py: (file, what it holds).
EXTRAS = [
    ("SHA256SUMS", "the SHA-256 of every file of the release"),
    ("shint.intoto.jsonl", "every attestation, as Sigstore bundles: each binary's provenance and SBOMs, "
                           "and each package's provenance"),
    ("shint.sboms.zip", "the software bills of materials, CycloneDX 1.6 and SPDX 2.3: each binary's "
                        "(binaries/) and each Docker image's (images/)"),
    ("shint.reports.zip", "the govulncheck report that gated the release, each image's Grype and Dockle "
                          "reports, and the logs: make check's and every build job's"),
]


def binary_name(goos, goarch):
    return "shint.%s.%s%s" % (goos, goarch, ".exe" if goos == "windows" else "")


def deb_name(version, deb):
    return "shint_%s_%s.deb" % (version, deb)


def rpm_name(version, rpm):
    return "shint-%s-1.%s.rpm" % (version, rpm)


def binaries():
    """Every binary's file name, in the tables' order."""
    return [binary_name(goos, goarch) for goos, goarch, _, _ in BINARIES]


def packages(version):
    """Every package's file name for version (4.6.0, no v): the .deb files, then the .rpm files."""
    return [deb_name(version, d) for _, d, _, _ in PACKAGES] + [rpm_name(version, r) for _, _, r, _ in PACKAGES]


def files(version):
    """Every binary and package of the release, each followed by its .sha256."""
    return [f for name in binaries() + packages(version) for f in (name, name + ".sha256")]


def systems():
    """BINARIES grouped by system, in order: [(system, [(goos, goarch, architecture, file)])]."""
    out = []
    for goos, goarch, system, arch in BINARIES:
        if not out or out[-1][0] != system:
            out.append((system, []))
        out[-1][1].append((goos, goarch, arch, binary_name(goos, goarch)))
    return out


def markdown(tag, version, repo_url=REPO_URL):
    """The release page's Downloads section, linking the files of the release named tag."""
    base = "%s/releases/download/%s/" % (repo_url, tag)

    def links(pairs):
        return " · ".join("[%s](%s%s)" % (label, base, name) for label, name in pairs)

    rows = ["| %s | %s |" % (system, links((arch, name) for _, _, arch, name in arches)) for system, arches in systems()]
    rows.append("| %s (`.deb`) | %s |" % (DEB_SYSTEMS, links((label, deb_name(version, d)) for _, d, _, label in PACKAGES)))
    rows.append("| %s (`.rpm`) | %s |" % (RPM_SYSTEMS, links((label, rpm_name(version, r)) for _, _, r, label in PACKAGES)))
    extras = ["- [`%s`](%s%s) - %s." % (name, base, name, what) for name, what in EXTRAS]
    return "\n".join(
        ["### Downloads", "",
         "Each binary is one file, with nothing else to install, and every file has its SHA-256 beside it "
         "(`<file>.sha256`). Homebrew, apt, dnf and Docker: see [Install](%s)." % INSTALL_URL, "",
         "| System | Download |", "|---|---|"] + rows +
        ["", "Everything else is in four files:", ""] + extras) + "\n"


def main(argv):
    ap = argparse.ArgumentParser(description="The files a shint release offers for download.")
    sub = ap.add_subparsers(dest="what", required=True)
    md = sub.add_parser("markdown", help="the release page's Downloads section")
    md.add_argument("--tag", required=True, help="the release whose files the links name: v4.6.0 or v4.6.0-rc.4")
    md.add_argument("--version", required=True, help="the version the packages are named for: 4.6.0")
    md.add_argument("--repo-url", default=REPO_URL)
    fl = sub.add_parser("files", help="every binary and package, each with its .sha256")
    fl.add_argument("--version", required=True)
    a = ap.parse_args(argv)
    version = a.version[1:] if a.version.startswith("v") else a.version
    if a.what == "markdown":
        sys.stdout.write(markdown(a.tag, version, a.repo_url))
    else:
        sys.stdout.write("\n".join(files(version)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
