#!/usr/bin/env bash
# The release assurance report for a release that has just gone live, run by the
# Release workflow's assurance jobs: the rc's once Gate 1 publishes it, the
# release's once it is published.
#
#   GH_TOKEN=... bash .github/scripts/assure-release.sh v4.6.0-rc.5
#
# It runs .github/scripts/assurance.py (what make assurance runs) on the release,
# puts the report on it - shint-<tag>-assurance.md and .json, replacing any already
# there, so a re-run job puts the new one - adds it to the job's summary, and hands
# the result (PASS, FAIL or INCOMPLETE) on as the step output `result`. The
# announce job posts it under the release's announcement in Discussions.
#
# Exit status: 0 for PASS, and for INCOMPLETE (a check that could not be run is a
# warning; the report says which); 1 for FAIL, or when no report was written.
set -euo pipefail

tag="${1:?usage: assure-release.sh <tag>}"
case "$tag" in v*) ;; *) tag="v$tag" ;; esac
here="$(cd "$(dirname "$0")" && pwd)"
out="${ASSURANCE_OUT:-assurance}"
python="${PYTHON:-python3}"

status=0
"$python" "$here/assurance.py" "$tag" --out "$out" || status=$?
md="$out/shint-$tag-assurance.md"
json="$out/shint-$tag-assurance.json"
if [ ! -f "$md" ] || [ ! -f "$json" ]; then
  echo "::error title=No assurance report::assurance.py ended with status $status and wrote no report for $tag"
  exit 1
fi
result="$(sed -n 's/^\*\*Result: \([A-Z]*\)\*\*.*/\1/p' "$md" | head -n 1)"

bash "$here/upload-release-assets.sh" "$tag" "$md" "$json"
if [ -n "${GITHUB_OUTPUT:-}" ]; then echo "result=${result:-unknown}" >> "$GITHUB_OUTPUT"; fi
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then cat "$md" >> "$GITHUB_STEP_SUMMARY"; fi

case "$result" in
  PASS)
    echo "$tag: PASS - every check passed; the report is on the release" ;;
  INCOMPLETE)
    echo "::warning title=Assurance incomplete::$tag: some checks could not be run - shint-$tag-assurance.md on the release says which" ;;
  *)
    echo "::error title=Assurance ${result:-gave no result}::$tag: ${result:-no result} - shint-$tag-assurance.md on the release says what did not pass"
    exit 1 ;;
esac
