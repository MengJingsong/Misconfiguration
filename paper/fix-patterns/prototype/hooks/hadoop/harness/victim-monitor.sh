#!/bin/bash
# A18 H-B13 victim probe monitor: every P s (30) one line  epoch seq OK|ERR gap_ms
# OK  = at least one new victim container launch was recorded since the previous op (gap_ms = time between the last
#       two launches; about 30 s retry interval + the failure handling time);
# ERR = no new launch since the previous op (gap_ms = time since the last launch).
LOG=${1:?launch log}; P=${2:-30}
seq=0; last=$(wc -l < "$LOG")
while true; do
  sleep $P
  t=$(date +%s%3N); n=$(wc -l < "$LOG")
  l1=$(tail -1 "$LOG" | cut -d' ' -f1); l0=$(tail -2 "$LOG" | head -1 | cut -d' ' -f1)
  if [ "$n" -gt "$last" ]; then r=OK; g=$(( ${l1:-$t} - ${l0:-$t} )); else r=ERR; g=$(( t - ${l1:-$t} )); fi
  printf '%d.%03d %d %s %d\n' $((t / 1000)) $((t % 1000)) $seq $r $g
  seq=$((seq + 1)); last=$n
done
