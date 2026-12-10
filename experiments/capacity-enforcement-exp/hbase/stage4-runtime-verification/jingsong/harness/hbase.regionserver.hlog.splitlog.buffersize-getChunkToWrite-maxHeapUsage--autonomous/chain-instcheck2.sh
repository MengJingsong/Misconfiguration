#!/bin/bash
# pre-freeze cluster instcheck I3: non-binding control at half scale (40,000 x 10 KiB), denser sampler (0.2 s sleep)
R=/mydata/jingsong-s4-hbase/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage-run1
$R/harness/run-cluster.sh instcheck I3 2147483648 true 10000 4 10240
echo CHAIN-DONE
