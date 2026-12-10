#!/bin/bash
# pre-freeze cluster instchecks: I1 binding (8 MiB, 8,000 x 10 KiB), I2 non-binding (2 GiB), sequentially
R=/mydata/jingsong-s4-hbase/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage-run1
rm -rf $R/cluster-instcheck
$R/harness/run-cluster.sh instcheck I1 8388608 true 2000 4 10240
$R/harness/run-cluster.sh instcheck I2 2147483648 true 2000 4 10240
echo CHAIN-DONE
