#!/usr/bin/env bash
# Tests for verify-release.sh, with a fake `gh` so nothing touches the network.
#   bash .github/scripts/test-verify-release.sh
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
script="$here/verify-release.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# Fake gh: `api .../git/ref/tags/...` answers as $FAKE_TAG says - absent (HTTP 404),
# present (a sha) or error (HTTP 500). Each call is recorded. Whether the commit is on its
# line is git's answer (tag-rules.py), in the scratch repository tree() makes.
cat > "$tmp/gh" <<'FAKE'
#!/usr/bin/env bash
echo "$*" >> "$FAKE_GH_LOG"
case "$2" in
  */git/ref/tags/*)
    case "$FAKE_TAG" in
      absent)  echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;
      present) echo "abc123" ;;
      *)       echo "gh: Server Error (HTTP 500)" >&2; exit 1 ;;
    esac ;;
  *) exit 1 ;;
esac
FAKE
chmod +x "$tmp/gh"

failures=0
ok()   { echo "PASS  $1"; }
bad()  { echo "FAIL  $1"; printf '      %s\n' "${out//$'\n'/$'\n'      }"; failures=$((failures+1)); }
# expect <name> <command...>: PASS when the command succeeds.
expect() { local name="$1"; shift; if "$@"; then ok "$name"; else bad "$name"; fi; }

# tree <version> <changelog heading> [branch]: a repository whose one commit has main.go and
# CHANGELOG.md, on the branch (default release/v4.6, the line).
tree() {
  rm -rf "$tmp/w"; mkdir "$tmp/w"
  printf 'package main\n\nvar (\n\tVersion string = "%s"\n)\n' "$1" > "$tmp/w/main.go"
  printf '# Changelog\n\n%s\n\n- a change\n\n## v4.5.2 - 2026-12-12\n\n- older\n' "$2" > "$tmp/w/CHANGELOG.md"
  (cd "$tmp/w" && git init -q -b "${3:-release/v4.6}" && git add . &&
   git -c user.name=t -c user.email=t@example.com -c commit.gpgsign=false commit -q -m t)
  sha="$(git -C "$tmp/w" rev-parse HEAD)"
}

# run <name> <want exit> [VAR=value ...]: defaults are a good release.
run() {
  local name="$1" want="$2"; shift 2
  : > "$tmp/calls"; : > "$tmp/out"
  out="$(cd "$tmp/w" && env PATH="$tmp:$PATH" FAKE_GH_LOG="$tmp/calls" FAKE_TAG=absent \
        REF=refs/tags/v4.6.0-rc.1 SHA="$sha" REPO=owner/repo GITHUB_OUTPUT="$tmp/out" "$@" bash "$script" 2>&1)"
  got=$?
  if [ "$got" = "$want" ]; then ok "$name"; else bad "$name (exit $got, want $want)"; fi
}

tree 4.6.0 "## v4.6.0 - 2026-12-13"
run "a stamped release on its line"              0
if grep -qx "tag=v4.6.0" "$tmp/out" && grep -qx "rc=v4.6.0-rc.1" "$tmp/out" && grep -qx "version=4.6.0" "$tmp/out" && grep -qx "minor=4.6" "$tmp/out" && grep -qx "major=4" "$tmp/out"; then
  ok "...writes tag, rc, version, minor and major"; else bad "...writes tag, rc, version, minor and major"; fi
run "rc.12"                                      0 REF=refs/tags/v4.6.0-rc.12

run "started on a branch"                        1 REF=refs/heads/main
expect "...refused before asking GitHub anything" [ "$(wc -l < "$tmp/calls" | tr -d ' ')" = 0 ]
run "started by the final tag"                   1 REF=refs/tags/v4.6.0
run "an rc tag of another version"               1 REF=refs/tags/v4.6.1-rc.1
expect "...says the Version differs" grep -q "Version is '4.6.0'" <<<"$out"
run "a malformed rc tag"                         1 REF=refs/tags/v4.6.0-rc1
run "the commit is not on release/v4.6"           1 SHA="$sha" REF=refs/tags/v4.6.0-rc.1 GIT_DIR=/nonexistent
tree 4.6.0 "## v4.6.0 - 2026-12-13" dev/v4.6.0/x
run "a stamped commit that is not on its line"   1
expect "...says where an rc goes" grep -q "goes on a commit of release/v4.6" <<<"$out"
tree 4.6.0 "## v4.6.0 - 2026-12-13" release/v4.7
run "...nor on another line"                     1
tree 4.6.0 "## v4.6.0 - 2026-12-13"
run "the tag exists: released already"           1 FAKE_TAG=present
expect "...says it was released" grep -q "already exists" <<<"$out"
run "cannot tell whether the tag exists"         1 FAKE_TAG=error
expect "a refused release writes no outputs" [ ! -s "$tmp/out" ]

for v in 4.6.0-rc1 4.6 v4.6.0 "" dev 4.6.0.1; do
  tree "$v" "## v4.6.0 - 2026-12-13"
  run "Version '$v' refused"                      1
done

tree 4.6.0 "## v4.6.0 - unreleased"
run "a changelog section not dated"              1
tree 4.6.0 "## v4.5.9 - 2026-12-13"
run "the newest section is another version"      1
tree 4.6.0 "## v4.6.0 - 2026-12-13 (later)"
run "a heading with more after the date"         1

tree 4.6.0 "## v4.6.0 - 2026-12-13"
if ( cd "$tmp/w" && env -u REF PATH="$tmp:$PATH" SHA=x REPO=y bash "$script" >/dev/null 2>&1 ); then bad "missing REF accepted"; else ok "missing REF is an error"; fi

echo
if [ "$failures" = 0 ]; then echo "all passed"; else echo "$failures FAILED"; exit 1; fi
