#!/usr/bin/env bash
# Print, for a patch release, what the releases before it in the same minor version brought -
# the GitHub release page shows it under "Also in this release" (owner's rule, 2026-12-13: a
# patch made in a hurry, such as v4.5.1 and v4.5.2 for a broken pipeline, must not read as if
# it were only the fix; it carries everything new in its vX.Y):
#
#   bash .github/scripts/changelog-minor.sh v4.5.2 [CHANGELOG.md]
#
# Each earlier vX.Y.N section, newest first, under a "#### vX.Y.N - date" heading. Prints
# nothing (and exits 0) for vX.Y.0, or when the changelog has no earlier section of vX.Y.
set -uo pipefail
tag="${1:?usage: changelog-minor.sh vX.Y.Z [CHANGELOG.md]}"
file="${2:-CHANGELOG.md}"
[[ "$tag" =~ ^v([0-9]+)\.([0-9]+)\.([0-9]+)$ ]] || { echo "changelog-minor: '$tag' is not vX.Y.Z" >&2; exit 1; }
[ -f "$file" ] || { echo "changelog-minor: no $file" >&2; exit 1; }
minor="v${BASH_REMATCH[1]}.${BASH_REMATCH[2]}"
patch="${BASH_REMATCH[3]}"
[ "$patch" -gt 0 ] || exit 0
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
first=1
for ((n = patch - 1; n >= 0; n--)); do
  t="$minor.$n"
  heading="$(grep -m1 -E "^## ${t//./\\.}( |$)" "$file" || true)"
  [ -n "$heading" ] || continue
  section="$(bash "$here/changelog-section.sh" "$t" "$file")"
  [ -n "$section" ] || continue
  [ "$first" = 1 ] || echo
  first=0
  echo "##${heading}"
  echo
  printf '%s\n' "$section"
done
