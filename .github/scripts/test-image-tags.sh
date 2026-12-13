#!/usr/bin/env bash
# Tests for image-tags.sh:  bash .github/scripts/test-image-tags.sh
# A stand-in `docker` on PATH keeps tags in a directory: `buildx imagetools
# create -t a -t b src@digest` records each tag as pointing at the digest (or at
# $WRONG when that is set), `buildx imagetools inspect ref` prints its Digest and
# then a long Manifests section, failing if nobody reads it, as docker does.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
script="$here/image-tags.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
check() { if [ "$2" = 0 ]; then echo "PASS  $1"; else echo "FAIL  $1"; failures=$((failures+1)); fi; }
ok() { if "$@"; then echo 0; else echo 1; fi; }
failed() { ok [ "$rc" -ne 0 ]; }

mkdir -p "$tmp/path" "$tmp/tags"
cat > "$tmp/path/docker" <<'EOF'
#!/usr/bin/env bash
[ "$1 $2" = "buildx imagetools" ] || exit 1
case "$3" in
  create)
    [ -n "${FAIL_CREATE:-}" ] && exit 255
    shift 3; tags=()
    while [ "$1" = "-t" ]; do tags+=("$2"); shift 2; done
    d="${1#*@}"; [ -n "${WRONG:-}" ] && d="$WRONG"
    for t in "${tags[@]}"; do echo "$d" > "$TAGS/$(echo "$t" | tr '/:' '__')"; done
    echo "$1" >> "$TAGS/sources" ;;
  inspect)
    [ -n "${FAIL_INSPECT:-}" ] && exit 255
    f="$TAGS/$(echo "$4" | tr '/:' '__')"; [ -f "$f" ] || exit 1
    echo "Name:      $4"; echo "MediaType: application/vnd.oci.image.index.v1+json"; echo "Digest:    $(cat "$f")"
    # the real output goes on - the manifests, the attestations - past a pipe's buffer: a
    # reader that stops at Digest makes this write fail (the 2026-12-12 rehearsal's exit 255)
    echo; echo "Manifests:"
    for i in $(seq 1 4000); do echo "  Name:        $4@sha256:$(printf '%064d' "$i")" || exit 255; echo "  Platform:    linux/amd64" || exit 255; done ;;
esac
EOF
chmod +x "$tmp/path/docker"

d="sha256:$(printf 'a%.0s' {1..64})"
TAGS="$tmp/tags" PATH="$tmp/path:$PATH" bash "$script" ghcr.io/o/shint "$d" v4.6.0 4.6.0 4.6 4 latest > "$tmp/out.txt" 2>&1
check "tags the digest"                         "$?"
check "...from the pushed digest, nothing else" "$(ok grep -qx "ghcr.io/o/shint@$d" "$tmp/tags/sources")"
check "...every tag"                            "$(ok [ "$(grep -c " -> $d" "$tmp/out.txt")" = 5 ])"
check "...latest included"                      "$(ok grep -q "ghcr.io/o/shint:latest -> $d" "$tmp/out.txt")"

rm -f "$tmp/tags"/*
WRONG="sha256:$(printf 'b%.0s' {1..64})" TAGS="$tmp/tags" PATH="$tmp/path:$PATH" bash "$script" ghcr.io/o/shint "$d" v4.6.0 > "$tmp/out.txt" 2>&1; rc=$?
check "a tag on another digest fails"           "$(failed)"
check "...naming it"                            "$(ok grep -q "ghcr.io/o/shint:v4.6.0 is sha256:bbbb" "$tmp/out.txt")"

rm -f "$tmp/tags"/*
FAIL_CREATE=1 TAGS="$tmp/tags" PATH="$tmp/path:$PATH" bash "$script" ghcr.io/o/shint "$d" v4.6.0 > "$tmp/out.txt" 2>&1; rc=$?
r=1; [ "$rc" = 1 ] && grep -q "imagetools create failed" "$tmp/out.txt" && r=0
check "a failed create fails, saying so"        "$r"
FAIL_INSPECT=1 TAGS="$tmp/tags" PATH="$tmp/path:$PATH" bash "$script" ghcr.io/o/shint "$d" v4.6.0 > "$tmp/out.txt" 2>&1; rc=$?
r=1; [ "$rc" = 1 ] && grep -q "cannot inspect ghcr.io/o/shint:v4.6.0" "$tmp/out.txt" && r=0
check "a failed inspect fails, saying so"       "$r"

TAGS="$tmp/tags" PATH="$tmp/path:$PATH" bash "$script" ghcr.io/o/shint "latest" v4.6.0 >/dev/null 2>&1; rc=$?
check "a digest that is not sha256 is refused"  "$(failed)"
TAGS="$tmp/tags" PATH="$tmp/path:$PATH" bash "$script" ghcr.io/o/shint "$d" 'bad tag' >/dev/null 2>&1; rc=$?
check "an invalid tag is refused"               "$(failed)"
TAGS="$tmp/tags" PATH="$tmp/path:$PATH" bash "$script" ghcr.io/o/shint "$d" >/dev/null 2>&1; rc=$?
check "no tags is an error"                     "$(failed)"

echo
if [ "$failures" = 0 ]; then echo "all passed"; else echo "$failures FAILED"; exit 1; fi
