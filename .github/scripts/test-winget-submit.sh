#!/usr/bin/env bash
# Tests for winget-submit.sh:  bash .github/scripts/test-winget-submit.sh
# Stubs stand in for gh (winget-pkgs' listing and its pull requests) and komac.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
script="$here/winget-submit.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
check() { if [ "$2" = 0 ]; then echo "PASS  $1"; else echo "FAIL  $1"; failures=$((failures+1)); fi; }

mkdir -p "$tmp/bin"
# gh: $tmp/versions holds winget-pkgs' versions (absent: Not Found, "error": another failure);
# $tmp/open holds an open pull request's URL, if any.
cat > "$tmp/bin/gh" <<STUB
#!/usr/bin/env bash
case "\$*" in
  *contents/manifests*)
    [ -f "$tmp/versions" ] || { echo "gh: Not Found (HTTP 404)" >&2; exit 1; }
    grep -qx error "$tmp/versions" && { echo "gh: Server Error (HTTP 500)" >&2; exit 1; }
    cat "$tmp/versions" ;;
  *search/issues*) cat "$tmp/open" 2>/dev/null; true ;;
  *) echo "stub gh: unexpected \$*" >&2; exit 1 ;;
esac
STUB
cat > "$tmp/bin/komac" <<STUB
#!/usr/bin/env bash
echo "\$*" > "$tmp/komac-args"
[ -f "$tmp/komac-fails" ] && { echo "komac: something went wrong"; exit 1; }
echo "Pull request: https://github.com/microsoft/winget-pkgs/pull/123456"
STUB
chmod +x "$tmp/bin/gh" "$tmp/bin/komac"

run() {  # run TAG [TOKEN]
  rm -f "$tmp/komac-args" "$tmp/output"
  PATH="$tmp/bin:$PATH" TAG="$1" GITHUB_TOKEN="${2-token}" KOMAC="$tmp/bin/komac" \
    GITHUB_STEP_SUMMARY="$tmp/summary" GITHUB_OUTPUT="$tmp/output" bash "$script" > "$tmp/out" 2>&1
}

run v4.5.0
check "not in winget-pkgs yet: succeeds"          "$?"
check "  and says the first is by hand"           "$(grep -q 'not in microsoft/winget-pkgs yet' "$tmp/out"; echo $?)"
check "  komac not run"                           "$([ ! -e "$tmp/komac-args" ]; echo $?)"

printf '4.4.0\n' > "$tmp/versions"
run v4.5.0
check "a new version: submitted"                  "$?"
check "  both installers, by URL"                 "$(grep -q 'update dmartsapp.shint --version 4.5.0 --urls https://github.com/dmartsapp/shint/releases/download/v4.5.0/shint.windows.amd64.exe https://github.com/dmartsapp/shint/releases/download/v4.5.0/shint.windows.arm64.exe --submit' "$tmp/komac-args"; echo $?)"
check "  hands on the pull request"               "$(grep -qx 'pr=https://github.com/microsoft/winget-pkgs/pull/123456' "$tmp/output" && grep -qx 'state=submitted' "$tmp/output"; echo $?)"

printf '4.4.0\n4.5.0\n' > "$tmp/versions"
run v4.5.0
check "already in winget: left alone"             "$([ ! -e "$tmp/komac-args" ] && grep -qx 'state=present' "$tmp/output"; echo $?)"

printf '4.4.0\n4.10.0\n' > "$tmp/versions"
run v4.9.0
check "winget has newer (4.10 > 4.9): left alone" "$([ ! -e "$tmp/komac-args" ] && grep -qx 'state=older' "$tmp/output"; echo $?)"

printf '4.4.0\n' > "$tmp/versions"; echo "https://github.com/microsoft/winget-pkgs/pull/99" > "$tmp/open"
run v4.5.0
check "a pull request already open: left alone"   "$([ ! -e "$tmp/komac-args" ] && grep -qx 'state=open' "$tmp/output"; echo $?)"
rm -f "$tmp/open"

run v4.5.0 ""
check "no token: succeeds, left alone"            "$([ $? = 0 ] && [ ! -e "$tmp/komac-args" ] && grep -q 'no WINGET_TOKEN' "$tmp/out"; echo $?)"

echo error > "$tmp/versions"
run v4.5.0
check "winget-pkgs unreadable: fails"             "$([ $? -ne 0 ]; echo $?)"

printf '4.4.0\n' > "$tmp/versions"; touch "$tmp/komac-fails"
run v4.5.0
check "komac fails: fails"                        "$([ $? -ne 0 ]; echo $?)"
rm -f "$tmp/komac-fails"

if [ "$failures" -eq 0 ]; then echo "winget-submit: all passed"; else echo "winget-submit: $failures FAILED"; exit 1; fi
