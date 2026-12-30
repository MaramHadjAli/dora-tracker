#!/usr/bin/env bash
# Chaos demo: kill one random pod every few seconds while probing the service.
# Kubernetes should replace pods and the probe should keep answering (2+ replicas).
set -u
URL="${URL:-http://localhost:18080/health}"
for i in $(seq 1 10); do
  pod=$(kubectl -n dora get pods -l app=dora-tracker -o name | shuf -n1)
  echo "[$i] deleting $pod"
  kubectl -n dora delete "$pod" --wait=false >/dev/null
  for j in 1 2 3 4 5; do
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "$URL" || true)
    echo "    probe -> HTTP $code"
    sleep 1
  done
done
kubectl -n dora get pods
