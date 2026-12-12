#!/usr/bin/env python3
"""Writes shint's Homebrew formula for a release.

The formula installs the release's own binaries - macOS and Linux, arm64 and
amd64 - checked against the release's .sha256 files, and adds the shell
completions. The release workflow's homebrew job runs this after the GitHub
release is published and pushes the result to the tap,
github.com/dmartsapp/homebrew-tap, as Formula/shint.rb; then

    brew install dmartsapp/tap/shint

installs it. The same by hand, for a published release:

    gh release download vX.Y.Z -p 'shint.darwin.*.sha256' -p 'shint.linux.*.sha256' -D sums
    python3 .github/scripts/homebrew-formula.py vX.Y.Z sums > Formula/shint.rb

Usage: homebrew-formula.py TAG DIR   (DIR holds shint.<os>.<arch>.sha256)
"""
import os
import re
import sys

REPO = "dmartsapp/shint"
TAG = re.compile(r"^v\d+\.\d+\.\d+$")
SUM = re.compile(r"^([0-9a-f]{64})\s+\*?(\S+)\s*$")
# Homebrew's names for the systems and processors, and the release's.
PLATFORMS = [("macos", "darwin"), ("linux", "linux")]
CPUS = [("arm", "arm64"), ("intel", "amd64")]


def read_sum(directory, name):
    """The SHA-256 of release asset `name`, from its .sha256 file."""
    path = os.path.join(directory, name + ".sha256")
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise SystemExit("homebrew-formula: %s: %s" % (path, e.strerror))
    m = SUM.match(text.strip())
    if not m or m.group(2) != name:
        raise SystemExit("homebrew-formula: %s does not hold one SHA-256 for %s" % (path, name))
    return m.group(1)


def formula(tag, directory):
    m = TAG.match(tag)
    if not m:
        raise SystemExit("homebrew-formula: %r is not a vX.Y.Z tag" % tag)
    blocks = []
    for brew_os, go_os in PLATFORMS:
        cpus = []
        for brew_cpu, go_arch in CPUS:
            name = "shint.%s.%s" % (go_os, go_arch)
            cpus.append(
                "    on_%s do\n"
                '      url "https://github.com/%s/releases/download/%s/%s"\n'
                '      sha256 "%s"\n'
                "    end" % (brew_cpu, REPO, tag, name, read_sum(directory, name)))
        blocks.append("  on_%s do\n%s\n  end" % (brew_os, "\n".join(cpus)))
    return FORMULA % {"platforms": "\n\n".join(blocks)}


FORMULA = '''\
# Written by shint's release workflow for each release
# (.github/scripts/homebrew-formula.py in dmartsapp/shint): change that, not this.
class Shint < Formula
  desc "Network checks in one command: ping, ports, web, DNS, TLS and more"
  homepage "https://shint.dmarts.app/"
  license "MIT"

%(platforms)s

  def install
    binary = Dir["shint.*"].first # the release's file, as it was downloaded
    chmod 0755, binary
    bin.install binary => "shint"
    generate_completions_from_executable(bin/"shint", "completion")
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/shint --version")
    assert_match "hosts=2", shell_output("#{bin}/shint cidr 192.0.2.0/30")
  end
end
'''


def main(argv):
    if len(argv) != 3:
        sys.stderr.write(__doc__.split("\n\n")[-1])
        return 2
    sys.stdout.write(formula(argv[1], argv[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
