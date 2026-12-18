#!/usr/bin/env bash
# C6 A11 sequence runner (DESIGN.md §5): DT-1, DC-1, DT-2, DT-3, one at a time, each from a clean start; no lifetime starts
# after 01:40 MST 2026-12-18 (stop rule). After each lifetime: analyze.py appended to logs/analyze.jsonl; at the end verdict.py.
# usage: seq.sh <template> <M>     (launched detached: ( setsid nohup bash h/seq.sh T<M> <M> < /dev/null > logs/seq.log 2>&1 & ))
set -u
R=/mydata/jingsong-oom/a11-C6; H=$R/h; T=$1; M=$2
STOP=$(date -d '2026-12-18 01:40 MST' +%s)
cd $R
for spec in "DT-1 T" "DC-1 C" "DT-2 T" "DT-3 T"; do
  set -- $spec; lab=$1; arm=$2
  if [ "$(date +%s)" -ge "$STOP" ]; then echo "$(date +%s) SKIP (after 01:40 MST): $lab"; continue; fi
  echo "$(date +%s) START $lab $arm $T $M"
  python3 -I $H/run.py life $lab $arm $T $M
  echo "$(date +%s) END rc=$? $lab"
  python3 -I $H/analyze.py $R/logs $lab >> $R/logs/analyze.jsonl
done
python3 -I $H/verdict.py $R/logs/analyze.jsonl DT-1 DT-2 DT-3 DC-1 > $R/logs/verdict.json
echo "$(date +%s) SEQ DONE $(cat $R/logs/verdict.json)"
