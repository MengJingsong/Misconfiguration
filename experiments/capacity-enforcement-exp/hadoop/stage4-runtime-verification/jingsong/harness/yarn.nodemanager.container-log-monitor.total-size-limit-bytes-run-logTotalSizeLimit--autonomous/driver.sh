#!/usr/bin/env bash
# Detached driver of order 64 run 1 on pc72: unit tier, then cluster tier. PID in /mydata/s4/DRIVER-jingsong-h64.pid.
R=/mydata/jingsong-s4/yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit-run1
echo $$ > /mydata/s4/DRIVER-jingsong-h64.pid
echo "[$(date '+%F %T %Z')] driver start PID $$"
bash $R/harness/unit-run.sh
echo "[$(date '+%F %T %Z')] unit tier finished"
bash $R/harness/cluster-run.sh
echo "[$(date '+%F %T %Z')] driver end"
