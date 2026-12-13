#!/usr/bin/env bash
# Tests for release-tag.sh, with a fake `gh` holding tags in a directory.
#   bash .github/scripts/test-release-tag.sh
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
script="$here/release-tag.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
check() { if [ "$2" = 0 ]; then echo "PASS  $1"; else echo "FAIL  $1"; failures=$((failures+1)); fi; }
ok() { if "$@"; then echo 0; else echo 1; fi; }
failed() { ok [ "$rc" -ne 0 ]; }

# The fake: $STATE/ref holds "<type> <sha>" of the tag ref when it exists;
# $STATE/obj-<sha> an annotated tag object's commit; $STATE/message the message
# it was made with. FAIL_LOOKUP=1 makes the ref lookup fail with HTTP 500.
mkdir -p "$tmp/path"
cat > "$tmp/path/gh" <<'EOF'
#!/usr/bin/env bash
[ "$1" = api ] || exit 1
path="$2"; shift 2
case "$path" in
  */git/ref/tags/*)
    [ "${FAIL_LOOKUP:-}" = 1 ] && { echo "gh: Server Error (HTTP 500)" >&2; exit 1; }
    [ -f "$STATE/ref" ] || { echo "gh: Not Found (HTTP 404)" >&2; exit 1; }
    read -r type sha < "$STATE/ref"
    case "$*" in *'.object.type'*) echo "$type $sha" ;; *) echo "$sha" ;; esac ;;
  */git/tags/*) cat "$STATE/obj-${path##*/}" ;;
  */git/tags)
    while [ $# -gt 0 ]; do
      case "$1" in -f) kv="$2"; case "$kv" in message=*) printf '%s' "${kv#message=}" > "$STATE/message" ;; object=*) obj="${kv#object=}" ;; esac; shift 2 ;; *) shift ;; esac
    done
    echo "$obj" > "$STATE/obj-tagobj1"; echo tagobj1 ;;
  */git/refs) echo "tag tagobj1" > "$STATE/ref"; echo refs/tags/x ;;
  *) exit 1 ;;
esac
EOF
chmod +x "$tmp/path/gh"
printf '# Changelog\n\n## v4.6.0 - 2026-12-13\n\n- **New: a thing.**\n- A fix.\n\n## v4.5.2 - 2026-12-12\n\n- older\n' > "$tmp/CHANGELOG.md"

SHA=1111111111111111111111111111111111111111
# The backticks in the release commit's subject are text, not a command.
# shellcheck disable=SC2016
run() { env PATH="$tmp/path:$PATH" STATE="$tmp/state" GH_REPO=o/r TAG=v4.6.0 GITHUB_SHA="$SHA" CHANGELOG="$tmp/CHANGELOG.md" \
        SUBJECT='release: `speed` and `disk` (v4.6.0)' "$@" bash "$script" > "$tmp/out.txt" 2>&1; }

mkdir -p "$tmp/state"
run; rc=$?
check "makes the tag"                                  "$(ok [ "$rc" = 0 ])"
check "...annotated, on the commit"                    "$(ok grep -qx "$SHA" "$tmp/state/obj-tagobj1")"
# shellcheck disable=SC2016
check "...its first line 'vX.Y.Z: <summary>'"          "$(ok [ "$(head -n 1 "$tmp/state/message")" = 'v4.6.0: `speed` and `disk`' ])"
check "...then the changelog's section"                "$(ok grep -qx -- '- A fix.' "$tmp/state/message")"
check "...and not the next section"                    "$(ok bash -c "! grep -q older '$tmp/state/message'")"

rm -f "$tmp/state/message"
run; rc=$?
check "a re-run finds it on the commit and carries on" "$(ok [ "$rc" = 0 ])"
check "...making nothing"                              "$(ok [ ! -f "$tmp/state/message" ])"

run GITHUB_SHA=2222222222222222222222222222222222222222; rc=$?
check "a tag on another commit is never moved"         "$(failed)"
check "...says so"                                     "$(ok grep -q "never moved" "$tmp/out.txt")"

rm -rf "$tmp/state"; mkdir -p "$tmp/state"; echo "commit $SHA" > "$tmp/state/ref"
run; rc=$?
check "a lightweight tag on the commit is accepted"    "$(ok [ "$rc" = 0 ])"

rm -rf "$tmp/state"; mkdir -p "$tmp/state"
run FAIL_LOOKUP=1; rc=$?
check "cannot tell whether the tag exists: refuses"    "$(failed)"
run SUBJECT='Merge something'; rc=$?
check "a subject that is not a release commit's: 'shint vX.Y.Z'" "$(ok [ "$(head -n 1 "$tmp/state/message")" = 'v4.6.0: shint v4.6.0' ])"
run TAG=4.6.0; rc=$?
check "a tag that is not vX.Y.Z is refused"            "$(failed)"

echo
if [ "$failures" = 0 ]; then echo "all passed"; else echo "$failures FAILED"; exit 1; fi
