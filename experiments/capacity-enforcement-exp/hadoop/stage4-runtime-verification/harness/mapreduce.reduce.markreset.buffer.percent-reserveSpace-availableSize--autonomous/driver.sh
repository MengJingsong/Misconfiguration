#!/usr/bin/env bash
# Order 41 driver on pc91: unit tier (2 reps) then cluster tier, in order. Started detached; PID in /mydata/s4/DRIVER-jingsong-h41.pid
R=/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1
mkdir -p $R/logs
exec >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] driver start pid $$"
bash $R/harness/unit-run.sh; echo "[$(date '+%F %T %Z')] unit-run rc=$?"
bash $R/harness/cluster-run.sh; echo "[$(date '+%F %T %Z')] cluster-run rc=$?"
echo "[$(date '+%F %T %Z')] driver end"
