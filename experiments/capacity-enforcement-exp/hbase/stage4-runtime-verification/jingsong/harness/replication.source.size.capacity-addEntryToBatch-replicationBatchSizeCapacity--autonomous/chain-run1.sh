#!/usr/bin/env bash
# Run 1 sequencer (order 107): unit tier, then cluster tier, never overlapping.
R="/mydata/jingsong-s4-hbase/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity-run1"
echo "[chain $(date '+%F %T %Z') / $(date +%s)] unit start"
bash "$R/harness/run-unit.sh" run > "$R/logs/run-unit-run.out" 2>&1
echo "[chain $(date '+%F %T %Z') / $(date +%s)] unit done; java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
bash "$R/harness/run-cluster.sh" run > "$R/logs/run-cluster-run.out" 2>&1
echo "[chain $(date '+%F %T %Z') / $(date +%s)] cluster done"
