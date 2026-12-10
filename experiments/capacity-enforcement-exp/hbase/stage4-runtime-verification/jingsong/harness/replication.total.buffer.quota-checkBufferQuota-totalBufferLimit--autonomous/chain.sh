#!/usr/bin/env bash
# Run 1 chain (after the freeze): unit rep1-3, then the cluster arms L8 L32 L64 CTRL, one after the other.
R="/mydata/jingsong-s4-hbase/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit-run1"
for rep in 1 2 3; do bash "$R/harness/run-unit.sh" run $rep > "$R/logs/run-unit-run-rep$rep.out" 2>&1; done
bash "$R/harness/run-cluster.sh" run > "$R/logs/run-cluster-run.out" 2>&1
echo "chain done $(date +%s)" > "$R/logs/chain.done"
