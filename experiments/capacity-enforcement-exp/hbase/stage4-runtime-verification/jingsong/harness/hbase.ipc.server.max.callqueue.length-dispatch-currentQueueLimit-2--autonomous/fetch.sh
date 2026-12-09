#!/usr/bin/env bash
# Stage-4 o54: copy small cluster readings from the node run folder to run1/cluster/<phase>/ on pc63 (written after the
# freeze; not an instrument). Usage: fetch.sh
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2-run1
DST=~/writeup-hbase/s4/o54/run1/cluster
mkdir -p "$DST"
for f in $(ssh pc99 "ls $RF/cluster/cluster-run-phase-*.log $RF/cluster/cluster-run-all.log"); do
  ssh pc99 "grep -v 'zookeeper\.\|^20..-..-..T' $f | cut -c1-400" > "$DST/$(basename "$f")"
done
for a in D L10 L50 L200 PC ON; do
  mkdir -p "$DST/$a"
  rsync -a --exclude='*.log' --exclude='*.out' --exclude='rs.log.copy' --exclude='histogram-full.txt.gz' --exclude='rs-conf.xml' --exclude='SecurityAuth.audit' "pc99:$RF/cluster/out/$a/" "$DST/$a/" 2>/dev/null
  rsync -a "pc99:$RF/cluster/out/$a/update-*.out" "$DST/$a/" 2>/dev/null
  ssh pc99 "cd $RF/cluster/out/$a 2>/dev/null && grep -v 'zookeeper\.' pe-main.out | grep -E 'Call exception|Finished|Exception|PE exit|tooBig|queue is full' | tail -30 | cut -c1-300" > "$DST/$a/pe-main-excerpt.txt"
  ssh pc99 "cd $RF/cluster/out/$a 2>/dev/null && grep -hE 'Instantiated|Requested soft limit|Reloading the configuration|BufAllocator|SlowPutObserver|ERROR|FATAL' rs.log.copy 2>/dev/null | cut -c1-400 | sort -u | head -60" > "$DST/$a/rs-log-excerpt.txt"
done
du -sh "$DST"
