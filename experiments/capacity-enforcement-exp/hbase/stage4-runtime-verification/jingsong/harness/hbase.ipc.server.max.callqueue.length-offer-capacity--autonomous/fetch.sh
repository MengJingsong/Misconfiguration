#!/usr/bin/env bash
# Stage-4 o42: copy small readings from the node run folder to run1/ on pc63 (written after the freeze; not an instrument).
# Usage: fetch.sh unit | cluster
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-run1
DST=~/writeup-hbase/s4/o42/run1
case ${1:?unit|cluster} in
  unit)
    mkdir -p "$DST/unit"
    ssh pc75 "cd $RF/unit && tar cf - unit-run-run.log lines-*.txt org.*.txt TEST-*.xml mvn-*.log 2>/dev/null" | tar xf - -C "$DST/unit"
    ssh pc75 "cd $RF/unit && grep -hE 'O42-|Tests run|ERROR|Exception' *TestCallQueueLengthCap-output.txt | cut -c1-400 | head -300" > "$DST/unit/output-excerpt.txt"
    gzip -f "$DST/unit"/mvn-*.log ;;
  cluster)
    mkdir -p "$DST/cluster"
    scp -q pc75:"$RF/cluster/cluster-run-*.log" "$DST/cluster/"
    for a in L10 L50 L300 L600 R300 R50 ONLINE PC NH FIFO; do
      mkdir -p "$DST/cluster/$a"
      ssh pc75 "cd $RF/cluster/out/$a 2>/dev/null && tar cf - --exclude='*.log' --exclude='*.out' --exclude='rs.log.copy' --exclude='histogram-full.txt.gz' --exclude='rs-conf.xml' . 2>/dev/null; cd $RF/cluster/out/$a && tar cf - qfill-*.out 2>/dev/null" | tar xif - -C "$DST/cluster/$a" 2>/dev/null
      ssh pc75 "cd $RF/cluster/out/$a 2>/dev/null && grep -hE 'Instantiated|Requested soft limit|UnpooledByteBufAllocator|Reloading the configuration|callqueue.size too small|ERROR|OutOfMemory' rs.log.copy 2>/dev/null | cut -c1-400 | sort -u | head -60" > "$DST/cluster/$a/rs-log-excerpt.txt"
    done ;;
esac
du -sh "$DST"
