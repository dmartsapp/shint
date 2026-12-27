#!/usr/bin/env python3
"""What a shint release offers for download, in one list: every binary and Linux package, with
the names people know them by. The release page's Downloads table and the Install page's are
made from it, and release-files.py refuses a release that lacks a file it names.

    python3 .github/scripts/downloads.py markdown --tag v4.6.0-rc.4 --version 4.6.0 [--repo-url URL]
    python3 .github/scripts/downloads.py files --version 4.6.0

`markdown` writes the release page's Downloads section, its links to the files of the release
named --tag (an rc's page links to the rc's files); --version names the packages
(shint_4.6.0_amd64.deb). `files` lists every binary and package of that version, each with its
.sha256, one per line. readme() is the README's table (readme-generate.py writes it): the
binaries of the latest release, whose names carry no version, so it changes only with this list.

Each system has a small icon from docs/assets/os/ (ICONS; their sources and licences are in
docs/assets/os/README.md), on the branch `docs`: a release line has no docs/ (#171), so the release
page loads them from there.

test_downloads.py keeps the list in step with the Release workflow's build matrix, the
Makefile's targets and linux-packages.sh's architectures. Standard library only, like the
other scripts here.
"""
import argparse
import os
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

# Each system's icon in docs/assets/os/, by GOOS.
# Solaris and AIX have no logo that may be reused, so they share a plain server.
ICON_DIR = "docs/assets/os"
ICON_REF = "docs"  # the branch that has them
ICONS = {"darwin": "macos", "linux": "linux", "windows": "windows", "freebsd": "freebsd",
         "openbsd": "openbsd", "netbsd": "netbsd", "solaris": "server", "illumos": "illumos",
         "aix": "server", "android": "android"}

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


def icon_path(key):
    """The icon of a GOOS, or any icon's name, as a path in the repository."""
    if key not in ICONS:
        return "%s/%s.svg" % (ICON_DIR, key)
    return "%s/%s.svg" % (ICON_DIR, ICONS[key])


def img(src):
    """A 16-pixel icon for a table cell; the system's name follows it, so it needs no alt text."""
    return '<img src="%s" width="16" height="16" alt="">' % src


def tree_url(repo_url, ref, path):
    """path in the repository at ref, as a URL an image can load from (raw.githubusercontent.com
    serves an SVG as image/svg+xml; another server's /raw/ path does the same)."""
    if repo_url.startswith("https://github.com/"):
        return "https://raw.githubusercontent.com/%s/%s/%s" % (repo_url[len("https://github.com/"):], ref, path)
    return "%s/raw/%s/%s" % (repo_url, ref, path)


# The download table of the README and the release page, in HTML so Linux can span its three rows:
# one row per system with its binaries, each named by its architecture, and under Linux, after the
# binaries for any distribution, the two families with their package managers. Each distribution
# named was installed from pkg.dmarts.app in a container before being listed (2026-12-22: Debian 12
# and 13, Ubuntu 22.04 and 24.04, Fedora, Rocky 9, Alma 9, CentOS Stream 9, Oracle Linux 8 and 9,
# UBI 9, Amazon Linux 2023, openSUSE Leap 15.6 and Tumbleweed). The release page links each package
# file too; the README cannot, as their names carry the version.
# The distributions each Linux package manager was tested on, one per line with its own icon:
# (icon, name). Oracle Linux and Amazon Linux have no logo we may reuse, so they show Tux.
DISTROS = {
    "apt": [("debian", "Debian"), ("ubuntu", "Ubuntu")],
    "dnf": [("redhat", "RHEL"), ("fedora", "Fedora"), ("centos", "CentOS"), ("rocky", "Rocky"),
            ("almalinux", "Alma"), ("linux", "Oracle"), ("linux", "Amazon")],
    "zypper": [("opensuse", "openSUSE")],
}


def distro_lines(manager, icon_file, sep="<br>"):
    """A package manager's distributions as HTML, icon and name, never broken: one per line in
    the table; an install box lists them in a line (sep ", ")."""
    return sep.join("%s&nbsp;%s" % (img(icon_file(icon)), name.replace(" ", "&nbsp;")) for icon, name in DISTROS[manager])


# The packages of the systems other than Linux, by GOOS: (icon, name, link).
OTHER_PACKAGES = {"darwin": [("homebrew", "Homebrew", "https://github.com/dmartsapp/homebrew-tap")]}
# Linux's package rows: (managers with their Install sections, file kind, a package's arch).
LINUX_FAMILIES = [
    ([("dnf", INSTALL_URL + "#fedora-rhel-rocky-and-alma-dnf"), ("zypper", INSTALL_URL + "#opensuse-zypper")],
     "rpm", lambda pkg: pkg[2]),
    ([("apt", INSTALL_URL + "#debian-and-ubuntu-apt")],
     "deb", lambda pkg: pkg[1]),
]


# How to install, in the order the README, the release page and the Install page show it: each
# package system's commands, then Go's, then downloading a binary. One list, so the three agree.
# (icon, name, who it is for, the commands); apt, dnf and zypper have no icon of their own: their
# box lists its distributions (DISTROS), each with its icon.
PACKAGE_SYSTEMS = [
    ("homebrew", "Homebrew", "macOS, Linux", ["brew install dmartsapp/tap/shint"]),
    (None, "apt", "add the repository once, then install", [
        "sudo install -d -m 0755 /etc/apt/keyrings",
        "curl -fsSL https://pkg.dmarts.app/dmarts.gpg | sudo tee /etc/apt/keyrings/dmarts.gpg >/dev/null",
        'echo "deb [signed-by=/etc/apt/keyrings/dmarts.gpg] https://pkg.dmarts.app/apt stable main" | sudo tee /etc/apt/sources.list.d/dmarts.list',
        "sudo apt update && sudo apt install shint"]),
    (None, "dnf", "add the repository once, then install", [
        "sudo curl -fsSL -o /etc/yum.repos.d/dmarts.repo https://pkg.dmarts.app/rpm/dmarts.repo",
        "sudo dnf install shint"]),
    (None, "zypper", "add the repository once, then install", [
        "sudo zypper addrepo --refresh https://pkg.dmarts.app/rpm/dmarts.repo",
        "sudo zypper install shint"]),
    ("docker", "Docker", "any system with Docker; the images are linux/amd64 and linux/arm64", [
        "docker run --rm farhansabbir/shint:{tag} telnet example.com 443"]),
]


def go_version():
    """The Go release go.mod asks for (1.27.5), which `go install` needs at least."""
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "..", "..", "go.mod")) as f:
        for line in f:
            if line.startswith("go "):
                return line.split()[1]
    raise ValueError("go.mod names no go release")


INSTALLER_URL = "https://shint.dmarts.app/install.sh"


def commands(name, base="%s/releases/latest/download/" % REPO_URL, tag=None):
    """One box's commands, (language, lines), by name: "installer", a package system's (apt),
    "go", "binary" or "binary-windows" - for the Install page, which writes its own words around
    each."""
    if name == "installer":
        return "bash", ["curl -fsSL %s | sh" % INSTALLER_URL]
    for _, system, _, lines in PACKAGE_SYSTEMS:
        if system.lower() == name:
            return "bash", [line.format(tag=tag or "latest") for line in lines]
    if name == "go":
        return "bash", ["go install github.com/dmartsapp/shint/v4@%s" % (tag or "latest")]
    if name == "binary":
        return "bash", ["curl -fLo shint %sshint.linux.amd64" % base, "chmod +x shint && ./shint --version"]
    if name == "binary-windows":
        return "powershell", ["curl.exe -fLo shint.exe %sshint.windows.amd64.exe" % base, r".\shint.exe --version"]
    raise ValueError("no install commands named %r" % name)


def install_boxes(base, icon_file, tag=None, packages=True):
    """The install section after the table, as markdown: a titled box of commands per package
    system, Go's, then downloading a binary from base. icon_file turns an icon's name (docker)
    into where the page finds it. tag pins Docker and Go to a release (v4.6.0); without it they
    take the latest. packages=False leaves out the package systems, for an rc: they get a
    release when it is published."""
    out = []

    def box(icon, title, who, lang, lines):
        out.extend(["%s**%s** - %s" % ((img(icon_file(icon)) + " ") if icon else "", title, who), ""])
        if title in DISTROS:
            out.extend([distro_lines(title, icon_file, ", "), ""])
        out.extend(["```%s" % lang] + lines + ["```", ""])

    if packages:
        box(None, "One command", "macOS and Linux: it picks the best way below for the machine, and puts shint on PATH "
            "([what it does](%s#one-command))" % INSTALL_URL, *commands("installer"))
        for icon, name, who, _ in PACKAGE_SYSTEMS:
            box(icon, name, who, *commands(name.lower(), base, tag))
    else:
        out.extend(["Homebrew, apt, dnf, zypper and Docker get this version when it is published.", ""])
    box("go", "Go", "anywhere Go %s or later runs" % go_version(), *commands("go", base, tag))
    box(None, "Download a binary", "macOS, Linux, the BSDs, Solaris, illumos, AIX: put your system's file from the table in the URL",
        *commands("binary", base, tag))
    box(None, "Download a binary", "Windows 10 and later, in PowerShell", *commands("binary-windows", base, tag))
    return out


def html_table(base, icon_file, version=None, marks=False):
    """System | Binary | Package, as HTML: binaries under base; with version, each package file too.
    marks adds what the Install page's downloads.js reads to mark the reader's system: data-os on
    each system's row (Linux's first), data-arch and data-label on its binaries' links."""
    def icon(name):
        return img(icon_file(name))

    def binaries(arches, first=True):
        tag = (lambda goarch, label: ' data-arch="%s" data-label="%s"' % (goarch, label)) if marks and first else (lambda *_: "")
        return " · ".join('<a href="%s%s"%s>%s</a>' % (base, name, tag(goarch, label), goarch) for _, goarch, label, name in arches)

    def tr(goos):
        return '<tr data-os="%s">' % goos if marks else "<tr>"

    out = ['<table class="downloads-table">' if marks else "<table>",
           "<tr><th colspan=\"2\">System</th><th>Binary</th><th>Package</th></tr>"]
    for system, arches in systems():
        goos = arches[0][0]
        if goos != "linux":
            pkgs = " · ".join('%s <a href="%s">%s</a>' % (icon(key), url, name) for key, name, url in OTHER_PACKAGES.get(goos, [])) or "-"
            out.append('%s<td colspan="2">%s %s</td><td>%s</td><td>%s</td></tr>'
                       % (tr(goos), icon(ICONS[goos]), system, binaries(arches), pkgs))
            continue
        rows = [("%s&nbsp;Any&nbsp;distribution" % icon("linux"), "-")]
        for managers, kind, arch_of in LINUX_FAMILIES:
            pkgs = " · ".join('<a href="%s">%s</a>' % (url, m) for m, url in managers)
            if version:
                name_of = deb_name if kind == "deb" else rpm_name
                files = " · ".join('<a href="%s%s">%s</a>' % (base, name_of(version, arch_of(p)), arch_of(p)) for p in PACKAGES)
            who = "<br>".join(distro_lines(m, icon_file) for m, _ in managers)
            rows.append((who, ("%s (<code>.%s</code>: %s)" % (pkgs, kind, files)) if version else "%s (<code>.%s</code>)" % (pkgs, kind)))
        for n, (who, pkg) in enumerate(rows):
            head = '<td rowspan="%d">%s %s</td>' % (len(rows), icon("linux"), system) if n == 0 else ""
            out.append("%s%s<td>%s</td><td>%s</td><td>%s</td></tr>" % (tr("linux") if n == 0 else "<tr>", head, who, binaries(arches, n == 0), pkg))
    return out + ["</table>", ""]


def readme(repo_url=REPO_URL):
    """The README's download table and install commands: the latest release's files."""
    base = "%s/releases/latest/download/" % repo_url
    local = lambda name: "%s/%s.svg" % (ICON_DIR, name)  # noqa: E731
    return "\n".join(html_table(base, local) + install_boxes(base, local)).rstrip("\n") + "\n"


def markdown(tag, version, repo_url=REPO_URL):
    """The release page's Downloads section, linking the files of the release named tag: the
    table, the install commands (an rc's only Go's and the binaries': the package systems get a
    release when it is published) and the four files with the rest."""
    base = "%s/releases/download/%s/" % (repo_url, tag)
    remote = lambda name: tree_url(repo_url, ICON_REF, "%s/%s.svg" % (ICON_DIR, name))  # noqa: E731
    final = tag == "v" + version
    extras = ["- [`%s`](%s%s) - %s." % (name, base, name, what) for name, what in EXTRAS]
    return "\n".join(
        ["### Downloads", "",
         "Each binary is one file, with nothing else to install, and every file has its SHA-256 beside it "
         "(`<file>.sha256`). Then the commands for each way in; more on [Install](%s)." % INSTALL_URL, ""] +
        html_table(base, remote, version) + install_boxes(base, remote, tag, packages=final) +
        ["Everything else is in four files:", ""] + extras) + "\n"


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
