#!/usr/bin/env bash
# Copy the harness folder (node0) to the node's run folder. Usage: push.sh
set -euo pipefail
R=/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-run1
rsync -a --exclude known-answer --exclude '*.tar.xz' "$(dirname "$0")/" pc99:"$R/harness/"
ssh pc99 "chmod +x $R/harness/*.sh; ls $R/harness"
