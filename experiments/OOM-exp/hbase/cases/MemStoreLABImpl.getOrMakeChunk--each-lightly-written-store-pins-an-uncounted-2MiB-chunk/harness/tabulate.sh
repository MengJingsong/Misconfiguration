#!/bin/bash
# One line per run (on pc72): base/post/final OnheapChunk and live bytes, JMX K, alive, write time, victim, flushes.
cd /mydata/jingsong-oom-hbase/S8/runs
for r in "$@"; do
  g() { grep -E "^$1 " $r/run.log | head -1; }
  oc() { echo "$1" | grep -oE "OnheapChunk=[0-9]+" | cut -d= -f2; }
  lv() { echo "$1" | grep -oE "total\(n,bytes\)=\[[0-9]+ [0-9]+" | grep -oE "[0-9]+$"; }
  k() { echo "$1" | grep -oE "flushQ\)=\[[0-9]+" | grep -oE "[0-9]+$"; }
  B=$(g BASE); P=$(g POSTWRITE); F=$(g FINAL)
  echo "$r base=$(oc "$B")/$(lv "$B")/K$(k "$B") post=$(oc "$P")/$(lv "$P")/K$(k "$P") final=$(oc "$F")/$(lv "$F")/K$(k "$F") $(grep -oE "RS alive at end[^,]*, [0-9]+ s after write end|RS dead.*" $r/run.log | head -1) | $(grep -E '^writer: first' $r/summary.txt | sed 's/writer: //') | $(grep -E '^victim write' $r/summary.txt | sed 's/victim write: //') | maxK=$(grep -oE '"memStoreHeapSize": [0-9]+' $r/summary.txt | head -1 | grep -oE '[0-9]+$') rss=$(grep -oE 'peakRSS=[0-9.]+' $r/summary.txt | cut -d= -f2) | $(python3 ../harness/flushes.py $(ls $r/logs/hbase-*-regionserver-*.log) | head -1 | cut -c1-110) | $(python3 ../harness/flushes.py $(ls $r/logs/hbase-*-regionserver-*.log) | tail -1 | cut -c1-150) | $(grep -oE "Allocation Failure" $(ls -S $r/logs/gc-rs-*.log | head -1) | wc -l) AF-GCs"
done
