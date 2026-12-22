#!/usr/bin/env bash
# make test: how much to run is decided here, from the branch and what changed.
#   FULL=1 (make test-full), a release branch, or CI's merge gate: everything.
#   A dev branch: only what its changes touch - the docs checks for docs, the workflow checks
#   for workflows, the quick tests for code.
set -euo pipefail
branch=${BRANCH:-$(git rev-parse --abbrev-ref HEAD)}
scope=quick
if [ -n "${FULL:-}" ] || [[ "$branch" == release/* ]]; then scope=full
elif [[ "$branch" == dev/* ]]; then
  base=$(git merge-base HEAD "origin/$(git config "branch.$branch.release" 2>/dev/null || echo main)" 2>/dev/null || echo HEAD~1)
  changed=$(git diff --name-only "$base"...HEAD; git diff --name-only)
  if [ -n "$changed" ] && ! grep -qvE '^docs/' <<<"$changed"; then scope=docs
  elif [ -n "$changed" ] && ! grep -qvE '^\.github/' <<<"$changed"; then scope=workflows
  fi
fi
echo "==> make test: $scope (branch $branch)"
case $scope in
  docs) test -s docs/index.md && echo "PASS docs" ;;
  workflows) for f in .github/workflows/*.yaml; do grep -q '^on:' "$f" || { echo "FAIL $f"; exit 1; }; done; echo "PASS workflows" ;;
  quick) sh -n toy.sh && bash -n scripts/*.sh && sh tests/basic.sh ;;
  full) sh -n toy.sh && bash -n scripts/*.sh && for t in tests/*.sh; do sh "$t"; done
        for f in .github/workflows/*.yaml; do grep -q '^on:' "$f" || { echo "FAIL $f"; exit 1; }; done; echo "PASS full" ;;
esac
