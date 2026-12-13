#!/usr/bin/env bash
# Makes a release's tag, after the approval gate: annotated, as every release tag
# is - its message `vX.Y.Z: <summary>`, then the changelog's section - on the
# commit the run built, through GitHub's API (the Release workflow's publish job;
# the draft is then published on it). The summary is the release commit's
# subject, `release: <summary> (vX.Y.Z)`, unwrapped.
#
#   GH_TOKEN=... GH_REPO=owner/name TAG=v4.6.0 GITHUB_SHA=<commit> bash .github/scripts/release-tag.sh
#
# Re-runnable: a tag already on that commit is left as it is; a tag on any other
# commit is an error - a tag is never moved. CHANGELOG (default CHANGELOG.md) and
# SUBJECT (default: `git log -1 --format=%s` of the commit) may be given.
set -euo pipefail

repo="${GH_REPO:?GH_REPO (owner/name) is required}"
tag="${TAG:?TAG is required}"
sha="${GITHUB_SHA:?GITHUB_SHA (the commit to tag) is required}"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "release-tag.sh: '$tag' is not vX.Y.Z" >&2; exit 2; }

# The commit a tag ref points at, through an annotated tag's object if it is one.
commit_of() {
  local type obj
  read -r type obj < <(gh api "repos/$repo/git/ref/tags/$tag" --jq '.object.type + " " + .object.sha')
  if [ "$type" = "tag" ]; then
    gh api "repos/$repo/git/tags/$obj" --jq .object.sha
  else
    echo "$obj"
  fi
}

if out="$(gh api "repos/$repo/git/ref/tags/$tag" --jq .object.sha 2>&1)"; then
  at="$(commit_of)"
  if [ "$at" = "$sha" ]; then
    echo "the tag $tag is already on $sha"
    exit 0
  fi
  echo "::error title=Tag exists::$tag is on $at, not $sha, the commit this run built - a tag is never moved"
  exit 1
elif ! grep -q "HTTP 404" <<<"$out"; then
  echo "release-tag.sh: could not tell whether $tag exists ($out)" >&2
  exit 1
fi

subject="${SUBJECT:-$(git log -1 --format=%s "$sha" 2>/dev/null || true)}"
summary="$(sed -E "s/^release: (.*) \(${tag//./\\.}\)$/\1/" <<<"$subject")"
[ -n "$summary" ] && [ "$summary" != "$subject" ] || summary="shint $tag"
section="$(bash "$here/changelog-section.sh" "$tag" "${CHANGELOG:-CHANGELOG.md}")"
message="$(printf '%s: %s\n\n%s\n' "$tag" "$summary" "$section")"

object="$(gh api "repos/$repo/git/tags" -f tag="$tag" -f message="$message" -f object="$sha" -f type=commit --jq .sha)"
gh api "repos/$repo/git/refs" -f ref="refs/tags/$tag" -f sha="$object" --jq .ref >/dev/null
at="$(commit_of)"
if [ "$at" != "$sha" ]; then
  echo "::error title=Tag mismatch::$tag was made but points at $at, not $sha"
  exit 1
fi
echo "made the annotated tag $tag on $sha: $tag: $summary"
