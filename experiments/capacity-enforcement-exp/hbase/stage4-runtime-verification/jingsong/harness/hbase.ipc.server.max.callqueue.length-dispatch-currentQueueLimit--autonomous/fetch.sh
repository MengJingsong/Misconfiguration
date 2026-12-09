#!/usr/bin/env bash
# Stage-4 o52: copy small cluster readings from the node run folder to <dst>/<start>/ on pc63 (not an instrument).
# Usage: fetch.sh <dst dir> <start>...   e.g. fetch.sh ~/writeup-hbase/s4/o52/run1/cluster L10 L50 U100 L200 PC SC
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-run1
DST=${1:?dst}; shift
mkdir -p "$DST"
for a in "$@"; do
  mkdir -p "$DST/$a"
  ssh pc75 "cd $RF/cluster/out/$a 2>/dev/null && tar cf - --exclude='*.log' --exclude='*.out' --exclude='rs.log.copy' --exclude='histogram-full.txt.gz' --exclude='rs-conf.xml' --exclude='SecurityAuth.audit' --exclude='gc-rs.log*' . 2>/dev/null" | tar xf - -C "$DST/$a" 2>/dev/null
  ssh pc75 "cd $RF/cluster/out/$a 2>/dev/null && tar cf - cq-*.out shell-*.out 2>/dev/null" | tar xf - -C "$DST/$a" 2>/dev/null
  ssh pc75 "cd $RF/cluster/out/$a 2>/dev/null && grep -hE 'Instantiated|Requested soft limit|Reloading the configuration|Creating org.apache.hadoop.hbase.ipc|reader\(s\)|ERROR|Exception' rs.log.copy 2>/dev/null | cut -c1-400 | sort -u | head -80" > "$DST/$a/rs-log-excerpt.txt"
done
du -sh "$DST"
