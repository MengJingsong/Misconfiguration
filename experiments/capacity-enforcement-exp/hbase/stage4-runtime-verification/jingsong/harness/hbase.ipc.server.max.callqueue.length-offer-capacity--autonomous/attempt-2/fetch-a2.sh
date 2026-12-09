#!/usr/bin/env bash
# Stage-4 o42 attempt 2: copy small readings from the node run folder to run-a2/ on pc63 (not an instrument).
# Usage: fetch-a2.sh ic | main
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-attempt2
DST=~/writeup-hbase/s4/o42a2/run-a2
case ${1:?ic|main} in
  ic) SUB=out-ic; LD=prefreeze-ic; ARMS="IC20 IC40 ICR20 ICR260 ICONLINE ICPC ICNH ICFIFO" ;;
  main) SUB=out; LD=cluster; ARMS="L10 L50 L300 L600 R300 R50 ONLINE PC NH FIFO" ;;
esac
mkdir -p "$DST/$LD"
for a in $ARMS; do
  mkdir -p "$DST/$LD/$a"
  ssh pc82 "cd $RF/cluster/$SUB/$a 2>/dev/null && tar cf - --exclude='*.log' --exclude='rs.log.copy' --exclude='histogram-full.txt.gz' --exclude='rs-conf.xml' --exclude='SecurityAuth.audit' . 2>/dev/null" | tar xf - -C "$DST/$LD/$a" 2>/dev/null
  ssh pc82 "cd $RF/cluster/$SUB/$a 2>/dev/null && grep -hE 'Instantiated|Requested soft limit|UnpooledByteBufAllocator|Reloading the configuration|callqueue.size too small|too many items queued|ERROR|OutOfMemory' rs.log.copy 2>/dev/null | cut -c1-400 | sort -u | head -60" > "$DST/$LD/$a/rs-log-excerpt.txt"
done
du -sh "$DST"
