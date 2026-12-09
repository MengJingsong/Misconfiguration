#!/usr/bin/env bash
# Stage-4 o54 run 1, cluster tier restart after runbook defect D1 (A9): all cluster phases from the beginning.
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2-run1
echo "=== chain2 start $(date '+%F %T %Z') epoch $(date +%s)"
"$R/harness/cluster-run.sh" all
echo "=== chain2 end $(date '+%F %T %Z') epoch $(date +%s)"
