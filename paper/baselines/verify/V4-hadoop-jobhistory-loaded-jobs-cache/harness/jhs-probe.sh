#!/bin/bash
# V4 victim probe (user bob): every 1 s GET /info, every 10 s GET the job list (partial jobs only; never opens a job).
# Line: epoch_ms kind http_code latency_s
URL=$1; n=0
while true; do
  t=$(date +%s%3N)
  o=$(curl -s -m 10 -o /dev/null -w '%{http_code} %{time_total}' "$URL/info?user.name=bob"); echo "$t info $o"
  if [ $((n % 10)) = 0 ]; then
    t=$(date +%s%3N)
    o=$(curl -s -m 10 -o /dev/null -w '%{http_code} %{time_total}' "$URL/mapreduce/jobs?limit=20&user.name=bob"); echo "$t list $o"
  fi
  n=$((n+1)); sleep 1
done
