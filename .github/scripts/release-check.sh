#!/usr/bin/env bash
# Preflight for release day, run on the release branch after the release commit:
#
#   make release-check          (or: bash .github/scripts/release-check.sh)
#
# It checks what a fast-forward merge into main and a tag would otherwise carry
# unnoticed. Exit status 0 means every check passed; 1 means at least one failed.
#
#   * the branch is release/vX.Y.Z and main.go's Version is X.Y.Z
#   * the working tree is clean and the branch sits on top of main (so the merge
#     is a fast-forward, which the repository ruleset requires)
#   * readme.md differs from main's only in the Roadmap table's rows, and this
#     release's row says Released: the release commit writes main's roadmap row and
#     nothing else in main's README (see docs/src/tech-release.md)
#   * releases/vX.Y.Z.md exists and branch_readme.md does not: the release commit moves
#     the branch's working page there, and it merges into main as the release's record
#   * .profiling/vX.Y.Z/ has a run (a summary.json): make release profiles the stamped tree
#     and commits the result with the release, as the history of how shint performs
#   * CHANGELOG.md's newest section is X.Y.Z and dated, not "unreleased"
#   * the tip commit is the release commit (its message carries the full changelog)
#   * no commit on the branch carries a Co-Authored-By trailer or a
#     "Generated with" line, and the tag vX.Y.Z does not exist yet
#
# Environment: BASE_REF (default origin/main), NO_FETCH=1 to skip `git fetch`.
set -uo pipefail

base="${BASE_REF:-origin/main}"
failures=0
pass() { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; failures=$((failures + 1)); }

if [ "${NO_FETCH:-0}" != 1 ] && git remote get-url origin >/dev/null 2>&1; then
  git fetch -q origin || fail "could not fetch origin"
fi
git rev-parse -q --verify "$base" >/dev/null || { echo "FAIL  base ref $base does not exist"; exit 1; }

branch="$(git rev-parse --abbrev-ref HEAD)"
if [[ "$branch" =~ ^release/v([0-9]+\.[0-9]+\.[0-9]+)$ ]]; then
  version="${BASH_REMATCH[1]}"
  pass "on release branch $branch"
else
  fail "the current branch is '$branch', not release/vX.Y.Z"
  echo; echo "release-check: $failures failed"; exit 1
fi

code_version="$(sed -n 's/^[[:space:]]*Version string = "\([0-9.]*\)".*/\1/p' main.go | head -n1)"
if [ "$code_version" = "$version" ]; then pass "main.go Version is $version"; else fail "main.go Version is '$code_version', the branch is for $version"; fi

if [ -z "$(git status --porcelain)" ]; then pass "working tree is clean"; else fail "working tree has uncommitted changes"; fi

if git merge-base --is-ancestor "$base" HEAD; then pass "the branch is on top of $base (a fast-forward merge is possible)"; else fail "the branch is not on top of $base - rebase it: git rebase $base"; fi

# make readme's generated regions (<!-- generated: NAME --> ... <!-- end generated: NAME -->,
# readme-generate.py) are written by the release commit too: their insides are left out of the
# comparison, their markers are not
strip_generated() { python3 -c 'import re,sys; sys.stdout.write(re.sub(r"(?s)(<!-- generated: (\w+)\b[^\n]*-->\n).*?(<!-- end generated: \2 -->)", r"\1\3", sys.stdin.read()))'; }
other_lines="$(diff -U0 <(git show "$base:readme.md" | strip_generated) <(strip_generated < readme.md) | grep -E '^[-+]' | grep -v -E '^(\+\+\+|---) ' | grep -v -E '^[-+]\| \[?\*\*v[0-9]+\.[0-9]+\.([0-9]+|x)\*\*(\]\([^)]*\))? \|' || true)"
if [ -z "$other_lines" ]; then pass "readme.md differs from $base's only in Roadmap rows and make readme's generated parts"; else fail "readme.md changes more than $base's Roadmap rows and generated parts - the release commit writes only those (first other line: $(head -n1 <<<"$other_lines" | cut -c1-80))"; fi
if grep -q -E "^\| \[?\*\*v${version//./\\.}\*\*(\]\([^)]*\))? \| Released " readme.md; then pass "readme.md's Roadmap says v$version is Released"; else fail "readme.md's Roadmap has no 'Released' row for v$version - make release writes it from releases/v$version.md's Summary"; fi
if [ -f "releases/v$version.md" ]; then pass "releases/v$version.md exists"; else fail "releases/v$version.md is missing - the release commit moves branch_readme.md there"; fi
profiles="$(git ls-files ".profiling/v$version" | grep -c '/summary\.json$' || true)"
if [ "${profiles:-0}" -gt 0 ]; then pass ".profiling/v$version/ has a profiling run"; else fail ".profiling/v$version/ has no profiling run - make release runs make profile TAG=v$version before the release commit"; fi
if [ ! -e branch_readme.md ]; then pass "no branch_readme.md left (it became releases/v$version.md)"; else fail "branch_readme.md is still here - the release commit moves it to releases/v$version.md, so main never has one"; fi

heading="$(grep -m1 '^## v' CHANGELOG.md || true)"
if [[ "$heading" =~ ^##\ v${version//./\\.}\ -\ [0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
  pass "CHANGELOG's newest section is v$version, dated"
else
  fail "CHANGELOG's newest section is '${heading:-<none>}', expected '## v$version - YYYY-MM-DD'"
fi

tip_message="$(git log -1 --format=%B)"   # read whole: grep -q stops early, and pipefail would count the writer's failure
if grep -q "Full changelog for v${version}" <<<"$tip_message"; then pass "the tip commit carries the full changelog"; else fail "the tip commit's message lacks 'Full changelog for v$version' - it becomes the release notes"; fi

if git log "$base..HEAD" --format=%B | grep -Eiq '^co-authored-by:|generated with|noreply@anthropic\.com'; then fail "a commit on the branch has a Co-Authored-By trailer or a 'Generated with' line"; else pass "no attribution trailers in the branch's commits"; fi

if git rev-parse -q --verify "refs/tags/v$version" >/dev/null; then
  fail "the tag v$version already exists"
elif [ "${NO_FETCH:-0}" != 1 ] && [ -n "$(git ls-remote --tags origin "refs/tags/v$version" 2>/dev/null)" ]; then
  fail "the tag v$version already exists on origin"
else
  pass "the tag v$version does not exist yet"
fi

echo
if [ "$failures" = 0 ]; then echo "release-check: all passed - safe to fast-forward main and tag v$version"; else echo "release-check: $failures FAILED"; exit 1; fi
