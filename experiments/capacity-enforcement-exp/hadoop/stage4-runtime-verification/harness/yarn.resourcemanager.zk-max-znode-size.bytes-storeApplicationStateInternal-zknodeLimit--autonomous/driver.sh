#!/usr/bin/env bash
# Order 65 driver on pc82 (2026-12-06): unit tier, then cluster tier. Started detached; PID in /mydata/s4/DRIVER-jingsong-h65.pid
R=/mydata/jingsong-s4/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit-run1
mkdir -p $R/logs
exec >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] driver start pid $$"
bash $R/harness/unit-run.sh; echo "[$(date '+%F %T %Z')] unit-run rc=$?"
bash $R/harness/cluster-run.sh; echo "[$(date '+%F %T %Z')] cluster-run rc=$?"
echo "[$(date '+%F %T %Z')] driver end"
