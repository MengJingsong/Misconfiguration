#!/usr/bin/env bash
# Order 60 unit-tier restart after A9 (2026-12-05). PID in /mydata/s4/DRIVER-jingsong-h60-unit2.pid
R=/mydata/jingsong-s4/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount-run1
exec >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] unit restart (A9) pid $$"
bash $R/harness/unit-run.sh; echo "[$(date '+%F %T %Z')] unit-run (restart) rc=$?"
