#!/usr/bin/env bash
# Order 45 driver on pc82 (2026-11-29): unit tier, then cluster tier C0-C4, then C5 only before IDXCAP_AMP_DEADLINE.
# Started detached; PID in /mydata/s4/DRIVER-jingsong-h45.pid
R=/mydata/jingsong-s4/mapreduce.task.index.cache.limit.bytes-spillSingleRecord-indexCacheMemoryLimit-run1
mkdir -p $R/logs
exec >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] driver start pid $$"
bash $R/harness/unit-run.sh; echo "[$(date '+%F %T %Z')] unit-run rc=$?"
IDXCAP_AMP=1 IDXCAP_AMP_DEADLINE=${IDXCAP_AMP_DEADLINE:-0} bash $R/harness/cluster-run.sh; echo "[$(date '+%F %T %Z')] cluster-run rc=$?"
echo "[$(date '+%F %T %Z')] driver end"
