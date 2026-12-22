#!/usr/bin/env bash
# api-commit.sh REPO BRANCH MESSAGE FILE... : commit FILEs (paths relative to the cwd, as they are
# on disk) to BRANCH through GitHub's createCommitOnBranch, so GitHub signs it ("Verified",
# web-flow) - no key of ours involved. Prints the new commit's oid.
set -euo pipefail
repo=$1 branch=$2 msg=$3; shift 3
head=$(gh api "repos/$repo/git/ref/heads/$branch" -q .object.sha)
adds=$(for f in "$@"; do jq -n --arg p "$f" --arg c "$(base64 < "$f" | tr -d '\n')" '{path: $p, contents: $c}'; done | jq -s .)
jq -n --arg repo "$repo" --arg b "$branch" --arg m "$msg" --arg h "$head" --argjson adds "$adds" '{query: "mutation($i: CreateCommitOnBranchInput!) { createCommitOnBranch(input: $i) { commit { oid url } } }",
  variables: {i: {branch: {repositoryNameWithOwner: $repo, branchName: $b}, message: {headline: $m}, expectedHeadOid: $h, fileChanges: {additions: $adds}}}}' |
  gh api graphql --input - -q .data.createCommitOnBranch.commit.oid
