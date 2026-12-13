#!/usr/bin/env bash
# Names a pushed image, after the release's approval: each tag given is pointed
# at the image index the build pushed by digest - nothing is rebuilt or copied -
# and each is then checked to resolve to that same digest, so the attestations
# made for that digest hold for every name.
#
#   bash .github/scripts/image-tags.sh <image> <digest> <tag>...
#   bash .github/scripts/image-tags.sh ghcr.io/dmartsapp/shint sha256:... v4.6.0 4.6.0 4.6 4 latest
#
# Needs `docker buildx` and a login to the image's registry.
set -euo pipefail

image="${1:?usage: image-tags.sh <image> <digest> <tag>...}"
digest="${2:?usage: image-tags.sh <image> <digest> <tag>...}"
shift 2
[ "$#" -gt 0 ] || { echo "image-tags.sh: no tags given" >&2; exit 2; }
[[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]] || { echo "image-tags.sh: '$digest' is not a sha256 digest" >&2; exit 2; }

args=()
for t in "$@"; do
  [[ "$t" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]] || { echo "image-tags.sh: '$t' is not a valid tag" >&2; exit 2; }
  args+=(-t "$image:$t")
done
echo "image-tags.sh: tagging $image@$digest as $*"
if ! docker buildx imagetools create "${args[@]}" "$image@$digest"; then
  echo "image-tags.sh: docker buildx imagetools create failed (exit $?) - re-run this job: the tags are names, nothing is rebuilt" >&2
  exit 1
fi

for t in "$@"; do
  # read all of it first: a reader that stops at Digest makes docker's write fail, and
  # pipefail would end the script there without a word
  if ! out="$(docker buildx imagetools inspect "$image:$t")"; then
    echo "image-tags.sh: cannot inspect $image:$t (exit $?) - re-run this job: the tags are names, nothing is rebuilt" >&2
    exit 1
  fi
  got="$(awk '/^Digest:/ {print $2; exit}' <<<"$out")"
  if [ "$got" != "$digest" ]; then
    echo "image-tags.sh: $image:$t is $got, not $digest" >&2
    exit 1
  fi
  echo "$image:$t -> $digest"
done
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  echo "Tagged \`$image@$digest\` as $* - the digest the build pushed and attested, checked for each tag." >> "$GITHUB_STEP_SUMMARY"
fi
