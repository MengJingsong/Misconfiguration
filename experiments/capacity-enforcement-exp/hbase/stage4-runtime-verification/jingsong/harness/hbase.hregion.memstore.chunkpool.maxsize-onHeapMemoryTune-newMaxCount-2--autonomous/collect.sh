#!/usr/bin/env bash
# Order 70: copy run 1's small cluster evidence (per arm) from the node to run1/cluster/ (node0). Usage: collect.sh
set -euo pipefail
W=$(cd "$(dirname "$0")/.." && pwd)
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2-run1
mkdir -p "$W/run1/cluster"
rsync -a --exclude data --exclude tmp --exclude zk --exclude logs --exclude pids pc82:$R/cluster/main/ "$W/run1/cluster/"
rsync -a pc82:$R/chain/chain.log "$W/run1/chain.log"
du -sh "$W/run1"
