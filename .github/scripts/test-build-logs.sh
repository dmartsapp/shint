#!/usr/bin/env bash
# Tests for build-logs.sh, with a fake gh.
#
#   bash .github/scripts/test-build-logs.sh
set -uo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
fails=0
pass() { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; fails=$((fails + 1)); }

# The fake gh: three finished jobs and one still running; job 12's log fails when FAIL_JOB=12.
cat > "$work/gh" <<'GH'
#!/usr/bin/env bash
echo "$*" >> "$FAKE_LOG"
case "$*" in
  *"actions/runs/77/jobs?filter=latest"*)
    printf '11\tsuccess\tVerify v9.9.9-rc.1 (stamped)\n12\tfailure\tBuild linux/amd64\n13\tskipped\tDocker Hub image\n' ;;
  *"actions/runs/88/jobs"*) ;;
  *"actions/jobs/"*"/logs")
    id="$(sed 's#.*actions/jobs/\([0-9]*\)/logs#\1#' <<<"$*")"
    [ "$id" != "${FAIL_JOB:-}" ] || exit 1
    echo "log of job $id" ;;
  *) exit 3 ;;
esac
GH
chmod +x "$work/gh"
export GH="$work/gh" GH_REPO=o/r

run() { rm -f "$work/log" "$work/out.tar.gz"; rm -rf "$work/x"; FAKE_LOG="$work/log" bash "$here/build-logs.sh" "$work/out.tar.gz" 2>&1; }

out="$(RUN_ID=77 run)"; rc=$?
mkdir -p "$work/x" && tar -C "$work/x" -xzf "$work/out.tar.gz" 2>/dev/null
if [ $rc -eq 0 ] && [ -f "$work/x/build-logs/01-Verify-v9.9.9-rc.1-stamped.log" ] && [ -f "$work/x/build-logs/02-Build-linux-amd64.log" ] \
   && grep -qx "log of job 12" "$work/x/build-logs/02-Build-linux-amd64.log"; then
  pass "every finished job's log, one file each, named after the job"
else
  fail "the archive: $out / $(ls -R "$work/x" 2>/dev/null)"
fi
if grep -qx "$(printf '02-Build-linux-amd64.log\tfailure\tBuild linux/amd64')" "$work/x/build-logs/INDEX.tsv" 2>/dev/null; then
  pass "the index says each job's result - a failed job's log is kept too"
else
  fail "the index: $(cat "$work/x/build-logs/INDEX.tsv" 2>/dev/null)"
fi
grep -q 'filter=latest' "$work/log" && pass "the latest attempt of each job is taken" || fail "filter=latest: $(cat "$work/log")"
case "$out" in *"3 job logs in"*) pass "and it says how many" ;; *) fail "the output: $out" ;; esac

out="$(RUN_ID=77 FAIL_JOB=12 run)"; rc=$?
if [ $rc -ne 0 ] && [[ "$out" == *"could not fetch the log of 'Build linux/amd64'"* ]] && [ ! -f "$work/out.tar.gz" ]; then
  pass "a log that cannot be fetched fails it, with no archive"
else
  fail "a missing log: rc=$rc $out"
fi

out="$(RUN_ID=88 run)"; rc=$?
[ $rc -ne 0 ] && [[ "$out" == *"no finished jobs"* ]] && pass "a run with no finished jobs is an error" || fail "no jobs: rc=$rc $out"

out="$(RUN_ID= run)"; rc=$?
[ $rc -ne 0 ] && [[ "$out" == *"RUN_ID is required"* ]] && pass "a missing input is an error" || fail "no RUN_ID: rc=$rc $out"

echo
if [ "$fails" = 0 ]; then echo "all passed"; else echo "$fails FAILED"; exit 1; fi
