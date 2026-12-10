#!/usr/bin/env bash
# Copy the harness folder (node0) to the node's run folder. Usage: push.sh
set -euo pipefail
R=/mydata/jingsong-s4-hbase/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent-run1
rsync -a --exclude known-answer --exclude known-answer.tar.xz "$(dirname "$0")/" pc82:"$R/harness/"
ssh pc82 "chmod +x $R/harness/*.sh; ls $R/harness"
