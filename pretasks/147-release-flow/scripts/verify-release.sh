#!/usr/bin/env bash
# verify-release.sh RC COMMIT prerelease|release [DIR]
#
# What main checks before it publishes, and make release-promote before it moves main. It takes
# nothing on the release branch's word: the proof is the release-ready attestation, signed by
# rc.yaml from this rc's tag, for this commit, on a GitHub-hosted runner, over these exact files.
#
# It refuses: a missing attestation; one from another workflow, ref, commit or runner; a
# predicate that names another repository, rc, commit or run; a stage that did not pass; a
# changed checksum; a missing or an extra file; a file without its provenance or SBOM; a
# version that is not the tag's; an rc whose commit is not on its release branch (a workflow named
# rc.yaml can run from any branch or tag anyone pushes); and, for a release, a Gate 2 that is not
# an approval of the release environment in this rc's own run.
# DIR: check files already downloaded there (the rehearsal's tampering tests).
set -euo pipefail
rc=$1 commit=$2 mode=$3 dir=${4:-}
R=${GH_REPO:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}
WF="$R/.github/workflows/rc.yaml"
TYPE=https://shint.dmarts.app/attestations/release-ready/v1
ok() { printf 'PASS  %s\n' "$*"; }
no() { printf 'FAIL  %s\n' "$*" >&2; exit 1; }
sha() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }
[[ "$rc" =~ ^v([0-9]+\.[0-9]+\.[0-9]+)-rc\.[0-9]+$ ]] || no "$rc is not an rc tag"
version=${BASH_REMATCH[1]}
[[ "$mode" =~ ^(prerelease|release)$ ]] || no "mode is prerelease or release"
if [ -z "$dir" ]; then
  dir=$(mktemp -d)
  gh release download "$rc" -R "$R" -D "$dir" >/dev/null 2>&1 || no "$rc has no draft or release to download"
fi
cd "$dir"
tmp=$(mktemp -d)
common=(-R "$R" --signer-workflow "$WF" --source-ref "refs/tags/$rc" --source-digest "$commit" --deny-self-hosted-runners)

# 0. The commit came through the release branch: the merge gate, the queue, signed commits.
st=$(gh api "repos/$R/compare/$commit...release/v$version" -q .status 2>/dev/null || echo missing)
[[ "$st" =~ ^(identical|ahead)$ ]] || no "${commit:0:7} is not on release/v$version ($st): it did not come through the merge gate"
ok "${commit:0:7} is on release/v$version"

# 1. The release-ready attestation: signer, workflow, repository, ref, commit, runner, subject.
[ -f SHA256SUMS ] || no "SHA256SUMS is missing"
gh attestation verify SHA256SUMS "${common[@]}" --predicate-type "$TYPE" --format json > "$tmp/ready.json" 2>"$tmp/err" ||
  no "no release-ready attestation of these SHA256SUMS signed by $WF at refs/tags/$rc for ${commit:0:7} ($(tail -1 "$tmp/err"))"
jq --arg rc "$rc" '[.[] | select(.verificationResult.statement.predicate.rc == $rc)] | last' "$tmp/ready.json" > "$tmp/one.json"
[ "$(jq -r 'type' "$tmp/one.json")" = object ] || no "no release-ready attestation names $rc"
c() { jq -r ".verificationResult.signature.certificate.$1" "$tmp/one.json"; }
p() { jq -r ".verificationResult.statement.predicate$1" "$tmp/one.json"; }
[ "$(c issuer)" = "https://token.actions.githubusercontent.com" ] || no "signed by another issuer: $(c issuer)"
[ "$(c sourceRepositoryURI)" = "https://github.com/$R" ] || no "signed for another repository: $(c sourceRepositoryURI)"
[ "$(c buildSignerURI)" = "https://github.com/$WF@refs/tags/$rc" ] || no "signed by another workflow: $(c buildSignerURI)"
[ "$(c sourceRepositoryDigest)" = "$commit" ] || no "signed for another commit: $(c sourceRepositoryDigest)"
[ "$(c runnerEnvironment)" = github-hosted ] || no "signed on a $(c runnerEnvironment) runner"
run_uri=$(c runInvocationURI)
[[ "$run_uri" =~ /actions/runs/([0-9]+)/attempts/([0-9]+)$ ]] || no "no run in the signature: $run_uri"
run=${BASH_REMATCH[1]}
ok "release-ready attestation: signed by rc.yaml at $rc, ${commit:0:7}, run $run, GitHub-hosted"
repo_id=$(gh api "repos/$R" -q .id)
[ "$(p .repository)" = "$R" ] && [ "$(p .repository_id)" = "$repo_id" ] || no "the predicate names another repository: $(p .repository) $(p .repository_id)"
[ "$(p .rc)" = "$rc" ] || no "the predicate names another rc: $(p .rc)"
[ "$(p .commit)" = "$commit" ] || no "the predicate names another commit: $(p .commit)"
[ "$(p .run.id)" = "$run" ] || no "the predicate names run $(p .run.id), the signature run $run"
[ "$(p .workflow.ref)" = "$WF@refs/tags/$rc" ] || no "the predicate names another workflow: $(p .workflow.ref)"
[ "$(p .sha256sums)" = "$(sha SHA256SUMS)" ] || no "SHA256SUMS is not the one attested"
ok "predicate: repository $R ($repo_id), $rc, ${commit:0:7}, run $run, SHA256SUMS $(sha SHA256SUMS | cut -c1-12)"
bad=$(p '.stages[] | select(.conclusion != "success") | .name' | tr '\n' ',')
[ -z "$bad" ] || no "stages that did not pass: $bad"
for s in "build and test" "camera-ready draft"; do grep -qx "$s" <<<"$(p '.stages[].name')" || no "stage '$s' is not in the attestation"; done
ok "stages: $(p '.stages[] | "\(.name) \(.conclusion)"' | tr '\n' ',' | sed 's/,$//')"

# 2. The files: exactly what SHA256SUMS lists, unchanged, and what the predicate names.
listed=$(awk '{print $2}' SHA256SUMS | sed 's/^\*//' | sort)
present=$(find . -maxdepth 1 -type f ! -name SHA256SUMS -exec basename {} \; | sort)
missing=$(comm -23 <(echo "$listed") <(echo "$present") | tr '\n' ' ')
extra=$(comm -13 <(echo "$listed") <(echo "$present") | tr '\n' ' ')
[ -z "$missing" ] || no "missing files: $missing"
[ -z "$extra" ] || no "files SHA256SUMS does not list: $extra"
while read -r h f; do f=${f#\*}; [ "$(sha "$f")" = "$h" ] || no "$f changed: its checksum is not SHA256SUMS's"; done < SHA256SUMS
named=$( (p '.artifacts[] | "\(.sha256) \(.name)"'; p '.sboms[] | "\(.sha256) \(.name)"') | sort -k2)
[ "$named" = "$(awk '{n=$2; sub(/^\*/, "", n); print $1, n}' SHA256SUMS | sort -k2)" ] || no "the predicate's files and digests are not SHA256SUMS's"
ok "files: $(echo "$listed" | wc -l | tr -d ' '), none missing, none extra, every checksum and digest matches"

# 3. Each artifact's provenance, and each SBOM's attestation, from the same run.
for f in $(p '.artifacts[].name'); do
  gh attestation verify "$f" "${common[@]}" --format json > "$tmp/prov.json" 2>"$tmp/err" || no "$f: no provenance from $WF at $rc ($(tail -1 "$tmp/err"))"
  jq -e --arg run "$run" 'any(.[]; .verificationResult.signature.certificate.runInvocationURI | test("/runs/" + $run + "/"))' "$tmp/prov.json" >/dev/null || no "$f: its provenance is from another run"
done
ok "provenance: every artifact, from run $run"
for s in $(p '.sboms[].name'); do
  of=$(p ".sboms[] | select(.name==\"$s\") | .describes")
  gh attestation verify "$of" "${common[@]}" --predicate-type https://cyclonedx.org/bom --format json > "$tmp/sbom.json" 2>"$tmp/err" || no "$of: no SBOM attestation ($(tail -1 "$tmp/err"))"
  [ "$(jq -S '.[0].verificationResult.statement.predicate' "$tmp/sbom.json")" = "$(jq -S . "$s")" ] || no "$s is not the SBOM attested for $of"
done
ok "SBOMs: every one attested for its binary, and the same as the file"

# 4. The version the binaries carry.
[ "$(sh toy-linux)" = "toy $version linux" ] || no "toy-linux says '$(sh toy-linux)', not $version"
ok "version: the binaries say $version"

# 5. For a release: Gate 2 approved this rc's own run - not another rc's.
if [ "$mode" = release ]; then
  rj=$(gh api "repos/$R/actions/runs/$run")
  [ "$(jq -r .head_branch <<<"$rj")" = "$rc" ] && [ "$(jq -r .head_sha <<<"$rj")" = "$commit" ] && [ "$(jq -r .path <<<"$rj")" = ".github/workflows/rc.yaml" ] ||
    no "run $run is not $rc's rc run"
  # An approval of the release environment, not a job that merely carries the name.
  by=$(gh api "repos/$R/actions/runs/$run/approvals" -q '[.[] | select(.state=="approved" and any(.environments[]; .name=="release")) | .user.login] | first // empty')
  [ -n "$by" ] || no "Gate 2 has not approved $rc: run $run has no approval of the release environment"
  g2=$(gh api "repos/$R/actions/runs/$run/jobs?filter=latest" -q '[.jobs[] | select(.name=="Gate 2 (prod)")] | first | .conclusion // "missing"')
  [ "$g2" = success ] || no "Gate 2 (prod) did not pass in $rc's run $run ($g2)"
  ok "Gate 2: $by approved the release environment in $rc's own run $run"
fi
echo "verified: $rc (${commit:0:7}) may be published as a $mode"
