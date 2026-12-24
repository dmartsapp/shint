#!/usr/bin/env bash
# The release commands. Each does one thing and refuses when it is not the time for it.
#   start    VERSION=X.Y.Z  release/vX.Y.Z off main, its merge-queue ruleset, and a dev branch for each open to-do in
#                           the milestone vX.Y.Z
#   pr                      on a dev branch: test what changed, push, and open (or update) its
#                           pull request into the release branch its issue's milestone names.
#            FROM=main VERSION=X.Y.Z  a pull request of main into release/vX.Y.Z, when main
#                           has commits the release branch lacks (a README fix)
#   rc       VERSION=X.Y.Z  test everything, then push the next rc tag on release/vX.Y.Z's tip
#   promote  VERSION=X.Y.Z  verify the newest rc as main will, then move main to it: the rc
#                           alone with PRERELEASE=1, else the release vX.Y.Z (after Gate 2)
# Every pull request merges by itself once the merge gate is approved and the merge queue's
# full test of the merged result passes.
set -euo pipefail
R=$(gh repo view --json nameWithOwner -q .nameWithOwner)
say() { printf '==> %s\n' "$*"; }
die() { printf 'make release-%s: %s\n' "$cmd" "$*" >&2; exit 1; }
slug() { tr '[:upper:]' '[:lower:]' <<<"$1" | tr -cs 'a-z0-9' '-' | sed 's/^-//; s/-$//' | cut -c1-40; }
need_version() { [[ "${VERSION:-}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "give VERSION=X.Y.Z"; v=$VERSION; tag="v$v"; rb="release/$tag"; }
behind_main() { git rev-list "$1..origin/main" --oneline; }   # commits on main that $1 lacks
close_done() {   # the to-dos merged into $rb are in $tag: close them, and the milestone once empty
  local m merged n pr left
  m=$(gh api "repos/$R/milestones?state=open" -q ".[] | select(.title==\"$tag\") | .number"); [ -n "$m" ] || return 0
  merged=$(gh pr list -R "$R" --state merged --base "$rb" --limit 200 --json number,headRefName -q '.[] | "\(.headRefName) \(.number)"')
  for n in $(gh api "repos/$R/issues?milestone=$m&state=open&per_page=100" -q '.[] | select(.pull_request|not) | .number'); do
    pr=$(awk -v p="dev/$n-" 'index($1, p) == 1 {print $2; exit}' <<<"$merged"); [ -n "$pr" ] || continue
    gh issue close "$n" -R "$R" --comment "Released in $tag (merged into $rb by #$pr)." >/dev/null; say "to-do #$n: closed, released in $tag"
  done
  left=$(gh api "repos/$R/milestones/$m" -q .open_issues)
  if [ "$left" = 0 ]; then gh api -X PATCH "repos/$R/milestones/$m" -f state=closed >/dev/null; say "milestone $tag closed"
  else say "milestone $tag: $left to-dos still open - move them to the next release's milestone"; fi
}
cmd=${1:?usage: release.sh start|pr|rc|promote}
git fetch -q origin --tags --prune

case $cmd in
start)
  need_version
  if git ls-remote --exit-code --heads origin "$rb" >/dev/null; then say "$rb exists"
  else git push -q origin "$(git rev-parse origin/main):refs/heads/$rb"; say "started $rb from main"; fi
  # The merge queue needs a ruleset naming the branch: GitHub refuses it on release/** ("Wildcard
  # ref names are not supported when merge queue is enabled"). The rest is release/**'s ruleset.
  # After the branch: with the queue rule in place, even creating it is refused ("Changes must be
  # made through the merge queue").
  qname="merge queue: $rb"
  if [ -n "$(gh api "repos/$R/rulesets" -q ".[] | select(.name==\"$qname\") | .id")" ]; then say "$qname exists"
  else
    jq -n --arg name "$qname" --arg ref "refs/heads/$rb" --arg method "${QUEUE_METHOD:-MERGE}" '{name: $name, target: "branch",
      enforcement: "active", conditions: {ref_name: {include: [$ref], exclude: []}}, bypass_actors: [],
      rules: [{type: "merge_queue", parameters: {check_response_timeout_minutes: 30, grouping_strategy: "ALLGREEN",
        max_entries_to_build: 5, max_entries_to_merge: 5, merge_method: $method, min_entries_to_merge: 1,
        min_entries_to_merge_wait_minutes: 0}}]}' | gh api -X POST "repos/$R/rulesets" --input - >/dev/null
    say "$qname: a pull request merges only as the commit the queue tested"
  fi
  git fetch -q origin "$rb"
  heads=$(git ls-remote --heads origin 'dev/*' | sed 's#.*refs/heads/##')
  merged=$(gh pr list -R "$R" --state merged --base "$rb" --limit 200 --json headRefName -q '.[].headRefName')
  m=$(gh api "repos/$R/milestones?state=open" -q ".[] | select(.title==\"$tag\") | .number")
  [ -n "$m" ] || die "no open milestone $tag: its to-dos are its issues"
  gh api "repos/$R/issues?milestone=$m&state=open&per_page=100" -q '.[] | select(.pull_request|not) | "\(.number)\t\(.title)"' |
  while IFS=$'\t' read -r n title; do
    if grep -q "^dev/$n-" <<<"$merged"; then say "to-do #$n: merged into $rb"; continue; fi
    if grep -q "^dev/$n-" <<<"$heads"; then say "to-do #$n: $(grep "^dev/$n-" <<<"$heads") (exists)"; continue; fi
    db="dev/$n-$(slug "$title")"
    git push -q origin "$(git rev-parse "origin/$rb"):refs/heads/$db"; say "to-do #$n: $db"
  done ;;
pr)
  if [ "${FROM:-}" = main ]; then
    need_version
    [ -n "$(behind_main "origin/$rb")" ] || { say "$rb already has everything on main"; exit 0; }
    head=main; base=$rb; title="Bring main's newer commits into $rb"; body="main has commits $rb lacks: $(behind_main "origin/$rb" | sed 's/^/\n- /' | tr -d '\n')"
  else
    branch=$(git rev-parse --abbrev-ref HEAD)
    [[ "$branch" == dev/* ]] || die "run it on a dev/ branch (or FROM=main VERSION=X.Y.Z)"
    n=${branch#dev/}; n=${n%%-*}
    ms=$(gh api "repos/$R/issues/$n" -q '.milestone.title // empty'); [ -n "$ms" ] || die "issue #$n has no milestone: give it the release it belongs to"
    base="release/$ms"; git ls-remote --exit-code --heads origin "$base" >/dev/null || die "$base does not exist (make release-start VERSION=${ms#v})"
    git config "branch.$branch.release" "$base"
    bash scripts/test.sh
    git push -q -u origin "$branch"
    head=$branch; title=$(gh api "repos/$R/issues/$n" -q .title); body="To-do #$n of $ms."
  fi
  pr=$(gh pr list -R "$R" --head "$head" --base "$base" --state open --json number -q '.[0].number // empty')
  if [ -z "$pr" ]; then
    other=$(gh pr list -R "$R" --head "$head" --state open --json number,baseRefName -q '.[0] | select(.) | "\(.number) \(.baseRefName)"')
    if [ -n "$other" ]; then pr=${other%% *}; gh pr edit "$pr" -R "$R" --base "$base" >/dev/null; say "#$pr now goes into $base (its issue moved there)"
    else gh pr create -R "$R" --base "$base" --head "$head" --title "$title" --body "$body" >/dev/null
         pr=$(gh pr list -R "$R" --head "$head" --base "$base" --state open --json number -q '.[0].number'); say "pull request #$pr into $base"; fi
  else say "#$pr updated"; fi
  if gh pr merge "$pr" -R "$R" --auto --merge >/dev/null 2>&1; then say "#$pr: once the merge gate is approved and its tests pass, it joins the merge queue, which tests the merged result before merging it"
  else say "#$pr: auto-merge could not be set"; fi ;;
rc)
  need_version
  git ls-remote --exit-code --heads origin "$rb" >/dev/null || die "$rb does not exist"
  tip=$(git rev-parse "origin/$rb")
  if [ -n "$(behind_main "$tip")" ]; then
    die "main has commits $rb lacks - an rc of it would undo them on main: $(behind_main "$tip" | tr '\n' ';'). make release-pr FROM=main VERSION=$v first"
  fi
  wt=$(mktemp -d); git worktree add -q --detach "$wt" "$tip"
  (cd "$wt" && FULL=1 BRANCH="$rb" bash scripts/test.sh) || { git worktree remove --force "$wt"; die "the full tests failed on $rb's tip"; }
  git worktree remove --force "$wt"
  last=$(git tag -l "$tag-rc.*" | sed 's/.*-rc\.//' | sort -n | tail -1); rc="$tag-rc.$(( ${last:-0} + 1 ))"
  git tag -a "$rc" -m "$rc: a release candidate for $tag" "$tip" && git push -q origin "$rc"
  say "pushed $rc on $rb's tip ${tip:0:7}: its run tests, builds and attests it into a camera-ready draft" ;;
promote)
  need_version
  # The newest rc on the release branch: an rc tag elsewhere did not come through the merge gate.
  rc=${RC:-$(git tag -l "$tag-rc.*" --merged "origin/$rb" | sort -V | tail -1)}; [ -n "$rc" ] || die "no rc of $tag on $rb yet (make release-rc VERSION=$v)"
  commit=$(git rev-list -n1 "$rc")
  if [ -n "$(behind_main "$commit")" ]; then
    die "main has commits $rc lacks - promoting it would undo them: $(behind_main "$commit" | tr '\n' ';'). make release-pr FROM=main VERSION=$v, then a new rc"
  fi
  if [ -n "${PRERELEASE:-}" ]; then
    bash scripts/verify-release.sh "$rc" "$commit" prerelease
    git push -q origin "$commit:refs/heads/main"; say "main is at $rc: main's run publishes it as a pre-release"
  else
    bash scripts/verify-release.sh "$rc" "$commit" release
    moved=yes; [ "$(git rev-parse origin/main)" = "$commit" ] && moved=no
    git tag -a "$tag" -m "$tag, from $rc" "$commit"
    git push -q --atomic origin "$commit:refs/heads/main" "refs/tags/$tag"
    if [ $moved = no ]; then gh workflow run publish.yaml -R "$R" --ref main >/dev/null; say "main was already at $rc: started main's publish run for $tag"
    else say "main is at $tag: main's run publishes it"; fi
    close_done
  fi ;;
*) die "unknown: $cmd" ;;
esac
