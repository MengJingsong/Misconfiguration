#!/usr/bin/env bash
R=/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous-run1
echo "[$(date '+%F %T %Z')] driver start pid $$" >> $R/logs/driver.log
$R/harness/unit-run.sh >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] unit done rc=$?" >> $R/logs/driver.log
$R/harness/cluster-run.sh >> $R/logs/driver.log 2>&1
echo "[$(date '+%F %T %Z')] cluster done rc=$?" >> $R/logs/driver.log
echo "[$(date '+%F %T %Z')] DRIVER-END" >> $R/logs/driver.log
