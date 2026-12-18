#!/usr/bin/env bash
# B12 A11 (copied from R13 A11) (new instrument, V5 at a 31 GiB heap without a dump): nearfail.sh <pid> <run dir> <stopfile> <cassandra log dir> <threshold MiB>
# Every 2 s, look for a "Pause Full" line whose after-GC heap is >= threshold (90 % of MaxHeapSize); the first time, take ONE
# live class histogram (jcmd GC.class_histogram: one more Full GC plus a heap walk) into histo-near.txt; then exit.
PID=$1; R=$2; STOP=$3; L=$4; THR=$5
while kill -0 $PID 2>/dev/null && [ ! -e $STOP ]; do
  hit=$(cat $L/gc.log* 2>/dev/null | grep -E 'GC\([0-9]+\) Pause Full' | sed -E 's/.* ([0-9]+)M->([0-9]+)M\([0-9]+M\).*/\2/' | awk -v t=$THR '$1+0>=t {print; exit}')
  if [ -n "$hit" ]; then
    echo "trigger $(date +%s.%N | cut -c1-14) after_full_MiB=$hit threshold_MiB=$THR" > $R/histo-near.meta
    timeout 900 jcmd $PID GC.class_histogram > $R/histo-near.txt 2>&1
    echo "end $(date +%s.%N | cut -c1-14) rc=$?" >> $R/histo-near.meta
    exit 0
  fi
  sleep 2
done
echo "not triggered (threshold $THR MiB)" > $R/histo-near.meta
