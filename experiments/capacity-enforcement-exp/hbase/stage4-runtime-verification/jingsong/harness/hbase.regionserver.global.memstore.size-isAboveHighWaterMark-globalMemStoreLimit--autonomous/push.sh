#!/usr/bin/env bash
# Copy the harness folder (node0) to the node's run folder. Usage: push.sh
set -euo pipefail
R=/mydata/jingsong-s4-hbase/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit-run1
rsync -a --exclude known-answer "$(dirname "$0")/" pc99:"$R/harness/"
ssh pc99 "chmod +x $R/harness/*.sh; ls $R/harness"
