#!/usr/bin/env bash
# Tests for image-binaries.sh:  bash .github/scripts/test-image-binaries.sh
# `check` runs against a stand-in `docker` on PATH that "copies" /shint out of
# an image from a directory per platform, so no Docker is needed.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
script="$here/image-binaries.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
check() { if [ "$2" = 0 ]; then echo "PASS  $1"; else echo "FAIL  $1"; failures=$((failures+1)); fi; }
# 0 when the command given succeeds, 1 when not - check's second argument.
ok() { if "$@"; then echo 0; else echo 1; fi; }
# 0 when the last run failed (rc set by the caller), as a test of an error case.
failed() { ok [ "$rc" -ne 0 ]; }

# What the binaries job hands on for linux, merged: binaries, checksums, SBOMs.
art="$tmp/art"
mkdir "$art"
for arch in amd64 arm64; do
  head -c 4096 /dev/urandom > "$art/shint.linux.$arch"
  echo '{}' > "$art/shint.linux.$arch.cdx.json"
done
bash "$here/write-checksums.sh" "$art" >/dev/null

# --- prepare ---------------------------------------------------------------
bash "$script" prepare "$art" "$tmp/ctx" > "$tmp/out.txt" 2>&1
check "prepare runs"                                "$?"
check "shint.linux.amd64 in the context"           "$(ok cmp -s "$art/shint.linux.amd64" "$tmp/ctx/shint.linux.amd64")"
check "shint.linux.arm64 in the context"           "$(ok cmp -s "$art/shint.linux.arm64" "$tmp/ctx/shint.linux.arm64")"
check "nothing else in the context"                 "$(ok [ "$(find "$tmp/ctx" -type f | wc -l | tr -d ' ')" = 2 ])"

cp -R "$art" "$tmp/bad"
echo tampered >> "$tmp/bad/shint.linux.arm64"
bash "$script" prepare "$tmp/bad" "$tmp/ctx-bad" > "$tmp/out.txt" 2>&1; rc=$?
check "a binary not matching its checksum fails"    "$(failed)"
check "...naming it"                                "$(ok grep -q 'shint.linux.arm64 does not match' "$tmp/out.txt")"

cp -R "$art" "$tmp/gone"
rm "$tmp/gone/shint.linux.amd64.sha256"
bash "$script" prepare "$tmp/gone" "$tmp/ctx-gone" > "$tmp/out.txt" 2>&1; rc=$?
check "a missing checksum fails"                    "$(failed)"
check "...naming it"                                "$(ok grep -q 'missing .*shint.linux.amd64.sha256' "$tmp/out.txt")"

# --- check -----------------------------------------------------------------
# The stand-in docker: `buildx imagetools inspect --raw <ref>` prints an index
# with an amd64 and an arm64 manifest (sha256:aaa... and sha256:bbb...; arm64
# left out when NO_ARM64 is set) and an attestation manifest, `pull` does
# nothing, `create --platform linux/<arch> <ref>` prints an id, `cp
# <id>:/shint <dest>` copies $IMAGES/<arch>/shint, and `rm` does nothing. It
# records the refs it was asked to create.
mkdir -p "$tmp/path" "$tmp/images/amd64" "$tmp/images/arm64"
cat > "$tmp/path/docker" <<'EOF'
#!/usr/bin/env bash
amd='{"digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","platform":{"os":"linux","architecture":"amd64"}},'
arm='{"digest":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","platform":{"os":"linux","architecture":"arm64"}},'
att='{"digest":"sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc","platform":{"os":"unknown","architecture":"unknown"}}'
[ -n "${NO_ARM64:-}" ] && arm=''
case "$1" in
  buildx) echo "{\"manifests\":[$amd$arm$att]}" ;;
  pull)   ;;
  create) echo "$3 $4" >> "$IMAGES/refs"; echo "${3#linux/}" ;;
  cp)     cp "$IMAGES/${2%%:*}/shint" "$3" ;;
  rm)     ;;
  *)      exit 1 ;;
esac
EOF
chmod +x "$tmp/path/docker"
cp "$art/shint.linux.amd64" "$tmp/images/amd64/shint"
cp "$art/shint.linux.arm64" "$tmp/images/arm64/shint"

digest="sha256:$(printf '%064d' 0)"
IMAGES="$tmp/images" PATH="$tmp/path:$PATH" bash "$script" check ghcr.io/o/shint "$digest" "$art" > "$tmp/out.txt" 2>&1
check "check passes when the images hold the release binaries" "$?"
check "...taking linux/amd64 by its own digest"     "$(ok grep -qx "linux/amd64 ghcr.io/o/shint@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" "$tmp/images/refs")"
check "...and linux/arm64 by its own"               "$(ok grep -qx "linux/arm64 ghcr.io/o/shint@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb" "$tmp/images/refs")"

NO_ARM64=1 IMAGES="$tmp/images" PATH="$tmp/path:$PATH" bash "$script" check ghcr.io/o/shint "$digest" "$art" > "$tmp/out.txt" 2>&1; rc=$?
check "an index without linux/arm64 fails"           "$(failed)"
check "...naming it"                                 "$(ok grep -q 'has no linux/arm64 image' "$tmp/out.txt")"

head -c 4096 /dev/urandom > "$tmp/images/arm64/shint"
IMAGES="$tmp/images" PATH="$tmp/path:$PATH" bash "$script" check ghcr.io/o/shint "$digest" "$art" > "$tmp/out.txt" 2>&1; rc=$?
check "check fails when an image holds other bytes"  "$(failed)"
check "...naming the platform"                       "$(ok grep -q 'linux/arm64 image: /shint is' "$tmp/out.txt")"

echo "not a checksum" > "$tmp/bad/shint.linux.amd64.sha256"
IMAGES="$tmp/images" PATH="$tmp/path:$PATH" bash "$script" check ghcr.io/o/shint "$digest" "$tmp/bad" > "$tmp/out.txt" 2>&1; rc=$?
check "a malformed checksum file fails"              "$(failed)"

# --- usage -----------------------------------------------------------------
bash "$script" >/dev/null 2>&1; rc=$?
check "no subcommand is an error"                    "$(failed)"
bash "$script" prepare "$art" >/dev/null 2>&1; rc=$?
check "a missing argument is an error"               "$(failed)"

echo
if [ "$failures" = 0 ]; then echo "all passed"; else echo "$failures FAILED"; exit 1; fi
