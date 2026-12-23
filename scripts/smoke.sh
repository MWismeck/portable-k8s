#!/usr/bin/env bash
set -euo pipefail

base_url="${1:?base url, e.g. http://localhost:8080}"
timeout_seconds="${SMOKE_TIMEOUT:-5}"

for _ in $(seq 1 30); do
  curl -fs "$base_url/healthz" >/dev/null && break
  sleep 1
done

created=$(curl -fsS -w '\n%{http_code}' -X POST "$base_url/orders" \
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
  status=$(curl -fsS "$base_url/orders/$order_id" | jq -r .status)
  if [[ "$status" == "processed" ]]; then
    echo "GET /orders/$order_id -> processed after $(( $(now_ms) - start )) ms"
    exit 0
  fi
  sleep 0.1
done

echo "order $order_id not processed within ${timeout_seconds}s (last status: $status)" >&2
exit 1
