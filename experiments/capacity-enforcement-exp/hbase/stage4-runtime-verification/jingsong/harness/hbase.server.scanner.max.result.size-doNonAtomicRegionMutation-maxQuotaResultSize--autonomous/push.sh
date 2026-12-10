#!/usr/bin/env bash
# Copy the harness folder (node0) to the node's run folder. Usage: push.sh
set -euo pipefail
R=/mydata/jingsong-s4-hbase/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize-run1
rsync -a --exclude known-answer --exclude __pycache__ "$(dirname "$0")/" pc99:"$R/harness/"
ssh pc99 "chmod +x $R/harness/*.sh; ls -la $R/harness"
