#!/usr/bin/env bash
# R13 A11 excerpt.sh <run-id>... : small per-run text excerpt (run on the node; saved locally as run/<run-id>.txt)
W=/mydata/jingsong-oom/a11-R13
for r in "$@"; do
  R=$W/runs/$r
  echo "#### $r  ($R)"
  for f in DONE driver.txt summary.txt oomtime.txt verdict.json histsum-near.json histsum-end.json dump.txt resolved.txt conf-md5.txt histo-near.meta snapshot-base.json proc-end.json direct-end.json; do
    [ -f $R/$f ] && { echo "--- $f"; grep -v "Full GCs" $R/$f | cut -c1-2000; }; done
  [ -f $R/oome-thread.txt ] && { echo "--- oome-thread.txt (head 30)"; head -30 $R/oome-thread.txt; }
  [ -f $R/histo.txt ] && { echo "--- histo.txt (dump)"; head -60 $R/histo.txt; }
  for h in histo-near.txt histo-end.txt; do [ -f $R/$h ] && { echo "--- $h (head 30 + Total)"; head -32 $R/$h; grep '^Total' $R/$h; }; done
  echo "--- threads.txt (epoch ntr held getmut wait clog memt decode verify)"; cat $R/threads.txt
  echo "--- jmx.csv"; cat $R/jmx.csv
  echo "--- gc pauses (gc.log.pauses + gc.log*: unique, Full and Young; first 5, every Full, last 15)"
  cat $R/gc.log* 2>/dev/null | grep -E "GC\([0-9]+\) Pause" | sort -u | sort -t'[' -k3,3 -n > /tmp/a11r13-gc-$r.txt
  head -5 /tmp/a11r13-gc-$r.txt | cut -c1-200; echo "... Full:"; grep "Pause Full" /tmp/a11r13-gc-$r.txt | cut -c1-200 | head -150; echo "... last 15:"; tail -15 /tmp/a11r13-gc-$r.txt | cut -c1-200; rm -f /tmp/a11r13-gc-$r.txt
  echo "--- stdout OOM lines"; grep -E "OutOfMemoryError|Dumping heap|Heap dump file|kill -9|VM limit" $R/stdout.txt | head -8
  echo "--- system.log ERROR lines (first 10)"; grep -h '^ERROR' $R/system.log* 2>/dev/null | head -10 | cut -c1-400
  echo "--- vm flags"; tr ' ' '\n' < $R/vm-flags.txt | grep -E "MaxDirectMemorySize|MaxHeapSize|G1HeapRegionSize|UseG1GC|InitialHeapSize|HeapDumpOnOutOfMemoryError|ParallelGCThreads"; grep -i "open files" $R/vm-flags.txt
  echo "--- completions: status counts"; cat $R/completions-p*.txt | awk '{print $4}' | sort | uniq -c
  echo "--- client: per-process header lines and the last sample"; for c in $R/client-p*.txt; do grep '^#' $c | tr '\n' ' '; echo; tail -1 $c; done | head -80
  echo "--- rss (heapinfo rssanon, every 10th)"; awk 'NR%10==1{print $1, $2}' $R/heapinfo.txt | head -80
done
