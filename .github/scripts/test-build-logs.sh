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

# The fake gh: three finished jobs; job 12's log fails when FAIL_JOB=12. Like gh 2.107 and
# later, it refuses a log with escape sequences without --allow-escape-sequences, and lists
# the flag in its help - unless OLD_GH=1, an older gh that knows no such flag.
cat > "$work/gh" <<'GH'
#!/usr/bin/env bash
echo "$*" >> "$FAKE_LOG"
if [ "$*" = "api --help" ]; then
  # a long help, like the real one: a reader that stops at the first match gets SIGPIPE
  [ "${OLD_GH:-}" = 1 ] || echo "      --allow-escape-sequences[=true|false]   Allow printing terminal escape sequences"
  for _ in $(seq 1 3000); do echo "      --some-other-flag   more help text to fill the pipe's buffer"; done
  exit 0
fi
if [[ " $* " == *" --allow-escape-sequences "* ]]; then
  [ "${OLD_GH:-}" != 1 ] || { echo "unknown flag: --allow-escape-sequences" >&2; exit 1; }
  set -- "${@/--allow-escape-sequences/}"
  esc=ok
fi
case "$*" in
  *"actions/runs/77/jobs?filter=latest"*)
    printf '11\tsuccess\tVerify v9.9.9-rc.1 (stamped)\n12\tfailure\tBuild linux/amd64\n13\tskipped\tDocker Hub image\n' ;;
  *"actions/runs/88/jobs"*) ;;
  *"actions/jobs/"*"/logs")
    id="$(sed 's#.*actions/jobs/\([0-9]*\)/logs#\1#' <<<"$*")"
    [ "$id" != "${FAIL_JOB:-}" ] || exit 1
    if [ "$id" = "${FLAKY_JOB:-}" ] && [ ! -f "$FAKE_LOG.flaked" ]; then touch "$FAKE_LOG.flaked"; echo "i/o timeout" >&2; exit 1; fi
    [ "$id" != 13 ] || { echo "gh: HTTP 404" >&2; exit 1; }      # skipped: GitHub has no log
    if [ "${OLD_GH:-}" != 1 ] && [ -z "${esc:-}" ]; then
      echo "the response contains terminal escape sequences; pass --allow-escape-sequences to output it anyway" >&2; exit 1
    fi
    printf 'log of job %s\n\033[36;1mcoloured\033[0m\n' "$id" ;;
  *) exit 3 ;;
esac
GH
chmod +x "$work/gh"
export GH="$work/gh" GH_REPO=o/r BUILD_LOGS_WAIT=0

run() { rm -f "$work/log" "$work/log.flaked" "$work/out.tar.gz"; rm -rf "$work/x"; FAKE_LOG="$work/log" bash "$here/build-logs.sh" "$work/out.tar.gz" 2>&1; }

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
if grep -q 'filter=latest' "$work/log"; then pass "the latest attempt of each job is taken"; else fail "filter=latest: $(cat "$work/log")"; fi
case "$out" in *"2 job logs in"*) pass "and it says how many" ;; *) fail "the output: $out" ;; esac
if grep -qx -- "$(printf -- '-\tskipped\tDocker Hub image')" "$work/x/build-logs/INDEX.tsv" && ! grep -q 'jobs/13/logs' "$work/log"; then
  pass "a skipped job, which has no log, is listed in the index and not fetched"
else
  fail "skipped job: $(cat "$work/x/build-logs/INDEX.tsv") / $(cat "$work/log")"
fi

if grep -q -- '--allow-escape-sequences repos/o/r/actions/jobs/12/logs' "$work/log"; then pass "a log with colour codes is fetched as it is (gh 2.107: --allow-escape-sequences)"; else fail "the flag: $(cat "$work/log")"; fi
if grep -q "$(printf '\033')\[36;1mcoloured" "$work/x/build-logs/02-Build-linux-amd64.log"; then pass "and kept byte for byte"; else fail "the colour codes are gone"; fi

out="$(RUN_ID=77 OLD_GH=1 run)"; rc=$?
if [ $rc -eq 0 ] && ! grep -q -- '--allow-escape-sequences repos' "$work/log"; then pass "an older gh, without the flag, is not given it"; else fail "older gh: rc=$rc $out"; fi

out="$(RUN_ID=77 FLAKY_JOB=12 run)"; rc=$?
if [ $rc -eq 0 ] && [ "$(grep -c 'jobs/12/logs' "$work/log")" = 2 ]; then pass "a fetch that fails once is tried again"; else fail "retry: rc=$rc $out"; fi

out="$(RUN_ID=77 FAIL_JOB=12 run)"; rc=$?
if [ $rc -ne 0 ] && [[ "$out" == *"could not fetch the log of 'Build linux/amd64' (job 12), tried 3 times"* ]] && [ ! -f "$work/out.tar.gz" ]; then
  pass "a log that cannot be fetched fails it, with no archive"
else
  fail "a missing log: rc=$rc $out"
fi

out="$(RUN_ID=88 run)"; rc=$?
if [ $rc -ne 0 ] && [[ "$out" == *"no finished jobs"* ]]; then pass "a run with no finished jobs is an error"; else fail "no jobs: rc=$rc $out"; fi

out="$(RUN_ID='' run)"; rc=$?
if [ $rc -ne 0 ] && [[ "$out" == *"RUN_ID is required"* ]]; then pass "a missing input is an error"; else fail "no RUN_ID: rc=$rc $out"; fi

echo
if [ "$fails" = 0 ]; then echo "all passed"; else echo "$fails FAILED"; exit 1; fi
