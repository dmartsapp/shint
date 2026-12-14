#!/usr/bin/env bash
# The release guard: the Release workflow's first job. A release run is started by
# pushing a release-candidate tag, vX.Y.Z-rc.N (make release does it); the tag vX.Y.Z
# itself is made by the run only after the second approval, so it only ever exists for
# a release that built whole and was approved twice.
#
# This decides whether the run may build, and which release:
#   - it was started by a tag vX.Y.Z-rc.N (REF is refs/tags/vX.Y.Z-rc.N);
#   - main.go's `Version` is X.Y.Z - the version the tag names;
#   - CHANGELOG.md's newest section is vX.Y.Z, dated (make release stamps it);
#   - the commit is on top of main (compare main...SHA is "ahead" or "identical"), so
#     main can be fast-forwarded to it once the release is out;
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
# released, a commit main cannot be fast-forwarded to), not against someone who can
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

# `compare main...<sha>`: "ahead" - main plus the release's commits; "identical" -
# main's tip itself. "behind" or "diverged" - main cannot be fast-forwarded to it.
if ! status="$(gh api "repos/${repo}/compare/main...${sha}" --jq .status)"; then
  fail "could not compare ${sha} with main; refusing to build without knowing main can be fast-forwarded to it."
fi
case "$status" in
  ahead | identical) ;;
  *) fail "commit ${sha} is not on top of main (compare says: ${status}): main could not be fast-forwarded to it. Merge main into the release branch and stamp again (make release)." ;;
esac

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
echo "Release candidate ${rc} of ${sha} for ${tag}: stamped, on top of main (${status}), and the tag ${tag} is free."
