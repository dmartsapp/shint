#!/usr/bin/env bash
# The release images hold the release's own Linux binaries (#131). Two steps,
# one each side of the image build:
#
#   bash .github/scripts/image-binaries.sh prepare <artifacts> <context>
#   bash .github/scripts/image-binaries.sh check <image> <digest> <artifacts>
#
# <artifacts> is where the binaries job's binary-for-linux-amd64 and
# binary-for-linux-arm64 artifacts were downloaded to (merged): it holds
# shint.linux.amd64 and shint.linux.arm64, each with its .sha256.
#
# prepare checks each binary against its .sha256 and copies the two binaries -
# and nothing else - into <context>, the build context of the Dockerfile's
# release stage. A binary that is missing or does not match is an error, so no
# image is built from a file that is not the published one.
#
# check runs after the push. For each platform it takes /shint out of the image
# that was pushed and compares it with the published checksum: the image holds
# the same bytes as the release's shint.linux.<arch>, or the step fails. <digest>
# is the index digest; each platform's image is pulled by its own manifest
# digest, read from the index, because Docker's classic image store cannot hold
# two platforms under one index digest ("cannot overwrite digest"). Nothing in
# the image is run, so the arm64 image needs no emulation.
set -euo pipefail

ARCHES=(amd64 arm64)

usage() {
  echo "usage: image-binaries.sh prepare <artifacts> <context>" >&2
  echo "       image-binaries.sh check <image> <digest> <artifacts>" >&2
  exit 2
}

if command -v sha256sum >/dev/null 2>&1; then
  hasher=(sha256sum)
else
  hasher=(shasum -a 256)
fi

# The 64 hex digits of a .sha256 file (`<hex>  <name>`).
published() {
  local sum
  sum="$(awk 'NR==1 {print $1}' "$1")"
  if ! [[ "$sum" =~ ^[0-9a-f]{64}$ ]]; then
    echo "not a SHA-256 checksum file: $1" >&2
    return 1
  fi
  echo "$sum"
}

# The manifest digest of one platform's image in the index at <ref>.
platform_digest() {
  local ref="$1" arch="$2"
  docker buildx imagetools inspect --raw "$ref" | python3 -c '
import json, sys
arch = sys.argv[1]
for m in json.load(sys.stdin).get("manifests") or []:
    p = m.get("platform") or {}
    if p.get("os") == "linux" and p.get("architecture") == arch:
        print(m["digest"])
        break
' "$arch"
}

prepare() {
  local artifacts="$1" context="$2" arch bin
  mkdir -p "$context"
  for arch in "${ARCHES[@]}"; do
    bin="shint.linux.$arch"
    for f in "$bin" "$bin.sha256"; do
      if [ ! -f "$artifacts/$f" ]; then
        echo "missing $artifacts/$f" >&2
        exit 1
      fi
    done
    if ! ( cd "$artifacts" && "${hasher[@]}" -c "$bin.sha256" >/dev/null ); then
      echo "$bin does not match its published checksum" >&2
      exit 1
    fi
    cp "$artifacts/$bin" "$context/$bin"
    echo "$bin checked against $bin.sha256 and copied to $context"
  done
}

check() {
  local image="$1" digest="$2" artifacts="$3" arch want got id pd
  # Not local: the EXIT trap reads it after this function has returned.
  work="$(mktemp -d)"
  trap 'rm -rf "$work"' EXIT
  for arch in "${ARCHES[@]}"; do
    want="$(published "$artifacts/shint.linux.$arch.sha256")"
    pd="$(platform_digest "$image@$digest" "$arch")"
    if [ -z "$pd" ]; then
      echo "the index $image@$digest has no linux/$arch image" >&2
      exit 1
    fi
    docker pull --quiet --platform "linux/$arch" "$image@$pd" >/dev/null
    id="$(docker create --platform "linux/$arch" "$image@$pd")"
    docker cp "$id:/shint" "$work/shint.$arch" >/dev/null
    docker rm "$id" >/dev/null
    got="$("${hasher[@]}" "$work/shint.$arch" | awk '{print $1}')"
    if [ "$got" != "$want" ]; then
      echo "linux/$arch image: /shint is $got, the release's shint.linux.$arch is $want" >&2
      exit 1
    fi
    echo "linux/$arch image: /shint is the release's shint.linux.$arch ($got)"
  done
}

case "${1:-}" in
  prepare) [ $# -eq 3 ] || usage; prepare "$2" "$3" ;;
  check)   [ $# -eq 4 ] || usage; check "$2" "$3" "$4" ;;
  *)       usage ;;
esac
