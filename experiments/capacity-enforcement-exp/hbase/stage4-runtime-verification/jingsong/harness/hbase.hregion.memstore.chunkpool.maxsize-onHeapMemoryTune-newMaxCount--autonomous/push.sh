#!/usr/bin/env bash
# Copy the harness folder (node0) to the node's run folder. Usage: push.sh
set -euo pipefail
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-run1
rsync -a --exclude known-answer --exclude __pycache__ "$(dirname "$0")/" pc75:"$R/harness/"
ssh pc75 "chmod +x $R/harness/*.sh; ls $R/harness"
