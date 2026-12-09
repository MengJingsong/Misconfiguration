#!/usr/bin/env bash
# Attempt 2, pre-freeze chain (runs ON pc85, one step after the other, never overlapping): unit instcheck, then cluster
# precheck, setup (table creation) and instcheck (ICA, ICC1, ICC2 on the full arm timeline). No claim reading.
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-attempt2
echo "=== prefreeze-chain start $(date '+%F %T %Z') epoch $(date +%s)"
"$R/harness/unit-run.sh" instcheck; echo "unit instcheck rc=$?"
"$R/harness/cluster-run.sh" precheck; echo "cluster precheck rc=$?"
"$R/harness/cluster-run.sh" setup; echo "cluster setup rc=$?"
"$R/harness/cluster-run.sh" instcheck; echo "cluster instcheck rc=$?"
echo "=== prefreeze-chain end $(date '+%F %T %Z') epoch $(date +%s)"
echo PREFREEZE-CHAIN-DONE
