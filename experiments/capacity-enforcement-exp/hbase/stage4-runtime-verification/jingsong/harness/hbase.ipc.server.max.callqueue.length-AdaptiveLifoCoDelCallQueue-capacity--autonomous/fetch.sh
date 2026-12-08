#!/usr/bin/env bash
# Stage-4 o41: copy small cluster readings from the node run folder to run1/cluster/<arm>/ on pc63 (written after the
# freeze; not an instrument). Usage: fetch.sh
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity-run1
DST=~/writeup-hbase/s4/o41/run1/cluster
mkdir -p "$DST"
scp -q pc75:"$RF/cluster/cluster-run-*.log" "$DST/" 
for a in instcheck-1 instcheck setup L10 L50 L100 L200 L400 ONLINE PC SC; do
  mkdir -p "$DST/$a"
  ssh pc75 "cd $RF/cluster/out/$a 2>/dev/null && tar cf - --exclude='*.log' --exclude='*.out' --exclude='rs.log.copy' --exclude='histogram-full.txt.gz' --exclude='rs-conf.xml' . 2>/dev/null; cd $RF/cluster/out/$a && tar cf - qfill-*.out 2>/dev/null" | tar xif - -C "$DST/$a" 2>/dev/null
  ssh pc75 "cd $RF/cluster/out/$a 2>/dev/null && grep -hE 'Instantiated|Requested soft limit|HeapByteBufAllocator|ERROR|Exception' rs.log.copy hbase-*-regionserver-*.log 2>/dev/null | cut -c1-400 | sort -u | head -60" > "$DST/$a/rs-log-excerpt.txt"
done
du -sh "$DST"
