#!/usr/bin/env bash
# Stage-4 o55: copy small readings from the node run folder (pc89) to run1/ on pc63. Not an instrument.
# Usage: fetch.sh unit <dst-subdir> <arm...> | cluster <dst-subdir> <arm...>
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes-run1
DST=~/writeup-hbase/s4/o55/run1/${2:?dst}
K=${1:?unit|cluster}; shift 2
mkdir -p "$DST"
case $K in
  unit)
    scp -q pc89:"$RF/unit/unit-run-arm-*.log" "$DST/" 2>/dev/null
    for a in "$@"; do mkdir -p "$DST/$a"
      ssh pc89 "cd $RF/unit/$a && tar cf - cq-lines.txt allocator-lines.txt org.*.txt TEST-*.xml 2>/dev/null" | tar xf - -C "$DST/$a"
      ssh pc89 "cd $RF/unit/$a && zcat *-output.txt.gz | grep -E 'CQ(INFO|RESULT|REJECT)|Exception|ERROR' | cut -c1-500 | head -200" > "$DST/$a/output-excerpt.txt"
    done ;;
  cluster)
    scp -q pc89:"$RF/cluster/cluster-run-arm-*.log" "$DST/" 2>/dev/null
    for a in "$@"; do mkdir -p "$DST/$a"
      ssh pc89 "cd $RF/cluster/out/$a && tar cf - marks.txt samples.txt mem.txt jmx-points.txt cqload-*.out rs-*.txt conf-* shell-create.out mem-*/nmt.txt mem-*/histogram-excerpt.txt 2>/dev/null" | tar xf - -C "$DST/$a"
      ssh pc89 "cd $RF/cluster/out/$a && grep -hE 'callqueue|CallQueueTooBig|buffer allocation|Instantiated default|ERROR|OutOfMemory|HoldPutObserver' rs.log.copy 2>/dev/null | cut -c1-400 | sort -u | head -60" > "$DST/$a/rs-log-excerpt.txt"
    done ;;
esac
du -sh "$DST"
