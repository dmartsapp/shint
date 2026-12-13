#!/usr/bin/env bash
# Tests for changelog-minor.sh:  bash .github/scripts/test-changelog-minor.sh
set -uo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
failures=0
cat > "$tmp/CHANGELOG.md" <<'CL'
# Changelog

## v4.6.0 - unreleased

- Next.

## v4.5.2 - 2026-12-12

- Fills the repository.

## v4.5.1 - 2026-12-12

- Builds the packages.

## v4.5.0 - 2026-12-12

- **Homebrew.** And `code`.
- go-net.

## v4.4.0 - 2026-11-19

- Old.
CL
check() { if eval "$2"; then echo "PASS  $1"; else echo "FAIL  $1"; sed 's/^/      /' <<<"$out"; failures=$((failures+1)); fi; }

out="$(bash "$here/changelog-minor.sh" v4.5.2 "$tmp/CHANGELOG.md")"
check "a second patch carries the first patch and the .0, newest first" '[ "$(grep "^#### " <<<"$out")" = "$(printf "#### v4.5.1 - 2026-12-12\n#### v4.5.0 - 2026-12-12")" ]'
check "with their entries, and nothing of its own, the next or older minors" 'grep -qF -- "- **Homebrew.** And \`code\`." <<<"$out" && grep -q "^- go-net\.$" <<<"$out" && ! grep -q "Fills the\|Old\.\|Next\." <<<"$out"'
check "has no blank line at either end" '[ -n "$(head -n1 <<<"$out")" ] && [ -n "$(tail -n1 <<<"$out")" ]'
out="$(bash "$here/changelog-minor.sh" v4.5.1 "$tmp/CHANGELOG.md")"
check "a first patch carries the .0" '[ "$(head -n1 <<<"$out")" = "#### v4.5.0 - 2026-12-12" ] && ! grep -q "v4.5.1" <<<"$out"'
out="$(bash "$here/changelog-minor.sh" v4.5.0 "$tmp/CHANGELOG.md")"; rc=$?
check "a .0 release prints nothing" '[ -z "$out" ] && [ $rc = 0 ]'
out="$(bash "$here/changelog-minor.sh" v4.4.1 "$tmp/CHANGELOG.md")"; rc=$?
check "a patch whose earlier sections are gone prints what there is" '[ "$(head -n1 <<<"$out")" = "#### v4.4.0 - 2026-11-19" ] && [ $rc = 0 ]'
out="$(bash "$here/changelog-minor.sh" v4.7.3 "$tmp/CHANGELOG.md")"; rc=$?
check "nothing earlier in the minor prints nothing" '[ -z "$out" ] && [ $rc = 0 ]'
out="$(bash "$here/changelog-minor.sh" v4.5 "$tmp/CHANGELOG.md" 2>&1)"; rc=$?
check "a bad tag is refused" '[ $rc = 1 ] && grep -q "not vX.Y.Z" <<<"$out"'
out="$(cd "$here/../.." && bash .github/scripts/changelog-minor.sh v4.5.2 | head -n1)"
check "works on this repository's own changelog" '[ "$out" = "#### v4.5.1 - 2026-12-12" ]'

echo; if [ "$failures" = 0 ]; then echo "all passed"; else echo "$failures FAILED"; exit 1; fi
