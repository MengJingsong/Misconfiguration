#!/usr/bin/env bash
# Copy the harness folder (node0) to the node's run folder. Usage: push.sh
set -euo pipefail
R=/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2-run1
rsync -a --exclude known-answer "$(dirname "$0")/" pc72:"$R/harness/"
ssh pc72 "chmod +x $R/harness/*.sh; ls -la $R/harness"
