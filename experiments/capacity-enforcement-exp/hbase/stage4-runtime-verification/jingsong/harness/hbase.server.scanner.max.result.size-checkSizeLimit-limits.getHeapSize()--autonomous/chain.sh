#!/usr/bin/env bash
R=/mydata/jingsong-s4-hbase/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize-run1
bash "$R/harness/run-unit.sh" run > "$R/logs/run-unit-run.out" 2>&1
bash "$R/harness/run-cluster.sh" run > "$R/logs/run-cluster-run.out" 2>&1
echo "CHAIN DONE $(date +%s)" >> "$R/logs/chain.out"
