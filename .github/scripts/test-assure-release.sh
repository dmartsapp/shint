#!/usr/bin/env bash
# Tests for assure-release.sh, with a fake python (the assurance run) and a fake gh.
#
#   bash .github/scripts/test-assure-release.sh
set -uo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
fails=0
pass() { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; fails=$((fails + 1)); }

# The fake assurance run: writes the report FAKE_RESULT says (none for "none") into
# --out, and ends with the status the real one would.
cat > "$work/python" <<'EOF'
#!/usr/bin/env bash
echo "python $*" >> "$FAKE_LOG"
tag="$2"; out="$4"
[ "$FAKE_RESULT" = none ] && exit 2
mkdir -p "$out"
printf '# shint %s - release assurance report\n\n**Result: %s** - something.\n' "$tag" "$FAKE_RESULT" > "$out/shint-$tag-assurance.md"
echo '{}' > "$out/shint-$tag-assurance.json"
[ "$FAKE_RESULT" = PASS ]
EOF
cat > "$work/gh" <<'EOF'
#!/usr/bin/env bash
echo "gh $*" >> "$FAKE_LOG"
[ "$1 $2" = "release view" ] && { echo '{"tagName":"x"}'; exit 0; }
[ "$1 $2" = "release upload" ] && exit 0
exit 3
EOF
chmod +x "$work/python" "$work/gh"

run() {
  rm -rf "$work/log" "$work/out" "$work/output" "$work/summary"
  FAKE_RESULT="$1" FAKE_LOG="$work/log" PYTHON="$work/python" GH="$work/gh" ASSURANCE_OUT="$work/out" \
    GITHUB_OUTPUT="$work/output" GITHUB_STEP_SUMMARY="$work/summary" UPLOAD_EVERY=0 \
    bash "$here/assure-release.sh" "$2" 2>&1
}

out="$(run PASS 4.6.0-rc.5)"; status=$?
if [ $status -eq 0 ] && grep -qx "python $here/assurance.py v4.6.0-rc.5 --out $work/out" "$work/log" \
   && grep -qx "gh release upload v4.6.0-rc.5 $work/out/shint-v4.6.0-rc.5-assurance.md $work/out/shint-v4.6.0-rc.5-assurance.json --clobber" "$work/log"; then
  pass "PASS: it checks the release (v added) and puts both files on it, replacing any there"
else
  fail "PASS: status $status / $out / $(cat "$work/log" 2>/dev/null)"
fi
if grep -qx "result=PASS" "$work/output" && grep -q '^# shint v4.6.0-rc.5 - release assurance report' "$work/summary"; then
  pass "the result is the step's output, and the report is in the job's summary"
else
  fail "output and summary: $(cat "$work/output" "$work/summary" 2>/dev/null)"
fi

out="$(run INCOMPLETE v4.6.0)"; status=$?
if [ $status -eq 0 ] && grep -qx "result=INCOMPLETE" "$work/output" && grep -q 'release upload v4.6.0 ' "$work/log" \
   && [[ "$out" == *"::warning title=Assurance incomplete::"* ]]; then
  pass "INCOMPLETE: a warning; the job passes and the report goes on the release"
else
  fail "INCOMPLETE: status $status / $out"
fi

out="$(run FAIL v4.6.0)"; status=$?
if [ $status -eq 1 ] && grep -qx "result=FAIL" "$work/output" && grep -q 'release upload v4.6.0 ' "$work/log" \
   && [[ "$out" == *"::error title=Assurance FAIL::"* ]]; then
  pass "FAIL: the report still goes on the release, and the job fails"
else
  fail "FAIL: status $status / $out"
fi

out="$(run none v4.6.0)"; status=$?
if [ $status -eq 1 ] && ! grep -q 'release upload' "$work/log" && [[ "$out" == *"wrote no report"* ]]; then
  pass "no report: nothing is uploaded, and the job fails"
else
  fail "no report: status $status / $out"
fi

if ! bash "$here/assure-release.sh" >/dev/null 2>&1; then pass "no tag is refused"; else fail "no tag"; fi

[ "$fails" -eq 0 ] || { echo "$fails failure(s)"; exit 1; }
