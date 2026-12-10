#!/bin/bash
# run 1 (after the freeze): unit tier, then cluster R1..R6, strictly one after another
R=/mydata/jingsong-s4-hbase/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage-run1
echo "== $(date -u +%FT%TZ) chain-run1 start"
$R/harness/run-unit.sh run 65536
echo "== $(date -u +%FT%TZ) unit done"
$R/harness/run-cluster.sh run1 R1 33554432   true  20000  4 10240
$R/harness/run-cluster.sh run1 R2 134217728  true  20000  4 10240
$R/harness/run-cluster.sh run1 R3 536870912  true  20000  4 10240
$R/harness/run-cluster.sh run1 R4 2147483648 true  20000  4 10240
$R/harness/run-cluster.sh run1 R5 33554432   true  100000 8 100
$R/harness/run-cluster.sh run1 R6 536870912  false 20000  4 10240
echo "== $(date -u +%FT%TZ) CHAIN-DONE"
