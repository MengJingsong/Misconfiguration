#!/usr/bin/env bash
# Order 62 driver on pc82 (2026-12-05): unit tier, then cluster tier. Started detached; PID in /mydata/s4/DRIVER-jingsong-h62.pid
R=/mydata/jingsong-s4/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize-run1
mkdir -p $R/logs
exec >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] driver start pid $$"
bash $R/harness/unit-run.sh; echo "[$(date '+%F %T %Z')] unit-run rc=$?"
bash $R/harness/cluster-run.sh; echo "[$(date '+%F %T %Z')] cluster-run rc=$?"
echo "[$(date '+%F %T %Z')] driver end"
