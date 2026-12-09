#!/usr/bin/env bash
# Stage-4 o54 run 1: unit tier, then the cluster tier (all phases), one after the other (never overlapping).
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2-run1
echo "=== chain start $(date '+%F %T %Z') epoch $(date +%s)"
"$R/harness/unit-run.sh" run
"$R/harness/cluster-run.sh" all
echo "=== chain end $(date '+%F %T %Z') epoch $(date +%s)"
