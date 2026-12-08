#!/bin/bash
# B30 (from S1) small per-run excerpts for the case folder's logs/ (adapted from B9). Usage: excerpt.sh <run>...
# Writes /mydata/jingsong-oom/B30/excerpts/<run>/ (no dumps, no full GC/NN logs).
BASE=/mydata/jingsong-oom/B30
for RUN in "$@"; do
  R=$BASE/runs/$RUN; X=$BASE/excerpts/$RUN; mkdir -p $X
  for f in run.log endpoint.txt gcstw.txt summary.txt getconf.txt env.txt vmflags.txt cmdline.txt conf-diff.txt hdfs-jar.sha maps.txt r0b-scan.txt safemode.log oom-first.txt overlap.log oome-thread.txt gcstw-fixed.txt; do
    [ -e $R/$f ] && head -c 20000 $R/$f > $X/$f; done
  for h in $R/histo-*.txt; do case $h in *histo-b-[0-9]*) continue;; esac; [ -e $h ] && head -32 $h > $X/$(basename $h); done
  for a in $R/attack-*.jsonl; do [ -e $a ] && { head -30 $a; echo "..."; grep -v '"ev":"call"' $a | tail -30; grep -E '"exc"|"ok":false' $a | head -20; tail -15 $a; } | cut -c1-500 > $X/$(basename $a); done
  awk 'NR%10==1' $R/sampler.log > $X/sampler-every10s.txt
  awk '$3!="OK" || NR%10==1' $R/probe.log | head -400 | cut -c1-300 > $X/probe-every10th-and-failures.txt
  [ -e $R/jstat.log ] && awk 'NR==1 || NR%10==2' $R/jstat.log | head -300 > $X/jstat-every10s.txt
  [ -e $R/overlap.log ] && cp $R/overlap.log $X/overlap.log
  grep -E 'Full GC' $R/gc.log | tail -8 | cut -c1-400 > $X/gc-fullgc-tail.txt
  NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log 2>/dev/null); NNOUT=${NNLOG%.log}.out
  [ -n "$NNLOG" ] && grep -n -E 'OutOfMemoryError|Bug in read selector|Exiting with status|Out of Memory in server select|DIAG-I1|Error serializing|Large response size|read lock held|Exception in thread' $NNLOG | cut -c1-300 | head -150 > $X/namenode-markers.txt
  [ -e "$NNOUT" ] && grep -E 'Exception in thread|OutOfMemoryError|Dumping heap|Heap dump file' $NNOUT | cut -c1-260 | head -60 > $X/namenode-out-errors.txt
  for t in threads-endpoint.txt threads-attackend.txt threads-end.txt; do
    [ -e $R/$t ] && { echo "summary: $(python3 -I $BASE/harness/jsum.py - < $R/$t)";
      grep -A8 '^"IPC Server handler' $R/$t | grep -E '^"IPC|^\s+at ' | grep -v -E 'Unsafe.park|LockSupport|AbstractQueued|LinkedBlockingQueue|CallQueueManager' | cut -c1-160 | head -80; } > $X/$t; done
done
