#!/usr/bin/env bash
# Submits a published release to winget - the release workflow's winget job.
# winget's packages live in microsoft/winget-pkgs, one pull request per
# version; Microsoft's validation (manifest checks, the installers' SHA-256,
# a malware scan, an install test) merges it, and only then can
# `winget install dmartsapp.shint` install that version.
#
#   TAG           the release, vX.Y.Z (published: its Windows .exe files are the installers)
#   GITHUB_TOKEN  a classic token with the public_repo scope (secret WINGET_TOKEN):
#                 komac forks winget-pkgs under its account and opens the pull request.
#                 Without one - a fork - winget is left alone, and the job says so and succeeds.
#   KOMAC         the komac binary (https://github.com/russellbanks/Komac)
#
# It leaves winget alone, and succeeds, when the package is not in winget-pkgs
# yet (its first version is submitted by hand), when this version is already
# there or has a pull request open, and when winget has a newer version.
#
# For the tests: WINGET_PKGS replaces microsoft/winget-pkgs.
set -euo pipefail

: "${TAG:?TAG is the release, vX.Y.Z}"
version="${TAG#v}"
id="dmartsapp.shint"
pkgs="${WINGET_PKGS:-microsoft/winget-pkgs}"
dir="manifests/d/dmartsapp/shint"
base="https://github.com/dmartsapp/shint/releases/download/$TAG"
summary="${GITHUB_STEP_SUMMARY:-/dev/null}"
output="${GITHUB_OUTPUT:-/dev/null}"

leave() {  # leave STATE MESSAGE: winget is left as it is, and that is fine
  echo "::notice title=winget left as it is::$2"
  echo "winget: $2" >> "$summary"
  echo "state=$1" >> "$output"
  exit 0
}

[ -n "${GITHUB_TOKEN:-}" ] || leave skipped "no WINGET_TOKEN secret (a fork?)"
export GH_TOKEN="$GITHUB_TOKEN"

if ! listing="$(gh api "repos/$pkgs/contents/$dir" --jq '.[] | select(.type == "dir") | .name' 2>&1)"; then
  if grep -q 'Not Found' <<<"$listing"; then
    leave not-yet "$id is not in $pkgs yet: its first version is submitted by hand (docs: Technical > CI/CD, winget)"
  fi
  echo "::error title=winget::could not read $pkgs: $listing"
  exit 1
fi
if grep -qxF "$version" <<<"$listing"; then
  leave present "$id $version is already in winget"
fi
newest="$(printf '%s\n%s\n' "$listing" "$version" | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$' | sort -t. -k1,1n -k2,2n -k3,3n | tail -n 1)"
if [ "$newest" != "$version" ]; then
  leave older "winget has $id $newest, newer than $version"
fi
open="$(gh api -X GET search/issues -f q="repo:$pkgs is:pr is:open in:title \"$id\" \"$version\"" --jq '.items[0].html_url // empty')"
if [ -n "$open" ]; then
  echo "pr=$open" >> "$output"
  leave open "a pull request for $id $version is already open: $open"
fi

log="$(mktemp)"
trap 'rm -f "$log"' EXIT
KOMAC_NO_UPDATE_NOTIFIER=1 "${KOMAC:?KOMAC is the komac binary}" update "$id" --version "$version" \
  --urls "$base/shint.windows.amd64.exe" "$base/shint.windows.arm64.exe" --submit 2>&1 | tee "$log"
pr="$(grep -oE "https://github.com/$pkgs/pull/[0-9]+" "$log" | head -n 1 || true)"
if [ -z "$pr" ]; then
  echo "::error title=winget::komac finished without a pull request link"
  exit 1
fi
echo "state=submitted" >> "$output"
echo "pr=$pr" >> "$output"
echo "winget: submitted $id $version - [the pull request]($pr); it is installable once Microsoft merges it." >> "$summary"
