#!/bin/bash
H=/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1/harness
echo RUN1C-START $(date +%s)
$H/cluster-run.sh stop
mkdir -p /mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1/aborted-cluster-attempt1; mv /mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1/cluster /mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1/aborted-cluster-attempt1/; mv /mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1/logs /mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1/aborted-cluster-attempt1/
$H/cluster-run.sh wipe
$H/cluster-run.sh start && $H/cluster-run.sh run
$H/cluster-run.sh stop
echo RUN1C-DONE $(date +%s)
