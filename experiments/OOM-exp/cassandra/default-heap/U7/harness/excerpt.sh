#!/usr/bin/env bash
# U7 A11: small per-run excerpts (adapted from stage 2's excerpt.sh; paths, the A11 files added). Full logs stay on the node.
# Usage (on the node): excerpt.sh <out dir> [rid ...]
W=/mydata/jingsong-oom/a11-U7/runs; O=$1; shift; mkdir -p $O
cp $W/series-*.log $W/list-*.txt $O/ 2>/dev/null
RIDS="$*"; [ -z "$RIDS" ] && RIDS=$(cd $W && ls -d */ | tr -d /)
for r in $RIDS; do R=$W/$r; [ -e $R/driver.txt ] || continue; mkdir -p $O/$r
  for f in driver.txt client.txt summary.txt settings.txt conf-md5.txt resolved.txt run.meta class-histo.txt threads.txt \
           gcwin.txt gctrend.txt verdict.json load.t0 oom.banner death mark1500 snap-base.json proc-base.json proc-end.json \
           direct-end.json timeline.json histo-*.txt jmx.err monitor.err client.err; do
    for g in $R/$f; do [ -s "$g" ] && cp "$g" $O/$r/; done; done
  grep -E "MaxHeapSize|MaxDirectMemorySize|HeapDumpOnOutOfMemoryError|UseG1GC|AlwaysPreTouch|ParallelGCThreads|ConcGCThreads|G1HeapRegionSize|open files" $R/vm-flags.txt | tr ' ' '\n' | grep -E "MaxHeapSize|MaxDirectMemorySize|HeapDump|UseG1GC|AlwaysPreTouch|ParallelGCThreads|ConcGCThreads|G1HeapRegionSize|open files|Max open" > $O/$r/vm-flags-excerpt.txt 2>/dev/null
  grep -n -E "OutOfMemoryError|Dumping heap|Heap dump file|Executing|ERROR" $R/stdout.txt | cut -c1-400 | head -20 > $O/$r/stdout-endpoint.txt
  grep -h -n -B2 -A30 -F "java.lang.OutOfMemoryError" $R/system.log 2>/dev/null | head -120 > $O/$r/system-oom.txt; [ -s $O/$r/system-oom.txt ] || rm -f $O/$r/system-oom.txt
  grep -h -E "ERROR|WARN" $R/system.log 2>/dev/null | cut -c1-300 | head -40 > $O/$r/system-warn-head.txt
  cat $R/gcA/gc.log* 2>/dev/null | grep -E "Pause Full" | awk 'NR%10==1' > $O/$r/gcA-full-every10.txt
  cat $R/gcA/gc.log* 2>/dev/null | grep -E "Pause" | tail -40 > $O/$r/gcA-pauses-tail.txt
  cat $R/gcA/gc.log* 2>/dev/null | grep -E "Pause" | head -40 > $O/$r/gcA-pauses-head.txt
  awk 'NR==1 || NR%15==0' $R/jmx.csv > $O/$r/jmx-every30s.csv 2>/dev/null
  awk 'NR%15==1' $R/heapinfo.txt 2>/dev/null | cut -c1-300 > $O/$r/heapinfo-every30s.txt
  tail -15 $R/heapinfo.txt 2>/dev/null | cut -c1-300 > $O/$r/heapinfo-tail.txt
  sed -i 's/,ERR//g' $O/$r/summary.txt 2>/dev/null
done
du -sh $O
