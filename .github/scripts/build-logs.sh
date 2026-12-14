#!/usr/bin/env bash
# The Release run's own logs, for the rc's draft: every finished job's log, one file each,
# with an index, in one archive.
#
#   GH_REPO=owner/name RUN_ID=<run id> bash .github/scripts/build-logs.sh build-logs.tar.gz
#
# GitHub deletes a run's logs after 90 days; attached to the rc - and so, byte for byte, to
# the release made from it - they stay with the release for good, next to make attest's log
# (make-check.log.gz). The latest attempt of each job is taken, so a re-run job's log
# replaces the failed one's. A log that cannot be fetched fails the script: an archive with a
# hole in it would say less than it seems to.
set -euo pipefail

gh="${GH:-gh}"
out="${1:?usage: build-logs.sh <archive.tar.gz>}"
: "${GH_REPO:?GH_REPO (owner/name) is required}" "${RUN_ID:?RUN_ID is required}"
work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
mkdir "$work/build-logs"

"$gh" api --paginate "repos/$GH_REPO/actions/runs/$RUN_ID/jobs?filter=latest&per_page=100" \
  --jq '.jobs[] | select(.status == "completed") | "\(.id)\t\(.conclusion)\t\(.name)"' > "$work/jobs"

n=0
printf 'file\tresult\tjob\n' > "$work/build-logs/INDEX.tsv"
while IFS=$'\t' read -r id conclusion name; do
  [ -n "$id" ] || continue
  n=$((n + 1))
  slug="$(printf '%s' "$name" | tr -c 'A-Za-z0-9._-' '-' | tr -s '-' | sed 's/^-//; s/-$//')"
  file="$(printf '%02d' "$n")-$slug.log"
  if ! "$gh" api "repos/$GH_REPO/actions/jobs/$id/logs" > "$work/build-logs/$file"; then
    echo "build-logs.sh: could not fetch the log of '$name' (job $id)" >&2
    exit 1
  fi
  printf '%s\t%s\t%s\n' "$file" "$conclusion" "$name" >> "$work/build-logs/INDEX.tsv"
done < "$work/jobs"

[ "$n" -gt 0 ] || { echo "build-logs.sh: run $RUN_ID has no finished jobs" >&2; exit 1; }
tar -C "$work" -czf "$out" build-logs
echo "build-logs.sh: $n job logs in $out"
