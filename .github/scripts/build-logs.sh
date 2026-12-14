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
#
# A job's log is full of terminal colour codes, and gh 2.107 and later refuse to print
# output with escape sequences unless told to (--allow-escape-sequences) - which is what
# failed v4.6.0-rc.2's run. Older gh has no such flag and prints the log as it is, so
# the flag is passed only where gh knows it.
set -euo pipefail

gh="${GH:-gh}"
out="${1:?usage: build-logs.sh <archive.tar.gz>}"
: "${GH_REPO:?GH_REPO (owner/name) is required}" "${RUN_ID:?RUN_ID is required}"
work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
mkdir "$work/build-logs"
raw=()
# (Read whole, then searched: `gh ... | grep -q` under pipefail is false when grep stops early.)
help="$("$gh" api --help 2>&1 || true)"
case "$help" in *--allow-escape-sequences*) raw=(--allow-escape-sequences) ;; esac

"$gh" api --paginate "repos/$GH_REPO/actions/runs/$RUN_ID/jobs?filter=latest&per_page=100" \
  --jq '.jobs[] | select(.status == "completed") | "\(.id)\t\(.conclusion)\t\(.name)"' > "$work/jobs"

n=0
printf 'file\tresult\tjob\n' > "$work/build-logs/INDEX.tsv"
while IFS=$'\t' read -r id conclusion name; do
  [ -n "$id" ] || continue
  if [ "$conclusion" = skipped ]; then      # a skipped job never ran, and has no log
    printf -- '-\t%s\t%s\n' "$conclusion" "$name" >> "$work/build-logs/INDEX.tsv"
    continue
  fi
  n=$((n + 1))
  slug="$(printf '%s' "$name" | tr -c 'A-Za-z0-9._-' '-' | tr -s '-' | sed 's/^-//; s/-$//')"
  file="$(printf '%02d' "$n")-$slug.log"
  # Three tries, a few seconds apart: one network blip must not keep Gate 1 shut.
  got=""
  for try in 1 2 3; do
    if "$gh" api ${raw[@]+"${raw[@]}"} "repos/$GH_REPO/actions/jobs/$id/logs" > "$work/build-logs/$file"; then got=1; break; fi
    [ "$try" = 3 ] || sleep "${BUILD_LOGS_WAIT:-5}"
  done
  if [ -z "$got" ]; then
    echo "build-logs.sh: could not fetch the log of '$name' (job $id), tried 3 times" >&2
    exit 1
  fi
  printf '%s\t%s\t%s\n' "$file" "$conclusion" "$name" >> "$work/build-logs/INDEX.tsv"
done < "$work/jobs"

[ "$n" -gt 0 ] || { echo "build-logs.sh: run $RUN_ID has no finished jobs" >&2; exit 1; }
tar -C "$work" -czf "$out" build-logs
echo "build-logs.sh: $n job logs in $out"
