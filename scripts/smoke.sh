#!/usr/bin/env bash
set -euo pipefail

namespace="${1:?namespace}"
service="${2:?service}"
port="${SMOKE_PORT:-18080}"
timeout_seconds="${SMOKE_TIMEOUT:-5}"

kubectl -n "$namespace" port-forward "svc/$service" "$port:80" >/dev/null 2>&1 &
pf_pid=$!
trap 'kill "$pf_pid" 2>/dev/null || true' EXIT

for _ in $(seq 1 50); do
  curl -fs "http://127.0.0.1:$port/healthz" >/dev/null && break
  sleep 0.2
done

created=$(curl -fsS -w '\n%{http_code}' -X POST "http://127.0.0.1:$port/orders" \
  -H 'Content-Type: application/json' -d '{"item":"smoke-test","quantity":1}')
code=$(tail -n1 <<<"$created")
body=$(head -n1 <<<"$created")
order_id=$(jq -r .id <<<"$body")
echo "POST /orders -> $code $body"
[[ "$code" == "201" ]] || exit 1

now_ms() { echo $(( $(date +%s%N) / 1000000 )); }
start=$(now_ms)
deadline=$(( start + timeout_seconds * 1000 ))
status=unknown
while (( $(now_ms) < deadline )); do
  status=$(curl -fsS "http://127.0.0.1:$port/orders/$order_id" | jq -r .status)
  if [[ "$status" == "processed" ]]; then
    echo "GET /orders/$order_id -> processed after $(( $(now_ms) - start )) ms"
    exit 0
  fi
  sleep 0.1
done

echo "order $order_id not processed within ${timeout_seconds}s (last status: $status)" >&2
exit 1
