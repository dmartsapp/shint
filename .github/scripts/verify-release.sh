#!/usr/bin/env bash
# The rc run's guard: release.yaml's first job. An rc run is started by pushing a
# release-candidate tag, vX.Y.Z-rc.N (make release does it, on its line, #171); the tag
# vX.Y.Z comes later, from make release, on the rc's commit once Gate 1 has published it,
# and starts the final run (final.yaml, verify-final.py).
#
# This decides whether the run may build, and which release:
#   - it was started by a tag vX.Y.Z-rc.N (REF is refs/tags/vX.Y.Z-rc.N);
#   - main.go's `Version` is X.Y.Z - the version the tag names;
#   - CHANGELOG.md's newest section is vX.Y.Z, dated (make release stamps it);
#   - the tag fits (tag-rules.py): the commit is on the line release/vX.Y - every branch
#     is fetched first (fetch-depth 0);
#   - the tag vX.Y.Z does not exist yet: a published release is never built again.
# The signed check report (make attest) is checked by the step after this one.
#
# Inputs (environment):
#   REF       the ref the run was started by    (github.ref)
#   SHA       the commit                        (github.sha)
#   REPO      owner/name                        (github.repository)
#   GH_TOKEN  for `gh`
#   MAIN_GO, CHANGELOG   default main.go and CHANGELOG.md, read in the working tree
#   GITHUB_OUTPUT        when set, tag=, rc=, version=, minor= and major= are written to it
#
# It guards against mistakes (a tag for an unstamped version, a version already
# released, a commit that is not on its line), not against someone who can
# change the workflow itself. It fails closed: if it cannot tell, it refuses.
set -euo pipefail

ref="${REF:?REF (the ref the run was started by) is required}"
sha="${SHA:?SHA (the commit) is required}"
repo="${REPO:?REPO (owner/name) is required}"
main_go="${MAIN_GO:-main.go}"
changelog="${CHANGELOG:-CHANGELOG.md}"

fail() {
  echo "::error title=Release refused::$1"
  exit 1
}

if ! [[ "$ref" =~ ^refs/tags/(v([0-9]+)\.([0-9]+)\.([0-9]+))-rc\.([0-9]+)$ ]]; then
  fail "a release run is started by a release-candidate tag vX.Y.Z-rc.N (make release pushes it), not by '$ref'. Nothing was built or published."
fi
tag="${BASH_REMATCH[1]}"
rc="${ref#refs/tags/}"
version="${tag#v}"

[ -f "$main_go" ] || fail "no $main_go to read the version from."
code_version="$(sed -nE 's/^[[:space:]]*Version[[:space:]]+string[[:space:]]*=[[:space:]]*"([^"]*)".*/\1/p' "$main_go" | head -n 1)"
if [ "$code_version" != "$version" ]; then
  fail "$rc is a candidate for $tag, but $main_go's Version is '$code_version': make release stamps it. Nothing was built or published."
fi

[ -f "$changelog" ] || fail "no $changelog."
newest="$(grep -m 1 -E '^## v[0-9]' "$changelog" || true)"
if ! [[ "$newest" =~ ^##\ ${tag//./\\.}\ -\ [0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
  fail "$changelog's newest section is '$newest', not '## $tag - <date>': make release stamps it. Nothing was built or published."
fi

# The tag rules (tag-rules.py, the same as make release' pre-push check): an rc goes on a
# commit of its line, release/vX.Y.
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if ! out="$(python3 "$here/tag-rules.py" check "$rc" "$sha" 2>&1)"; then
  fail "$(sed -n 's/^error: //p' <<<"$out" | head -n 3 | tr '\n' ' ')Nothing was built or published."
fi
line="release/v${version%.*}"

# The tag must be free. `gh api` exits non-zero for a 404 - the answer wanted -
# and for any other failure, so the output tells the two apart.
if out="$(gh api "repos/${repo}/git/ref/tags/${tag}" --jq .object.sha 2>&1)"; then
  fail "the tag ${tag} already exists (${out}): ${tag} was released. A release is never built twice - stamp the next version."
elif ! grep -q "HTTP 404" <<<"$out"; then
  fail "could not tell whether the tag ${tag} exists (${out}); refusing."
fi

minor="${version%.*}"
major="${minor%.*}"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  { echo "tag=$tag"; echo "rc=$rc"; echo "version=$version"; echo "minor=$minor"; echo "major=$major"; } >> "$GITHUB_OUTPUT"
fi
echo "Release candidate ${rc} of ${sha} for ${tag}: stamped, on ${line}, and the tag ${tag} is free."
