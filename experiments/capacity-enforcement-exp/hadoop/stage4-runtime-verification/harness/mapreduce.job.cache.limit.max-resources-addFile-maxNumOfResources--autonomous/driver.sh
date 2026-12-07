#!/usr/bin/env bash
# Order 50 driver on pc72 (2026-12-03): unit tier, then cluster tier. Started detached; PID in /mydata/s4/DRIVER-jingsong-h50.pid
R=/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources-run1
mkdir -p $R/logs
exec >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] driver start pid $$"
bash $R/harness/unit-run.sh; echo "[$(date '+%F %T %Z')] unit-run rc=$?"
bash $R/harness/cluster-run.sh; echo "[$(date '+%F %T %Z')] cluster-run rc=$?"
echo "[$(date '+%F %T %Z')] driver end"
