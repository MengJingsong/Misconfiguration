#!/usr/bin/env bash
# B3d sampler: every 5 s append to $2: epoch_ms, apparent bytes, allocated bytes, cq4 count, newest cq4 size,
# rolled bytes (all cq4 except the newest), metadata bytes (*.cq4t), newest name, free bytes on /mydata (added 2026-11-25).  Usage: fql-sampler.sh <fqldir> <csv>
D=${1:?dir}; OUT=${2:?csv}
echo "epoch_ms,apparent,allocated,cq4_count,newest_size,rolled_sum,meta_bytes,newest_name,free_mydata" >> "$OUT"
while true; do
  t=$(date +%s%3N)
  if [ -d "$D" ]; then
    ap=$(du -sB1 --apparent-size "$D" 2>/dev/null | cut -f1); al=$(du -sB1 "$D" 2>/dev/null | cut -f1)
    mapfile -t L < <(find "$D" -maxdepth 1 -name '*.cq4' -printf '%f %s\n' 2>/dev/null | sort)
    n=${#L[@]}; newest=0; nn=-; rolled=0
    for ((i=0;i<n;i++)); do s=${L[$i]##* }; if (( i == n-1 )); then newest=$s; nn=${L[$i]%% *}; else rolled=$((rolled+s)); fi; done
    meta=$(find "$D" -maxdepth 1 -name '*.cq4t' -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}')
    fr=$(df -B1 --output=avail /mydata | tail -1 | tr -d ' ')
    echo "$t,$ap,$al,$n,$newest,$rolled,$meta,$nn,$fr" >> "$OUT"
  else
    echo "$t,NA,NA,0,0,0,0,-" >> "$OUT"
  fi
  sleep 5
done
