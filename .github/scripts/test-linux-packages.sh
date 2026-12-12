#!/usr/bin/env bash
# Tests for linux-packages.sh:  bash .github/scripts/test-linux-packages.sh
# Stand-in binaries (shell scripts that write completions) take the release's
# place. The checks of the input run anywhere; building needs dpkg-deb and
# rpmbuild (CI installs rpm and fails without it; a Mac has neither, and says the build was skipped),
# and signing needs gpg and rpmsign too, with a throw-away key made here.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
script="$here/linux-packages.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
check() { if [ "$2" = 0 ]; then echo "PASS  $1"; else echo "FAIL  $1"; failures=$((failures+1)); fi; }
# On a Mac the tools are missing and the rest is skipped; in CI a missing tool
# is a failure, so a runner image without one cannot pass by skipping (#126).
skip() { if [ -n "${GITHUB_ACTIONS:-}" ]; then check "$1 - CI must have the tools" 1; else echo "SKIP  $1"; fi; }
if command -v sha256sum >/dev/null 2>&1; then hasher=(sha256sum); else hasher=(shasum -a 256); fi

# A release's four Linux binaries and their .sha256 files.
mkdir -p "$tmp/bins"
for a in amd64 arm64 arm ppc64le; do
  cat > "$tmp/bins/shint.linux.$a" <<STUB
#!/bin/sh
[ "\$1" = completion ] && { echo "# \$2 completion for shint ($a)"; exit 0; }
echo "shint $a"
STUB
  chmod +x "$tmp/bins/shint.linux.$a"
  ( cd "$tmp/bins" && "${hasher[@]}" "shint.linux.$a" > "shint.linux.$a.sha256" )
done

run() {  # run TAG OUT [env...]
  local tag="$1" out="$2"; shift 2
  env TAG="$tag" GITHUB_STEP_SUMMARY="$tmp/summary" "$@" bash "$script" "$tmp/bins" "$out" > "$tmp/log" 2>&1
}

# ---- the input
env -u TAG bash "$script" "$tmp/bins" "$tmp/x" >/dev/null 2>&1
check "no TAG: refuses"                          "$([ $? -ne 0 ]; echo $?)"
run v4.5 "$tmp/x"
check "a TAG that is not vX.Y.Z: refuses"        "$([ $? -eq 2 ] && grep -q 'not vX.Y.Z' "$tmp/log"; echo $?)"
mv "$tmp/bins/shint.linux.ppc64le" "$tmp/ppc"
run v4.5.0 "$tmp/x"
check "a binary missing: refuses, naming it"     "$([ $? -eq 1 ] && grep -q 'no shint.linux.ppc64le' "$tmp/log"; echo $?)"
mv "$tmp/ppc" "$tmp/bins/shint.linux.ppc64le"
cp "$tmp/bins/shint.linux.arm" "$tmp/arm.good"
echo "tampered" >> "$tmp/bins/shint.linux.arm"
run v4.5.0 "$tmp/x"
check "a binary unlike its .sha256: refuses"     "$([ $? -eq 1 ] && grep -q 'shint.linux.arm does not match' "$tmp/log"; echo $?)"
check "and builds nothing"                       "$([ ! -e "$tmp/x" ] || [ -z "$(ls -A "$tmp/x")" ]; echo $?)"
mv "$tmp/arm.good" "$tmp/bins/shint.linux.arm"

# ---- the build
if ! command -v dpkg-deb >/dev/null 2>&1 || ! command -v rpmbuild >/dev/null 2>&1; then
  skip "building the packages: no dpkg-deb or rpmbuild here"
else
  run v4.5.0 "$tmp/out"
  check "builds"                                 "$?"
  want="shint-4.5.0-1.aarch64.rpm shint-4.5.0-1.armv7hl.rpm shint-4.5.0-1.ppc64le.rpm shint-4.5.0-1.x86_64.rpm shint_4.5.0_amd64.deb shint_4.5.0_arm64.deb shint_4.5.0_armhf.deb shint_4.5.0_ppc64el.deb"
  got="$(cd "$tmp/out" && ls *.deb *.rpm | sort | tr '\n' ' ' | sed 's/ $//')"
  check "a .deb and an .rpm per architecture"    "$([ "$got" = "$want" ]; echo $?)"
  check "each with a .sha256 that checks"        "$(cd "$tmp/out" && for f in $want; do "${hasher[@]}" -c "$f.sha256" >/dev/null || exit 1; done; echo $?)"
  deb="$tmp/out/shint_4.5.0_armhf.deb"
  check ".deb: name, version, architecture"      "$([ "$(dpkg-deb -f "$deb" Package Version Architecture | tr '\n' ' ')" = "Package: shint Version: 4.5.0 Architecture: armhf " ]; echo $?)"
  mkdir -p "$tmp/deb" && dpkg-deb -x "$deb" "$tmp/deb"
  check ".deb: the arm binary, as it was"        "$(cmp -s "$tmp/deb/usr/bin/shint" "$tmp/bins/shint.linux.arm" && [ -x "$tmp/deb/usr/bin/shint" ]; echo $?)"
  check ".deb: the completions and the licence"  "$(grep -q 'zsh completion' "$tmp/deb/usr/share/zsh/vendor-completions/_shint" &&
    grep -q 'bash completion' "$tmp/deb/usr/share/bash-completion/completions/shint" &&
    grep -q 'fish completion' "$tmp/deb/usr/share/fish/vendor_completions.d/shint.fish" &&
    grep -q 'MIT License' "$tmp/deb/usr/share/doc/shint/copyright"; echo $?)"
  check ".deb: owned by root"                    "$([ "$(dpkg-deb -c "$deb" | awk '{print $2}' | sort -u)" = root/root ]; echo $?)"
  rpm="$tmp/out/shint-4.5.0-1.aarch64.rpm"
  check ".rpm: name, version, architecture"      "$([ "$(rpm -qp --qf '%{NAME} %{VERSION} %{RELEASE} %{ARCH}' "$rpm" 2>/dev/null)" = "shint 4.5.0 1 aarch64" ]; echo $?)"
  check ".rpm: the files"                        "$([ "$(rpm -qpl "$rpm" 2>/dev/null | tr '\n' ' ')" = "/usr/bin/shint /usr/share/bash-completion/completions/shint /usr/share/fish/vendor_completions.d/shint.fish /usr/share/licenses/shint/LICENSE /usr/share/zsh/site-functions/_shint " ]; echo $?)"
  check ".rpm: needs nothing"                    "$(! rpm -qpR "$rpm" 2>/dev/null | grep -qv '^rpmlib('; echo $?)"
  check "no key: unsigned, and says so"          "$(grep -q 'no PACKAGES_GPG_KEY' "$tmp/log" && rpm -qp --qf '%{RSAHEADER:pgpsig}' "$rpm" 2>/dev/null | grep -q '(none)'; echo $?)"

  if command -v gpg >/dev/null 2>&1 && command -v rpmsign >/dev/null 2>&1; then
    export GNUPGHOME="$tmp/gnupg"; ( umask 077; mkdir -p "$GNUPGHOME" )
    gpg --batch --quiet --passphrase '' --quick-gen-key "shint packages test" rsa2048 sign never 2>/dev/null
    key="$(gpg --batch --armor --export-secret-keys)"
    gpg --batch --armor --export > "$tmp/pub.asc"
    unset GNUPGHOME
    run v4.5.0 "$tmp/signed" GPG_KEY="$key"
    check "with a key: builds"                   "$?"
    check "and signs every .rpm (RSA/SHA256)"    "$(for f in "$tmp"/signed/*.rpm; do rpm -qp --qf '%{RSAHEADER:pgpsig}\n' "$f" 2>/dev/null | grep -q '^RSA/SHA256' || exit 1; done; echo $?)"
    mkdir -p "$tmp/rpmdb"
    rpm --dbpath "$tmp/rpmdb" --import "$tmp/pub.asc" 2>/dev/null
    check "signatures that check"                "$(rpm --dbpath "$tmp/rpmdb" -K "$tmp/signed/shint-4.5.0-1.x86_64.rpm" 2>/dev/null | grep -qi 'signatures OK\|pgp.*OK\|digests signatures OK'; echo $?)"
    check "and says by which key"                "$(grep -q 'signed by' "$tmp/log"; echo $?)"
  else
    skip "signing: no gpg or rpmsign here"
  fi
fi

if [ "$failures" -eq 0 ]; then echo "linux-packages: all passed"; else echo "linux-packages: $failures FAILED"; exit 1; fi
