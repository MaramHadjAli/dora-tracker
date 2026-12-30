#!/usr/bin/env bash
# Usage: record-deployment.sh <service> <env> <sha> <success|failed> <commit_at_iso>
# Needs DORA_URL (e.g. http://localhost:8000) and optionally API_KEY.
set -euo pipefail
curl -sf -X POST "${DORA_URL}/deployments" \
  -H 'content-type: application/json' \
  -H "X-API-Key: ${API_KEY:-}" \
  -d "{\"service\":\"$1\",\"env\":\"$2\",\"sha\":\"$3\",\"status\":\"$4\",\"commit_at\":\"$5\"}"
echo
