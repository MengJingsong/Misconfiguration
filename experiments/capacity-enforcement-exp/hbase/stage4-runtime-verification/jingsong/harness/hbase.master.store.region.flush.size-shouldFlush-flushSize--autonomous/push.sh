#!/usr/bin/env bash
# Copy the harness folder (pc63) to the node's run folder. Usage: push.sh
set -euo pipefail
R=/mydata/jingsong-s4-hbase/hbase.master.store.region.flush.size-shouldFlush-flushSize-run1
rsync -a --exclude known-answer "$(dirname "$0")/" pc91:"$R/harness/"
ssh pc91 "chmod +x $R/harness/*.sh; ls -la $R/harness"
