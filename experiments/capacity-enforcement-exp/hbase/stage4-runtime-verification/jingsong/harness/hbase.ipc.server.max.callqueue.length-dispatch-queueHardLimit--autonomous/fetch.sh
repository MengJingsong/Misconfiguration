#!/usr/bin/env bash
# Stage-4 o43: copy small cluster readings from the node run folder to run1/cluster/<start>/ on pc63 (written after the
# freeze; not an instrument). Usage: fetch.sh
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit-run1
DST=~/writeup-hbase/s4/o43/run1/cluster
mkdir -p "$DST"
for f in $(ssh pc99 "ls $RF/cluster/cluster-run-cluster-*.log $RF/cluster/cluster-run-all.log"); do
  ssh pc99 "grep -v '+ javac\|zookeeper.ZooKeeper\|zookeeper.ClientCnxn\|^20..-..-..T' $f | cut -c1-400" > "$DST/$(basename "$f")"
done
for a in L10 L100 L250 L400 PC SC; do
  mkdir -p "$DST/$a"
  ssh pc99 "cd $RF/cluster/out/$a 2>/dev/null && tar cf - --exclude='*.log' --exclude='*.out' --exclude='rs.log.copy' --exclude='histogram-full.txt.gz' --exclude='rs-conf.xml' --exclude='SecurityAuth.audit' . 2>/dev/null; cd $RF/cluster/out/$a && tar cf - cq-*.out shell-*.out 2>/dev/null" | tar xif - -C "$DST/$a" 2>/dev/null
  ssh pc99 "cd $RF/cluster/out/$a 2>/dev/null && grep -hE 'Instantiated|Requested soft limit|Reloading the configuration|HeapByteBufAllocator|ERROR|Exception' rs.log.copy 2>/dev/null | cut -c1-400 | sort -u | head -80" > "$DST/$a/rs-log-excerpt.txt"
done
du -sh "$DST"
