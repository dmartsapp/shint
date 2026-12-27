#!/usr/bin/env bash
# Preflight for release day, run on the release line after the release commit (make release
# does it; or: bash .github/scripts/release-check.sh). It checks what an rc tag would
# otherwise carry unnoticed. Exit status 0 means every check passed; 1 means one failed.
#
#   * the branch is release/vX.Y, and CHANGELOG.md's newest section is one of its versions,
#     X.Y.Z, dated, not "unreleased"; main.go's Version is the same
#   * the working tree is clean
#   * releases/vX.Y.Z.md exists and branch_readme.md does not: the release commit moves
#     the line's working page there, as the release's record
#   * .profiling/vX.Y.Z/ has a run (a summary.json): make release profiles the stamped tree
#     and commits the result with the release, as the history of how shint performs
#   * the tip commit is the release commit (its message carries the full changelog)
#   * no commit since the last release carries a Co-Authored-By trailer or a
#     "Generated with" line, and the tag vX.Y.Z does not exist yet
#
# Environment: NO_FETCH=1 to skip `git fetch`.
set -uo pipefail

failures=0
pass() { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; failures=$((failures + 1)); }

if [ "${NO_FETCH:-0}" != 1 ] && git remote get-url origin >/dev/null 2>&1; then
  git fetch -q origin || fail "could not fetch origin"
fi

branch="$(git rev-parse --abbrev-ref HEAD)"
if [[ "$branch" =~ ^release/v([0-9]+\.[0-9]+)$ ]]; then
  line="${BASH_REMATCH[1]}"
  pass "on release line $branch"
else
  fail "the current branch is '$branch', not a release line (release/vX.Y)"
  echo; echo "release-check: $failures failed"; exit 1
fi

heading="$(grep -m1 '^## v' CHANGELOG.md || true)"
if [[ "$heading" =~ ^##\ v(${line//./\\.}\.[0-9]+)\ -\ [0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
  version="${BASH_REMATCH[1]}"
  pass "CHANGELOG's newest section is v$version, dated"
else
  fail "CHANGELOG's newest section is '${heading:-<none>}', expected '## v$line.Z - YYYY-MM-DD'"
  echo; echo "release-check: $failures failed"; exit 1
fi

code_version="$(sed -n 's/^[[:space:]]*Version string = "\([0-9.]*\)".*/\1/p' main.go | head -n1)"
if [ "$code_version" = "$version" ]; then pass "main.go Version is $version"; else fail "main.go Version is '$code_version', the release is $version"; fi

if [ -z "$(git status --porcelain)" ]; then pass "working tree is clean"; else fail "working tree has uncommitted changes"; fi

if [ -f "releases/v$version.md" ]; then pass "releases/v$version.md exists"; else fail "releases/v$version.md is missing - the release commit moves branch_readme.md there"; fi
profiles="$(git ls-files ".profiling/v$version" | grep -c '/summary\.json$' || true)"
if [ "${profiles:-0}" -gt 0 ]; then pass ".profiling/v$version/ has a profiling run"; else fail ".profiling/v$version/ has no profiling run - make release runs make profile TAG=v$version before the release commit"; fi
if [ ! -e branch_readme.md ]; then pass "no branch_readme.md left (it became releases/v$version.md)"; else fail "branch_readme.md is still here - the release commit moves it to releases/v$version.md"; fi

tip_message="$(git log -1 --format=%B)"   # read whole: grep -q stops early, and pipefail would count the writer's failure
if grep -q "Full changelog for v${version}" <<<"$tip_message"; then pass "the tip commit carries the full changelog"; else fail "the tip commit's message lacks 'Full changelog for v$version' - it becomes the release notes"; fi

base="$(git describe --tags --abbrev=0 --match 'v*' --exclude '*-*' HEAD 2>/dev/null || true)"
branch_messages="$(git log ${base:+"$base.."}HEAD --format=%B)"   # read whole, as above: piped into grep -q, a match could read as none
if grep -Eiq '^co-authored-by:|generated with|noreply@anthropic\.com' <<<"$branch_messages"; then fail "a commit since ${base:-the start} has a Co-Authored-By trailer or a 'Generated with' line"; else pass "no attribution trailers in the commits since ${base:-the start}"; fi

if git rev-parse -q --verify "refs/tags/v$version" >/dev/null; then
  fail "the tag v$version already exists"
elif [ "${NO_FETCH:-0}" != 1 ] && [ -n "$(git ls-remote --tags origin "refs/tags/v$version" 2>/dev/null)" ]; then
  fail "the tag v$version already exists on origin"
else
  pass "the tag v$version does not exist yet"
fi

echo
if [ "$failures" = 0 ]; then echo "release-check: all passed - ready for its rc tag"; else echo "release-check: $failures FAILED"; exit 1; fi
