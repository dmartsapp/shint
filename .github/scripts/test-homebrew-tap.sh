#!/usr/bin/env bash
# Tests for homebrew-tap.sh:  bash .github/scripts/test-homebrew-tap.sh
# A local bare repository stands in for the tap, and a stub `gh` for GitHub.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
script="$here/homebrew-tap.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
check() { if [ "$2" = 0 ]; then echo "PASS  $1"; else echo "FAIL  $1"; failures=$((failures+1)); fi; }

# The stub gh: `release download TAG ... -D DIR` writes the four .sha256 files.
mkdir -p "$tmp/bin"
cat > "$tmp/bin/gh" <<'STUB'
#!/usr/bin/env bash
[ "$1 $2" = "release download" ] || { echo "stub gh: unexpected $*" >&2; exit 1; }
while [ $# -gt 0 ]; do [ "$1" = "-D" ] && dir="$2"; shift; done
mkdir -p "$dir"
for n in darwin.arm64 darwin.amd64 linux.arm64 linux.amd64; do
  printf '%064d  shint.%s\n' 7 "$n" > "$dir/shint.$n.sha256"
done
STUB
chmod +x "$tmp/bin/gh"

git init -q --bare -b main "$tmp/tap.git"
git clone -q "$tmp/tap.git" "$tmp/seed" 2>/dev/null
( cd "$tmp/seed" && mkdir Formula && echo "# README" > README.md && git add -A &&
  git -c user.name=t -c user.email=t@example.com commit -qm seed && git push -q origin HEAD:main )

run() {  # run TAG [KEY]
  PATH="$tmp/bin:$PATH" TAG="$1" TAP_KEY="${2-key}" TAP_URL="$tmp/tap.git" KNOWN_HOSTS=/dev/null \
    GITHUB_STEP_SUMMARY="$tmp/summary" GITHUB_OUTPUT="$tmp/output" bash "$script" > "$tmp/out" 2>&1
}
formula() { git --git-dir="$tmp/tap.git" show main:Formula/shint.rb 2>/dev/null; }
commits() { git --git-dir="$tmp/tap.git" rev-list --count main; }

run v4.5.0
check "pushes a formula"                         "$?"
check "for the release"                          "$(formula | grep -q 'releases/download/v4.5.0/shint.linux.amd64'; echo $?)"
check "with the release's sums"                  "$(formula | grep -q "sha256 \"$(printf '%064d' 7)\""; echo $?)"
check "one commit, named for the version"        "$(git --git-dir="$tmp/tap.git" log -1 --format=%s main | grep -qx 'shint 4.5.0'; echo $?)"
check "hands on the formula"                     "$(grep -qx 'formula=shint 4.5.0' "$tmp/output"; echo $?)"

n="$(commits)"; run v4.5.0
check "the same release again: no new commit"    "$([ "$(commits)" = "$n" ] && grep -q 'already has shint 4.5.0' "$tmp/out"; echo $?)"

run v4.4.9
check "an older release leaves the tap alone"    "$(formula | grep -q 'v4.5.0/'; echo $?)"
check "and says so"                              "$(grep -q 'newer than 4.4.9' "$tmp/out"; echo $?)"

run v4.10.0
check "a newer one (4.10 after 4.5) moves it"    "$(formula | grep -q 'v4.10.0/'; echo $?)"

n="$(commits)"; run v4.11.0 ""
check "no key: succeeds"                         "$?"
check "no key: the tap is left alone"            "$([ "$(commits)" = "$n" ]; echo $?)"
check "no key: says so"                          "$(grep -q 'no HOMEBREW_TAP_DEPLOY_KEY' "$tmp/out"; echo $?)"

PATH="$tmp/bin:$PATH" TAP_KEY=key TAP_URL="$tmp/tap.git" bash "$script" >/dev/null 2>&1
check "no TAG: refuses"                          "$([ $? -ne 0 ]; echo $?)"

if [ "$failures" -eq 0 ]; then echo "homebrew-tap: all passed"; else echo "homebrew-tap: $failures FAILED"; exit 1; fi
