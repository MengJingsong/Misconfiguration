#!/usr/bin/env bash
# Stage-4 o56 run 1: unit tier, then cluster tier, one after the other (never overlapping). Runs ON pc72.
R=/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-2-run1
echo "=== run-chain start $(date '+%F %T %Z') epoch $(date +%s)"
"$R/harness/unit/unit-run.sh" run
echo "=== unit done $(date '+%F %T %Z') epoch $(date +%s); java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
"$R/harness/cluster/cluster-run.sh" run
echo "=== run-chain end $(date '+%F %T %Z') epoch $(date +%s)"
