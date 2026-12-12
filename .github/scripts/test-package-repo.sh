#!/usr/bin/env bash
# Tests for package-repo.sh:  bash .github/scripts/test-package-repo.sh
# A local bare repository stands in for dmartsapp/packages, and packages built
# by linux-packages.sh from stand-in binaries for a release's. Without secrets
# it runs anywhere; the rest needs dpkg-deb, rpmbuild, rpmsign, apt-ftparchive,
# createrepo_c and gpg (CI installs them and fails without them; a Mac has none of
# them, and says the rest was skipped), with a throw-away key made here.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
script="$here/package-repo.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
check() { if [ "$2" = 0 ]; then echo "PASS  $1"; else echo "FAIL  $1"; failures=$((failures+1)); fi; }
# On a Mac the tools are missing and the rest is skipped; in CI a missing tool
# is a failure, so a runner image without one cannot pass by skipping (#126).
skip() { if [ -n "${GITHUB_ACTIONS:-}" ]; then check "$1 - CI must have the tools" 1; else echo "SKIP  $1"; fi; }
if command -v sha256sum >/dev/null 2>&1; then hasher=(sha256sum); else hasher=(shasum -a 256); fi

git init -q --bare -b main "$tmp/repo.git"
git clone -q "$tmp/repo.git" "$tmp/seed" 2>/dev/null
( cd "$tmp/seed" && echo pkg.dmarts.app > CNAME && echo "# README" > README.md && git add -A &&
  git -c user.name=t -c user.email=t@example.com commit -qm seed && git push -q origin HEAD:main )
commits() { git --git-dir="$tmp/repo.git" rev-list --count main; }
files() { git --git-dir="$tmp/repo.git" ls-tree -r --name-only main; }
show() { git --git-dir="$tmp/repo.git" show "main:$1"; }

run() {  # run TAG PACKAGES [env...]
  local tag="$1" pkgs="$2"; shift 2
  env TAG="$tag" REPO_URL="$tmp/repo.git" KNOWN_HOSTS=/dev/null SITE_URL=http://pkg.test \
    GITHUB_STEP_SUMMARY="$tmp/summary" GITHUB_OUTPUT="$tmp/output" "$@" bash "$script" "$pkgs" > "$tmp/log" 2>&1
}

# ---- without the secrets
mkdir -p "$tmp/none"
run v4.5.0 "$tmp/none" REPO_KEY= GPG_KEY=key
check "no deploy key: succeeds"                  "$?"
check "and says which secret is missing"         "$(grep -q 'no PACKAGES_DEPLOY_KEY secret' "$tmp/log"; echo $?)"
run v4.5.0 "$tmp/none" REPO_KEY=key GPG_KEY=
check "no signing key: succeeds, says so"        "$([ $? -eq 0 ] && grep -q 'no PACKAGES_GPG_KEY secret' "$tmp/log"; echo $?)"
check "the repository is left alone"             "$([ "$(commits)" = 1 ]; echo $?)"
run v4.5.0 "$tmp/none" REPO_KEY=key GPG_KEY=key
check "no packages for the version: refuses"     "$([ $? -eq 1 ] && grep -q 'no shint 4.5.0 packages' "$tmp/log"; echo $?)"
env -u TAG REPO_KEY=key GPG_KEY=key bash "$script" "$tmp/none" >/dev/null 2>&1
check "no TAG: refuses"                          "$([ $? -ne 0 ]; echo $?)"

missing=""
for t in dpkg-deb rpmbuild rpmsign apt-ftparchive createrepo_c gpg; do command -v "$t" >/dev/null 2>&1 || missing="$missing $t"; done
if [ -n "$missing" ]; then
  skip "publishing: no$missing here"
else
  # Stand-in release binaries, and a throw-away key.
  mkdir -p "$tmp/bins"
  for a in amd64 arm64 arm ppc64le; do
    printf '#!/bin/sh\n[ "$1" = completion ] && echo "# $2"\necho shint\n' > "$tmp/bins/shint.linux.$a"
    chmod +x "$tmp/bins/shint.linux.$a"
    ( cd "$tmp/bins" && "${hasher[@]}" "shint.linux.$a" > "shint.linux.$a.sha256" )
  done
  export GNUPGHOME="$tmp/gnupg"; ( umask 077; mkdir -p "$GNUPGHOME" )
  gpg --batch --quiet --passphrase '' --quick-gen-key "shint packages test" rsa2048 sign never 2>/dev/null
  key="$(gpg --batch --armor --export-secret-keys)"
  fpr="$(gpg --batch --with-colons --list-keys | awk -F: '/^fpr:/ {print $10; exit}')"
  unset GNUPGHOME
  build() { TAG="v$1" GPG_KEY="$key" GITHUB_STEP_SUMMARY=/dev/null bash "$here/linux-packages.sh" "$tmp/bins" "$tmp/p$1" >/dev/null 2>&1; }
  publish() { run "v$1" "$tmp/p$1" REPO_KEY=key GPG_KEY="$key" KEEP="${2:-5}"; }
  verify() {  # verify FILE [SIGNATURE]: signed by the test key, checked against its public key alone
    local d; d="$(mktemp -d)"; GNUPGHOME="$d" gpg --batch --quiet --import <(show dmarts.asc) 2>/dev/null
    show "$1" > "$d/f"; if [ -n "${2:-}" ]; then show "$2" > "$d/s"; GNUPGHOME="$d" gpg --batch --verify "$d/s" "$d/f" 2>/dev/null
    else GNUPGHOME="$d" gpg --batch --verify "$d/f" 2>/dev/null; fi; local rc=$?; rm -rf "$d"; return $rc
  }

  build 4.5.0 && publish 4.5.0
  check "publishes"                              "$?"
  check "the apt packages, per architecture"     "$(for a in amd64 arm64 armhf ppc64el; do files | grep -qx "apt/pool/main/s/shint/shint_4.5.0_$a.deb" || exit 1; show "apt/dists/stable/main/binary-$a/Packages" | grep -qx "Architecture: $a" || exit 1; done; echo $?)"
  check "apt: Packages points into the pool"     "$(show apt/dists/stable/main/binary-amd64/Packages | grep -qx 'Filename: pool/main/s/shint/shint_4.5.0_amd64.deb'; echo $?)"
  check "apt: Release names the suite"           "$(show apt/dists/stable/Release | grep -qx 'Suite: stable' && show apt/dists/stable/Release | grep -qx 'Architectures: amd64 arm64 armhf ppc64el'; echo $?)"
  check "apt: InRelease signed by the key"       "$(verify apt/dists/stable/InRelease; echo $?)"
  check "apt: Release.gpg signs Release"         "$(verify apt/dists/stable/Release apt/dists/stable/Release.gpg; echo $?)"
  check "dnf: the packages and repodata"         "$(files | grep -qx rpm/packages/shint-4.5.0-1.x86_64.rpm && files | grep -qx rpm/repodata/repomd.xml; echo $?)"
  check "dnf: repomd.xml signed by the key"      "$(verify rpm/repodata/repomd.xml rpm/repodata/repomd.xml.asc; echo $?)"
  check "dnf: dmarts.repo checks signatures"     "$(show rpm/dmarts.repo | grep -qx 'baseurl=http://pkg.test/rpm' && show rpm/dmarts.repo | grep -qx 'gpgcheck=1' && show rpm/dmarts.repo | grep -qx 'repo_gpgcheck=1'; echo $?)"
  check "the public key, binary and armoured"    "$(files | grep -qx dmarts.gpg && show dmarts.asc | grep -q 'BEGIN PGP PUBLIC KEY BLOCK' && ! show dmarts.asc | grep -q PRIVATE; echo $?)"
  check "the page names the key and version"     "$(show index.html | grep -q "$(printf '%s' "$fpr" | cut -c1-4) " && show index.html | grep -q '>shint 4.5.0<'; echo $?)"
  check "the repository's own files stay"        "$(files | grep -qx CNAME && files | grep -qx README.md; echo $?)"
  check "one commit, no history"                 "$([ "$(commits)" = 1 ] && git --git-dir="$tmp/repo.git" log -1 --format=%s main | grep -qx 'shint 4.5.0'; echo $?)"
  check "hands on what it published"             "$(grep -qx 'repo=shint 4.5.0' "$tmp/output"; echo $?)"

  for v in 4.5.1 4.10.0 4.6.0; do build "$v"; publish "$v" 3; done
  check "keeps the newest KEEP versions"         "$([ "$(files | sed -n 's#^apt/pool/main/s/shint/shint_\(.*\)_amd64.deb#\1#p' | sort | tr '\n' ' ')" = "4.10.0 4.5.1 4.6.0 " ]; echo $?)"
  check "for dnf too"                            "$([ "$(files | grep -c '^rpm/packages/.*\.rpm$')" = 12 ] && ! files | grep -q 'shint-4.5.0-'; echo $?)"
  check "named for the newest; still one commit" "$([ "$(commits)" = 1 ] && git --git-dir="$tmp/repo.git" log -1 --format=%s main | grep -qx 'shint 4.10.0'; echo $?)"
  publish 4.5.0 3
  check "an old release re-run: not kept"        "$(! files | grep -q 'shint_4.5.0_'; echo $?)"
fi

if [ "$failures" -eq 0 ]; then echo "package-repo: all passed"; else echo "package-repo: $failures FAILED"; exit 1; fi
