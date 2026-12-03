#!/bin/bash
# Detached driver: unit tier, then cluster tier. PID in /mydata/s4/DRIVER-jingsong-h48.pid
R=/mydata/jingsong-s4/mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes-run1
echo $$ > /mydata/s4/DRIVER-jingsong-h48.pid
exec >> $R/logs/driver.log 2>&1
echo "== driver start $(date '+%F %T %Z') pid $$"
$R/harness/unit-run.sh; echo "unit rc=$?"
$R/harness/cluster-run.sh; echo "cluster rc=$?"
echo "== driver end $(date '+%F %T %Z')"
