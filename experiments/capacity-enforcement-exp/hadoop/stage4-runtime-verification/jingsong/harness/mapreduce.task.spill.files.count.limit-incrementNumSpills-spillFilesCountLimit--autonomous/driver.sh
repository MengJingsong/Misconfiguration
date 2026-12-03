#!/usr/bin/env bash
# Order 46 driver on pc91 (2026-12-03): unit tier, then cluster tier. Started detached; PID in /mydata/s4/DRIVER-jingsong-h46.pid
R=/mydata/jingsong-s4/mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit-run1
mkdir -p $R/logs
exec >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] driver start pid $$"
bash $R/harness/unit-run.sh; echo "[$(date '+%F %T %Z')] unit-run rc=$?"
bash $R/harness/cluster-run.sh; echo "[$(date '+%F %T %Z')] cluster-run rc=$?"
echo "[$(date '+%F %T %Z')] driver end"
