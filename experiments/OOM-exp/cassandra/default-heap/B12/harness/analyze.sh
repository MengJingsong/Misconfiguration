#!/usr/bin/env bash
# B12 A11 dump analysis (adapted from stage 2's analyze.sh): analyze.sh <run-id> <key length>
# OOME-initiating thread + byte[K] count/live from the shipped OOM dump, then the dump is DELETED (brief: no 31 GiB dump kept).
# Runs niced on one CPU (taskset -c 39), possibly while the next run loads (stated in DESIGN.md section 5).
W=/mydata/jingsong-oom/a11-B12; R=$W/runs/$1; L=$2
f=$(ls /dev/shm/a11-B12/$1/*.hprof 2>/dev/null | head -1)
[ -z "$f" ] && { echo "no dump" > $R/analyze.txt; exit 0; }
{ echo "== $1 $f $(stat -c %s $f) B $(date +%FT%T)"
  /usr/bin/time -f "oome_thread %e s %M KB" timeout 1800 nice -n 19 taskset -c 39 python3 -I $W/harness/hprof_oome_thread.py $f 16
  /usr/bin/time -f "bigarrays %e s %M KB" timeout 3600 nice -n 19 taskset -c 39 python3 -I $W/harness/bigarrays.py $f $L
  echo "end $(date +%FT%T)"; } > $R/analyze.txt 2>&1
rm -f $f; rmdir /dev/shm/a11-B12/$1 2>/dev/null
echo "dump deleted $(date +%FT%T)" >> $R/analyze.txt
