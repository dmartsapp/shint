#!/usr/bin/env bash
# Puts a release's .deb and .rpm packages in the apt and dnf repository at
# https://pkg.dmarts.app (github.com/dmartsapp/packages, served by GitHub
# Pages) - the release workflow's linux-packages job, after linux-packages.sh:
#
#   TAG=v4.5.0 bash .github/scripts/package-repo.sh <packages>
#
#   <packages>  linux-packages.sh's output: shint_X.Y.Z_<arch>.deb and
#               shint-X.Y.Z-1.<arch>.rpm (signed)
#   REPO_KEY    a deploy key that may write to dmartsapp/packages, and to
#               nothing else (secret PACKAGES_DEPLOY_KEY)
#   GPG_KEY     the repository's signing key, armoured (secret PACKAGES_GPG_KEY)
#   GH_TOKEN    for GitHub's SSH host keys (`gh api meta`)
#
# Without REPO_KEY or GPG_KEY - a fork - the repository is left as it is, and
# the job says so and succeeds.
#
# The repository keeps the newest KEEP versions (5), whichever release is run:
# re-running an old release adds it back only if it is among them. apt and dnf
# install the highest version, so an old release never downgrades anyone. The
# site is pushed as a single commit with no history, so the repository does
# not grow with every release past GitHub Pages' 1 GB limit.
#
#   apt: /apt, suite "stable", component "main" - dists/stable/InRelease and
#        Release.gpg signed; the packages in pool/main/s/shint/
#   dnf: /rpm - repodata/repomd.xml.asc signed; the packages in rpm/packages/;
#        /rpm/dmarts.repo is the file users put in /etc/yum.repos.d/
#   the public key: /dmarts.gpg (binary, for apt) and /dmarts.asc (armoured)
#
# For the tests: REPO_URL replaces the repository's address, KNOWN_HOSTS
# GitHub's host keys (otherwise read from GitHub's API, never trusted on first
# use), SITE_URL the site's address in the files it writes.
set -euo pipefail

pkgs="${1:?usage: package-repo.sh <packages>}"
: "${TAG:?TAG is the release, vX.Y.Z}"
version="${TAG#v}"
repo_url="${REPO_URL:-git@github.com:dmartsapp/packages.git}"
site="${SITE_URL:-https://pkg.dmarts.app}"
keep="${KEEP:-5}"
summary="${GITHUB_STEP_SUMMARY:-/dev/null}"
output="${GITHUB_OUTPUT:-/dev/null}"
DEB_ARCHES="amd64 arm64 armhf ppc64el"

if [ -z "${REPO_KEY:-}" ] || [ -z "${GPG_KEY:-}" ]; then
  missing=""
  if [ -z "${REPO_KEY:-}" ]; then missing="PACKAGES_DEPLOY_KEY"; fi
  if [ -z "${GPG_KEY:-}" ]; then missing="${missing:+$missing or }PACKAGES_GPG_KEY"; fi
  echo "::notice title=Package repository left as it is::no $missing secret (a fork?)"
  echo "No $missing secret: the package repository was left as it is." >> "$summary"
  exit 0
fi
ls "$pkgs"/shint_"$version"_*.deb "$pkgs"/shint-"$version"-1.*.rpm >/dev/null 2>&1 ||
  { echo "package-repo.sh: no shint $version packages in $pkgs" >&2; exit 1; }
for tool in apt-ftparchive createrepo_c gpg git; do
  command -v "$tool" >/dev/null 2>&1 || { echo "package-repo.sh: $tool is missing (apt-get install apt-utils createrepo-c gnupg git)" >&2; exit 2; }
done

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
pkgs="$(cd "$pkgs" && pwd)"

# The signing key.
export GNUPGHOME="$work/gnupg"
( umask 077; mkdir -p "$GNUPGHOME" )
printf '%s\n' "$GPG_KEY" | gpg --batch --quiet --import 2>/dev/null
fpr="$(gpg --batch --with-colons --list-secret-keys | awk -F: '/^fpr:/ {print $10; exit}')"
[ -n "$fpr" ] || { echo "package-repo.sh: GPG_KEY holds no secret key" >&2; exit 1; }
sign() { gpg --batch --yes --quiet --pinentry-mode loopback --passphrase '' --local-user "$fpr" --digest-algo SHA256 "$@"; }

# The repository, over SSH with the deploy key only.
( umask 077; printf '%s\n' "$REPO_KEY" > "$work/key" )
if [ -n "${KNOWN_HOSTS:-}" ]; then
  cp "$KNOWN_HOSTS" "$work/known_hosts"
else
  gh api meta --jq '.ssh_keys[] | "github.com " + .' > "$work/known_hosts"
fi
export GIT_SSH_COMMAND="ssh -i $work/key -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$work/known_hosts"
git clone -q --depth 1 "$repo_url" "$work/site"
cd "$work/site"

pool=apt/pool/main/s/shint
mkdir -p "$pool" rpm/packages
cp "$pkgs"/shint_"$version"_*.deb "$pool/"
cp "$pkgs"/shint-"$version"-1.*.rpm rpm/packages/

# The newest $keep versions stay.
versions() {
  { ls "$pool" rpm/packages 2>/dev/null || true; } |
    sed -n -e 's/^shint_\([0-9][0-9.]*\)_.*\.deb$/\1/p' -e 's/^shint-\([0-9][0-9.]*\)-1\..*\.rpm$/\1/p' |
    sort -u -t. -k1,1n -k2,2n -k3,3n
}
all="$(versions)"
kept="$(printf '%s\n' "$all" | tail -n "$keep")"
for v in $all; do
  if ! printf '%s\n' "$kept" | grep -qx "$v"; then
    rm -f "$pool"/shint_"$v"_*.deb rpm/packages/shint-"$v"-1.*.rpm
  fi
done
newest="$(printf '%s\n' "$kept" | tail -n 1)"

# ---- apt
rm -rf apt/dists
for a in $DEB_ARCHES; do
  d="apt/dists/stable/main/binary-$a"
  mkdir -p "$d"
  ( cd apt && apt-ftparchive --arch "$a" packages pool/main ) > "$d/Packages"
  gzip -9nkf "$d/Packages"
done
( cd apt && apt-ftparchive \
    -o APT::FTPArchive::Release::Origin=dmarts.app \
    -o APT::FTPArchive::Release::Label=dmarts.app \
    -o APT::FTPArchive::Release::Suite=stable \
    -o APT::FTPArchive::Release::Codename=stable \
    -o APT::FTPArchive::Release::Architectures="$DEB_ARCHES" \
    -o APT::FTPArchive::Release::Components=main \
    -o APT::FTPArchive::Release::Description="shint, from $site" \
    release dists/stable ) > "$work/Release"
mv "$work/Release" apt/dists/stable/Release
sign --clearsign -o apt/dists/stable/InRelease apt/dists/stable/Release
sign --armor --detach-sign -o apt/dists/stable/Release.gpg apt/dists/stable/Release

# ---- dnf
rm -rf rpm/repodata
createrepo_c --quiet --no-database --general-compress-type=gz --checksum=sha256 rpm >/dev/null
sign --armor --detach-sign -o rpm/repodata/repomd.xml.asc rpm/repodata/repomd.xml
cat > rpm/dmarts.repo <<REPO
[dmarts]
name=dmarts.app packages
baseurl=$site/rpm
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=$site/dmarts.asc
metadata_expire=6h
REPO

# ---- the key, and the page
gpg --batch --export "$fpr" > dmarts.gpg
gpg --batch --armor --export "$fpr" > dmarts.asc
fpr_spaced="$(printf '%s' "$fpr" | sed 's/.\{4\}/& /g; s/ $//')"
rows="$(for v in $(printf '%s\n' "$kept" | sort -t. -k1,1nr -k2,2nr -k3,3nr); do
  printf '<li><a href="https://github.com/dmartsapp/shint/releases/tag/v%s">shint %s</a></li>\n' "$v" "$v"
done)"
cat > index.html <<HTML
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>dmarts.app packages</title>
<style>body{font-family:system-ui,sans-serif;max-width:46rem;margin:3rem auto;padding:0 1rem;line-height:1.5}pre{background:#f4f4f4;padding:.8rem;overflow-x:auto}code{font-size:.95em}</style>
</head>
<body>
<h1>dmarts.app packages</h1>
<p>The apt and dnf repository for <a href="https://shint.dmarts.app">shint</a>. Add it once; <code>apt upgrade</code> and <code>dnf upgrade</code> then bring each new release.</p>
<h2>Debian, Ubuntu</h2>
<pre>sudo install -d -m 0755 /etc/apt/keyrings
curl -fsSL $site/dmarts.gpg | sudo tee /etc/apt/keyrings/dmarts.gpg &gt;/dev/null
echo "deb [signed-by=/etc/apt/keyrings/dmarts.gpg] $site/apt stable main" | sudo tee /etc/apt/sources.list.d/dmarts.list
sudo apt update &amp;&amp; sudo apt install shint</pre>
<h2>Fedora, RHEL, Rocky, Alma</h2>
<pre>sudo curl -fsSL -o /etc/yum.repos.d/dmarts.repo $site/rpm/dmarts.repo
sudo dnf install shint</pre>
<h2>The signing key</h2>
<p>The repository and every <code>.rpm</code> are signed by <a href="dmarts.asc">this key</a>, fingerprint <code>$fpr_spaced</code>.</p>
<h2>Versions here</h2>
<ul>
$rows
</ul>
<p>Older versions are on <a href="https://github.com/dmartsapp/shint/releases">shint's releases</a>. Architectures: amd64, arm64, 32-bit arm and ppc64le.</p>
</body>
</html>
HTML

# One commit, no history: the site as it is now.
git checkout -q --orphan site
git add -A
git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -q -m "shint $newest" -m "Versions: $(printf '%s\n' "$kept" | sort -t. -k1,1nr -k2,2nr -k3,3nr | tr '\n' ' ' | sed 's/ $//')" \
  -m "From ${GITHUB_SERVER_URL:-https://github.com}/${GH_REPO:-dmartsapp/shint}/releases/tag/$TAG"
git push -q --force origin HEAD:main
echo "Put shint $version in the package repository ($site; versions $(printf '%s\n' "$kept" | sort -t. -k1,1nr -k2,2nr -k3,3nr | tr '\n' ' ' | sed 's/ $//')): \`apt install shint\`, \`dnf install shint\`." | tee -a "$summary"
echo "repo=shint $newest" >> "$output"
