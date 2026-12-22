#!/usr/bin/env bash
# gate.sh RUN_ID approved|rejected [COMMENT]: answer a run's pending environment approval.
set -euo pipefail
R=${R:-dmartsapp/release-flow-rehearsal}; run=$1 state=$2 c=${3:-rehearsal}
ids=$(gh api "repos/$R/actions/runs/$run/pending_deployments" -q '[.[].environment.id]')
[ "$ids" != "[]" ] || { echo "run $run: nothing pending"; exit 1; }
jq -n --argjson ids "$ids" --arg s "$state" --arg c "$c" '{environment_ids: $ids, state: $s, comment: $c}' |
  gh api -X POST "repos/$R/actions/runs/$run/pending_deployments" --input - -q '"run '"$run"': \(.[0].environment) '"$state"'"' 2>/dev/null || true
gh api "repos/$R/actions/runs/$run/pending_deployments" -q 'length' | sed 's/^/still pending: /'
