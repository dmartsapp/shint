#!/usr/bin/env bash
# The release guard: the Release workflow's first job. A release run is started
# by hand (make release does it, after Check passed on main), never by a tag: the
# tag is made by GitHub at the moment the release is published, after the
# approval gate, so a tag only ever exists for a release that built whole.
#
# This decides whether the run may build a release, and which:
#   - it was started on main (REF is refs/heads/main);
#   - the version is main.go's `Version`, X.Y.Z (digits only) - so the tag is vX.Y.Z;
#   - CHANGELOG.md's newest section is that version, dated (make release stamps it);
#   - the commit is on main (compare main...SHA is identical or behind);
#   - the tag vX.Y.Z does not exist yet: a published release is never built again.
#
# Inputs (environment):
#   REF       the ref the run was started on   (github.ref)
#   SHA       the commit                        (github.sha)
#   REPO      owner/name                        (github.repository)
#   GH_TOKEN  for `gh`
#   MAIN_GO, CHANGELOG   default main.go and CHANGELOG.md, read in the working tree
#   GITHUB_OUTPUT        when set, tag=, version=, minor= and major= are written to it
#
# It guards against mistakes (a run started on the wrong branch, a version not
# stamped, a version already released), not against someone who can change the
# workflow itself. It fails closed: if it cannot tell, it refuses.
set -euo pipefail

ref="${REF:?REF (the ref the run was started on) is required}"
sha="${SHA:?SHA (the commit) is required}"
repo="${REPO:?REPO (owner/name) is required}"
main_go="${MAIN_GO:-main.go}"
changelog="${CHANGELOG:-CHANGELOG.md}"

fail() {
  echo "::error title=Release refused::$1"
  exit 1
}

if [ "$ref" != "refs/heads/main" ]; then
  fail "a release is started on main, not on '$ref' (gh workflow run release.yaml --ref main). Nothing was built or published."
fi

[ -f "$main_go" ] || fail "no $main_go to read the version from."
version="$(sed -nE 's/^[[:space:]]*Version[[:space:]]+string[[:space:]]*=[[:space:]]*"([^"]*)".*/\1/p' "$main_go" | head -n 1)"
if ! [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  fail "$main_go's Version is '$version', not X.Y.Z (digits only): make release stamps it. Nothing was built or published."
fi
tag="v$version"

[ -f "$changelog" ] || fail "no $changelog."
newest="$(grep -m 1 -E '^## v[0-9]' "$changelog" || true)"
if ! [[ "$newest" =~ ^##\ ${tag//./\\.}\ -\ [0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
  fail "$changelog's newest section is '$newest', not '## $tag - <date>': make release stamps it. Nothing was built or published."
fi

# `compare main...<sha>`: "identical" - main's tip; "behind" - an older commit of
# main. "ahead" or "diverged" - not on main.
if ! status="$(gh api "repos/${repo}/compare/main...${sha}" --jq .status)"; then
  fail "could not compare ${sha} with main; refusing to release without knowing the commit is on main."
fi
case "$status" in
  identical | behind) ;;
  *) fail "commit ${sha} is not on main (compare says: ${status})." ;;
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
  { echo "tag=$tag"; echo "version=$version"; echo "minor=$minor"; echo "major=$major"; } >> "$GITHUB_OUTPUT"
fi
echo "Release ${tag} of ${sha}: started on main, stamped, on main (${status}), and the tag is free."
