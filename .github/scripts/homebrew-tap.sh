#!/usr/bin/env bash
# Pushes shint's Homebrew formula for a published release to the tap,
# github.com/dmartsapp/homebrew-tap - the release workflow's homebrew job.
#
#   TAG       the release, vX.Y.Z (published: its .sha256 files are read from it)
#   TAP_KEY   a deploy key that may write to the tap, and to nothing else
#             (secret HOMEBREW_TAP_DEPLOY_KEY). Without one - a fork - the tap
#             is left as it is, and the job says so and succeeds.
#   GH_TOKEN, GH_REPO   for `gh release download`
#
# The formula comes from homebrew-formula.py. A release older than the tap's
# formula leaves it alone, so re-running an old release never downgrades
# `brew install`. The tap's own workflow then installs and tests the formula on
# macOS and Linux.
#
# For the tests: TAP_URL replaces the tap's address, KNOWN_HOSTS GitHub's host
# keys (otherwise read from GitHub's API, never trusted on first use).
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${TAG:?TAG is the release, vX.Y.Z}"
version="${TAG#v}"
tap_url="${TAP_URL:-git@github.com:dmartsapp/homebrew-tap.git}"
summary="${GITHUB_STEP_SUMMARY:-/dev/null}"
output="${GITHUB_OUTPUT:-/dev/null}"

if [ -z "${TAP_KEY:-}" ]; then
  echo "::notice title=Homebrew tap left as it is::no HOMEBREW_TAP_DEPLOY_KEY secret (a fork?)"
  echo "No HOMEBREW_TAP_DEPLOY_KEY secret: the Homebrew tap was left as it is." >> "$summary"
  exit 0
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
( umask 077; printf '%s\n' "$TAP_KEY" > "$work/key" )
if [ -n "${KNOWN_HOSTS:-}" ]; then
  cp "$KNOWN_HOSTS" "$work/known_hosts"
else
  gh api meta --jq '.ssh_keys[] | "github.com " + .' > "$work/known_hosts"
fi
export GIT_SSH_COMMAND="ssh -i $work/key -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$work/known_hosts"

gh release download "$TAG" -p 'shint.darwin.*.sha256' -p 'shint.linux.*.sha256' -D "$work/sums"
git clone -q --depth 1 "$tap_url" "$work/tap"
formula="$work/tap/Formula/shint.rb"

# The tap's version, from its URLs: .../releases/download/vX.Y.Z/...
current="$(sed -n 's#.*/releases/download/v\([0-9][0-9.]*\)/.*#\1#p' "$formula" 2>/dev/null | head -n 1 || true)"
if [ -n "$current" ] && [ "$current" != "$version" ] &&
   [ "$(printf '%s\n%s\n' "$current" "$version" | sort -t. -k1,1n -k2,2n -k3,3n | tail -n 1)" = "$current" ]; then
  echo "::notice title=Homebrew tap left as it is::the tap has shint $current, newer than $version"
  echo "The Homebrew tap has shint $current, newer than $version: left as it is." >> "$summary"
  echo "formula=shint $current" >> "$output"
  exit 0
fi

mkdir -p "$(dirname "$formula")"
python3 "$here/homebrew-formula.py" "$TAG" "$work/sums" > "$formula"
cd "$work/tap"
git add Formula/shint.rb
if git diff --cached --quiet; then
  echo "The Homebrew tap already has shint $version." | tee -a "$summary"
else
  git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
    commit -q -m "shint $version" -m "From ${GITHUB_SERVER_URL:-https://github.com}/${GH_REPO:-dmartsapp/shint}/releases/tag/$TAG"
  git push -q origin HEAD:main
  echo "Pushed shint $version to the Homebrew tap: \`brew install dmartsapp/tap/shint\`." | tee -a "$summary"
fi
echo "formula=shint $version" >> "$output"
