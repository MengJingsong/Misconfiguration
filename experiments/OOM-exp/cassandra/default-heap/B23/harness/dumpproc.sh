#!/bin/bash
# B23 A17 (from stage 2's dumpproc.sh; paths): histogram of a run's heap dump with hprofhist.py, then delete it. usage: bash dumpproc.sh <run dir> <keep 0|1>
R=$1; K=$2; H=$(dirname "$(readlink -f "$0")")
for f in "$R"/dump/*.hprof; do
  [ -f "$f" ] || continue
  ls -la "$f" > "$R/logs/hprofhist.txt"
  nice -n 19 python3 -I $H/hprofhist.py "$f" 30 >> "$R/logs/hprofhist.txt" 2>&1
  echo "hprofhist rc=$?" >> "$R/logs/hprofhist.txt"
  if [ "$K" = 1 ]; then echo "kept: $f" >> "$R/logs/hprofhist.txt"; else rm -f "$f"; echo "deleted: $f" >> "$R/logs/hprofhist.txt"; fi
done
touch "$R/logs/hprofhist.done"
