#!/bin/bash
# A18 probe (DESIGN 5.0, H-B8 and H-B13): NM /ws/v1/node/info every 1 s, a separate process.
# One line per op: epoch seq OK|ERR latency_ms   (epoch = Unix seconds with milliseconds, as ledger.log).
URL=${1:?url}; I=${2:-1}; TO=${3:-5}
seq=0
while true; do
  t0=$(date +%s%3N)
  c=$(curl -s -o /dev/null -m $TO -w '%{http_code}' "$URL")
  t1=$(date +%s%3N)
  if [ "$c" = 200 ]; then r=OK; else r=ERR; fi
  printf '%d.%03d %d %s %d\n' $((t0 / 1000)) $((t0 % 1000)) $seq $r $((t1 - t0))
  seq=$((seq + 1))
  s=$(( I * 1000 - (t1 - t0) )); [ $s -gt 0 ] && sleep $(printf '%d.%03d' $((s / 1000)) $((s % 1000)))
done
