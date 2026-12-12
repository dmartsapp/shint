#!/usr/bin/env bash
# Builds shint's .deb and .rpm packages from a release's Linux binaries - the
# release workflow's linux-packages job:
#
#   TAG=v4.5.0 bash .github/scripts/linux-packages.sh <binaries> <out>
#
#   <binaries>  holds shint.linux.{amd64,arm64,arm,ppc64le} and their .sha256
#               files, as the release published them
#   <out>       gets shint_X.Y.Z_<arch>.deb and shint-X.Y.Z-1.<arch>.rpm per
#               binary, each with a .sha256 file
#   GPG_KEY     optional: the repository's signing key, armoured (secret
#               PACKAGES_GPG_KEY). It signs each .rpm; without it - a fork -
#               the .rpm files are left unsigned, and the job says so.
#
# Nothing is compiled: each binary is checked against its .sha256 file, then
# packed as it is. A package installs /usr/bin/shint, the licence, and the
# bash, zsh and fish completions, which the binary for this machine writes
# (`shint completion <shell>`). It runs no scripts on install or removal.
# The tools are the distributions' own: dpkg-deb, rpmbuild and rpmsign.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bins="${1:?usage: linux-packages.sh <binaries> <out>}"
out="${2:?usage: linux-packages.sh <binaries> <out>}"
: "${TAG:?TAG is the release, vX.Y.Z}"
version="${TAG#v}"
case "$version" in
  [0-9]*.[0-9]*.[0-9]*) ;;
  *) echo "linux-packages.sh: $TAG is not vX.Y.Z" >&2; exit 2 ;;
esac
license="${LICENSE_FILE:-$here/../../LICENSE}"
summary="${GITHUB_STEP_SUMMARY:-/dev/null}"
[ -f "$license" ] || { echo "linux-packages.sh: no licence at $license" >&2; exit 2; }

# <release binary> <Debian architecture> <RPM architecture>
ARCHES="amd64 amd64 x86_64
arm64 arm64 aarch64
arm armhf armv7hl
ppc64le ppc64el ppc64le"

DESC="Network checks in one command: ping, ports, web, DNS, TLS and more"
LONG="shint checks a network from one binary: ping, TCP and UDP ports, web
requests, DNS, TLS certificates, NTP, sockets and routes, with text or JSON
output. It needs no privileges."
HOMEPAGE="https://shint.dmarts.app"
MAINTAINER="shint maintainers <https://github.com/dmartsapp/shint/issues>"

if command -v sha256sum >/dev/null 2>&1; then hasher=(sha256sum); else hasher=(shasum -a 256); fi

# Every binary is the one the release published.
while read -r rel _ _; do
  f="$bins/shint.linux.$rel"
  [ -f "$f" ] && [ -f "$f.sha256" ] || { echo "linux-packages.sh: no shint.linux.$rel and .sha256 in $bins" >&2; exit 1; }
  ( cd "$bins" && "${hasher[@]}" -c "shint.linux.$rel.sha256" >/dev/null ) ||
    { echo "linux-packages.sh: shint.linux.$rel does not match its .sha256 - not packaged" >&2; exit 1; }
done <<<"$ARCHES"
for tool in dpkg-deb rpmbuild; do
  command -v "$tool" >/dev/null 2>&1 || { echo "linux-packages.sh: $tool is missing (apt-get install dpkg-dev rpm)" >&2; exit 2; }
done

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$out"
out="$(cd "$out" && pwd)"

# The completions, from the binary that runs here.
case "$(uname -m)" in
  x86_64|amd64) host=amd64 ;;
  aarch64|arm64) host=arm64 ;;
  armv6l|armv7l) host=arm ;;
  ppc64le) host=ppc64le ;;
  *) echo "linux-packages.sh: no shint.linux binary runs on $(uname -m), for the completions" >&2; exit 2 ;;
esac
cp "$bins/shint.linux.$host" "$work/shint" && chmod 0755 "$work/shint"
mkdir -p "$work/completions"
for sh in bash zsh fish; do
  "$work/shint" completion "$sh" > "$work/completions/$sh"
  [ -s "$work/completions/$sh" ] || { echo "linux-packages.sh: shint completion $sh wrote nothing" >&2; exit 1; }
done

# Lays out a package's files under $1; $2 is the zsh completions directory,
# which Debian and Fedora name differently.
lay_out() {
  local root="$1" zsh_dir="$2" rel="$3"
  install -d "$root/usr/bin" "$root/usr/share/bash-completion/completions" "$root/$zsh_dir" "$root/usr/share/fish/vendor_completions.d"
  install -m 0755 "$bins/shint.linux.$rel" "$root/usr/bin/shint"
  install -m 0644 "$work/completions/bash" "$root/usr/share/bash-completion/completions/shint"
  install -m 0644 "$work/completions/zsh" "$root/$zsh_dir/_shint"
  install -m 0644 "$work/completions/fish" "$root/usr/share/fish/vendor_completions.d/shint.fish"
}

while read -r rel deb rpm; do
  # ---- .deb
  root="$work/deb-$deb"
  lay_out "$root" usr/share/zsh/vendor-completions "$rel"
  install -d "$root/usr/share/doc/shint" "$root/DEBIAN"
  install -m 0644 "$license" "$root/usr/share/doc/shint/copyright"
  ( cd "$root" && find usr -type f -print0 | sort -z | xargs -0 md5sum > DEBIAN/md5sums )
  size="$(du -sk "$root/usr" | cut -f1)"
  {
    echo "Package: shint"
    echo "Version: $version"
    echo "Architecture: $deb"
    echo "Maintainer: $MAINTAINER"
    echo "Installed-Size: $size"
    echo "Section: net"
    echo "Priority: optional"
    echo "Homepage: $HOMEPAGE"
    echo "Description: $DESC"
    printf '%s\n' "$LONG" | sed 's/^/ /'
  } > "$root/DEBIAN/control"
  chmod 0644 "$root/DEBIAN/control" "$root/DEBIAN/md5sums"
  # xz, not the zstd Ubuntu's dpkg uses by default, so older dpkg reads it too.
  dpkg-deb --root-owner-group -Zxz --build "$root" "$out/shint_${version}_${deb}.deb" >/dev/null

  # ---- .rpm
  top="$work/rpm-$rpm"
  mkdir -p "$top/SOURCES" "$top/SPECS"
  cp "$bins/shint.linux.$rel" "$top/SOURCES/shint"
  cp "$license" "$top/SOURCES/LICENSE"
  cp "$work/completions/bash" "$top/SOURCES/shint.bash"
  cp "$work/completions/zsh" "$top/SOURCES/_shint"
  cp "$work/completions/fish" "$top/SOURCES/shint.fish"
  cat > "$top/SPECS/shint.spec" <<SPEC
# A release binary, packed as it is: no build, no stripping, no debug package.
%global debug_package %{nil}
%global __os_install_post %{nil}
%global _build_id_links none
# xz and SHA-256, which every rpm still in support reads.
%global _binary_payload w9.xzdio
%global _binary_filedigest_algorithm 8

Name:      shint
Version:   $version
Release:   1
Summary:   $DESC
License:   MIT
URL:       $HOMEPAGE
AutoReqProv: no

%description
$LONG

%install
install -D -m 0755 %{_sourcedir}/shint %{buildroot}/usr/bin/shint
install -D -m 0644 %{_sourcedir}/shint.bash %{buildroot}/usr/share/bash-completion/completions/shint
install -D -m 0644 %{_sourcedir}/_shint %{buildroot}/usr/share/zsh/site-functions/_shint
install -D -m 0644 %{_sourcedir}/shint.fish %{buildroot}/usr/share/fish/vendor_completions.d/shint.fish
install -D -m 0644 %{_sourcedir}/LICENSE %{buildroot}/usr/share/licenses/shint/LICENSE

%files
/usr/bin/shint
/usr/share/bash-completion/completions/shint
/usr/share/zsh/site-functions/_shint
/usr/share/fish/vendor_completions.d/shint.fish
%license /usr/share/licenses/shint/LICENSE
SPEC
  # _rpmformat 4: rpm 6 (ubuntu-26.04) builds v6 packages by default and signs those only in
  # rpm 6's own way, which the rpm of RHEL, Rocky and Alma 8 and 9 does not read - to them the
  # package would be unsigned and dnf (gpgcheck=1) would refuse it. Older rpm ignores it.
  rpmbuild --quiet -bb --target "$rpm" --define "_topdir $top" --define "_rpmformat 4" "$top/SPECS/shint.spec" >/dev/null
  cp "$top/RPMS/$rpm/shint-$version-1.$rpm.rpm" "$out/"
done <<<"$ARCHES"

# Signs the .rpm files with the repository's key.
signed=no
if [ -n "${GPG_KEY:-}" ]; then
  command -v rpmsign >/dev/null 2>&1 && command -v gpg >/dev/null 2>&1 ||
    { echo "linux-packages.sh: rpmsign and gpg are needed to sign" >&2; exit 2; }
  export GNUPGHOME="$work/gnupg"
  ( umask 077; mkdir -p "$GNUPGHOME" )
  # gpg's options go in its own gpg.conf, not in a replacement for rpm's signing command:
  # that command's form changed between rpm versions (ubuntu-26.04's rpm no longer passes
  # "gpg" as the program's name), and rpm's own one is right for whichever is installed.
  printf 'batch\nno-tty\npinentry-mode loopback\ndigest-algo SHA256\n' > "$GNUPGHOME/gpg.conf"
  printf '%s\n' "$GPG_KEY" | gpg --quiet --import 2>/dev/null
  fpr="$(gpg --with-colons --list-secret-keys | awk -F: '/^fpr:/ {print $10; exit}')"
  [ -n "$fpr" ] || { echo "linux-packages.sh: GPG_KEY holds no secret key" >&2; exit 1; }
  GPG_TTY=/dev/null rpmsign --define "__gpg $(command -v gpg)" --define "_gpg_name $fpr" --define "_gpg_path $GNUPGHOME" \
    --define "_gpg_digest_algo sha256" --addsign "$out"/shint-"$version"-1.*.rpm >/dev/null
  signed=yes
fi

cd "$out"
for f in shint_"$version"_*.deb shint-"$version"-1.*.rpm; do
  "${hasher[@]}" "$f" > "$f.sha256"
done

n="$(ls shint_"$version"_*.deb shint-"$version"-1.*.rpm | wc -l | tr -d ' ')"
if [ "$signed" = yes ]; then
  echo "Built $n packages for shint $version (the .rpm files signed by ${fpr: -16})." | tee -a "$summary"
else
  echo "::notice title=Packages not signed::no PACKAGES_GPG_KEY secret (a fork?): the .rpm files are unsigned"
  echo "Built $n packages for shint $version; no PACKAGES_GPG_KEY secret, so the .rpm files are unsigned." | tee -a "$summary"
fi
