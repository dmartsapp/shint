#!/usr/bin/env bash
# make build: the toy for every "platform", an SBOM for each, a .deb where dpkg-deb exists,
# and SHA256SUMS over all of them. VERSION comes from the rc tag in CI, else the VERSION file.
set -euo pipefail
v="${VERSION:-$(cat VERSION)}"
rm -rf dist && mkdir -p dist
for p in linux darwin windows; do
  sed "s/@VERSION@/$v/; s/@PLATFORM@/$p/" toy.sh > "dist/toy-$p"; chmod +x "dist/toy-$p"
  # CycloneDX needs bomFormat, specVersion, serialNumber and version (actions/attest checks all four);
  # the serial number comes from the name and version, so a rebuild is byte for byte the same.
  u=$(printf 'toy-%s %s' "$p" "$v" | { if command -v sha256sum >/dev/null; then sha256sum; else shasum -a 256; fi; } | cut -c1-32 | sed -E 's/(.{8})(.{4})(.{4})(.{4})(.{12})/\1-\2-\3-\4-\5/')
  printf '{"bomFormat":"CycloneDX","specVersion":"1.5","serialNumber":"urn:uuid:%s","version":1,"metadata":{"component":{"type":"application","name":"toy-%s","version":"%s"}},"components":[]}\n' "$u" "$p" "$v" > "dist/toy-$p.cdx.json"
done
if command -v dpkg-deb >/dev/null; then
  d=$(mktemp -d); mkdir -p "$d/DEBIAN" "$d/usr/bin"; cp dist/toy-linux "$d/usr/bin/toy"
  printf 'Package: toy\nVersion: %s\nArchitecture: all\nMaintainer: rehearsal <noreply@example.invalid>\nDescription: shint release-flow rehearsal\n' "$v" > "$d/DEBIAN/control"
  dpkg-deb --build --root-owner-group "$d" "dist/toy_${v}_all.deb" >/dev/null
fi
(cd dist && if command -v sha256sum >/dev/null; then sha256sum -- *; else shasum -a 256 -- *; fi > ../SHA256SUMS.tmp) && mv SHA256SUMS.tmp dist/SHA256SUMS
ls dist
