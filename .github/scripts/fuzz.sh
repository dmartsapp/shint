#!/usr/bin/env bash
# Run every fuzz test (func FuzzXxx in a _test.go file) on generated input for a while:
#
#   bash .github/scripts/fuzz.sh [time per test, default 30s] [packages, default ./...]
#
# `go test` - and so make check - runs each fuzz test over its seeds only, like any other
# test; this goes on to inputs the seeds did not think of. go test -fuzz takes one test of one
# package at a time, so they run one after another. An input that breaks one is written to
# the package's testdata/fuzz/<FuzzName>/: commit it with the fix, and it is a seed from then
# on. Exit status 1 if any failed (each is named at the end).
set -euo pipefail
fuzztime="${1:-30s}"
packages="${2:-./...}"
failed=""
ran=0
while read -r dir pkg; do
  names="$(sed -n 's/^func \(Fuzz[A-Za-z0-9_]*\)(.*/\1/p' "$dir"/*_test.go 2>/dev/null | sort -u || true)"
  for name in $names; do
    echo "==> $pkg $name ($fuzztime)"
    ran=$((ran + 1))
    if ! go test "$pkg" -run '^$' -fuzz "^${name}\$" -fuzztime "$fuzztime"; then
      failed="$failed  $pkg $name"$'\n'
    fi
  done
done < <(go list -f '{{.Dir}} {{.ImportPath}}' "$packages")
if [ "$ran" -eq 0 ]; then
  echo "fuzz: no fuzz tests in $packages" >&2
  exit 1
fi
if [ -n "$failed" ]; then
  printf 'fuzz: FAILED - the inputs are in testdata/fuzz/ of each package:\n%s' "$failed" >&2
  exit 1
fi
echo "fuzz: $ran fuzz tests, $fuzztime each, no failure"
