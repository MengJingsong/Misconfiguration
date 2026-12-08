#!/usr/bin/env bash
# Sequencer for the eight cluster runs in the A6 order (added after the freeze, before any cluster reading; runs
# cluster-run.sh unchanged). Stops at the first run that fails to start.
B=/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen-run1
for spec in "A64 64 on" "A16 16 on" "A1024 1024 on" "A4096 4096 on" "C1-16 16 off" "C1-64 64 off" "C1-1024 1024 off" "C1-4096 4096 off"; do
  set -- $spec
  "$B/harness/cluster-run.sh" run "$1" "$2" "$3" > "$B/cluster/run-$1.stdout" 2>&1 < /dev/null || { echo "run $1 failed rc=$?" >> "$B/cluster/cluster-all.log"; exit 1; }
  echo "run $1 done $(date)" >> "$B/cluster/cluster-all.log"
done
echo "all done $(date)" >> "$B/cluster/cluster-all.log"
