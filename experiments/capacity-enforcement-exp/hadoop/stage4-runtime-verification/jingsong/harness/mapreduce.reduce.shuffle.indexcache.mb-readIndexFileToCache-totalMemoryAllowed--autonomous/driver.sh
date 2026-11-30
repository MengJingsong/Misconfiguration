#!/usr/bin/env bash
# Order 44 driver on pc72: unit tier (2 reps) then cluster tier. Started detached; PID in /mydata/s4/DRIVER-jingsong-h44.pid
R=/mydata/jingsong-s4/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed-run1
mkdir -p $R/logs
exec >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] driver start pid $$"
bash $R/harness/unit-run.sh; echo "[$(date '+%F %T %Z')] unit-run rc=$?"
bash $R/harness/cluster-run.sh; echo "[$(date '+%F %T %Z')] cluster-run rc=$?"
echo "[$(date '+%F %T %Z')] driver end"
