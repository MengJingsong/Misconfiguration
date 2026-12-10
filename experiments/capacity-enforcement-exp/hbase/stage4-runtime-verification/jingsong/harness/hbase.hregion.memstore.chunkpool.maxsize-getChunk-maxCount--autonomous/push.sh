#!/usr/bin/env bash
# Copy the harness folder (node0) to the node's run folder. Usage: push.sh
set -euo pipefail
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount-run1
rsync -a --exclude known-answer "$(dirname "$0")/" pc82:"$R/harness/"
ssh pc82 "chmod +x $R/harness/*.sh; ls -la $R/harness"
