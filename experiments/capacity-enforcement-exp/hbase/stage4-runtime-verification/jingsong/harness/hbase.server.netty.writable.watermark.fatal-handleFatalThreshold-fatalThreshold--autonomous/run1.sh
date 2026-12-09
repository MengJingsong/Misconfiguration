#!/bin/bash
H=/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1/harness
echo RUN1-START $(date +%s)
$H/unit-run.sh run
$H/cluster-run.sh start && $H/cluster-run.sh run
$H/cluster-run.sh stop
echo RUN1-DONE $(date +%s)
