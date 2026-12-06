#!/usr/bin/env bash
# Order 60 cluster-tier restart after A10 (2026-12-05). PID in /mydata/s4/DRIVER-jingsong-h60.pid
R=/mydata/jingsong-s4/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount-run1
exec >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] cluster restart (A10, A11) pid $$"
bash $R/harness/cluster-run.sh; echo "[$(date '+%F %T %Z')] cluster-run (restart) rc=$?"
