#!/usr/bin/env bash
# Order 79: copy run 1's small evidence from the node to run1/ (node0). Written during run 1; judges nothing.
set -euo pipefail
W=$(cd "$(dirname "$0")/.." && pwd)
R=/mydata/jingsong-s4-hbase/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent-run1
mkdir -p "$W/run1/unit" "$W/run1/cluster"
rsync -a --exclude 'TEST-*.xml' pc82:$R/unit/main/ "$W/run1/unit/"
rsync -a pc82:$R/unit/unit-run-run.log "$W/run1/unit/"
rsync -a --exclude hbase --exclude tmp --exclude zk --exclude pids --exclude 'logs*' --exclude 'conf-base' \
  --include 'conf-rs/' --include 'conf-rs/hbase-site.xml' --exclude 'conf-rs/*' pc82:$R/cluster/main/ "$W/run1/cluster/"
rsync -a pc82:$R/chain/chain.log "$W/run1/chain.log"
gzip -f "$W"/run1/cluster/*/rs.log.copy 2>/dev/null || true
du -sh "$W/run1"
