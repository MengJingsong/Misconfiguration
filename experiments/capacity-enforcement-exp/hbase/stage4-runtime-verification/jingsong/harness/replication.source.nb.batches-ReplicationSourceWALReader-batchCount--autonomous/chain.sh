#!/usr/bin/env bash
# Run 1 chain, order 105: unit tier, then cluster tier, one after the other (never overlapping).
R="/mydata/jingsong-s4-hbase/replication.source.nb.batches-ReplicationSourceWALReader-batchCount-run1"
bash "$R/harness/run-unit.sh" run > "$R/logs/run-unit-run.out" 2>&1
bash "$R/harness/run-cluster.sh" run > "$R/logs/run-cluster-run.out" 2>&1
echo "chain done $(date +%s)" >> "$R/logs/chain.out"
