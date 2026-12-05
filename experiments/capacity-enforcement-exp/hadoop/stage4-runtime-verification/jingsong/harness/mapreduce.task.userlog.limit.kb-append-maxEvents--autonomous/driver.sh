#!/bin/bash
# driver.sh — runs the unit tier then the cluster tier (order 57); started detached, PID in /mydata/s4/DRIVER-jingsong-h57.pid
R=/mydata/jingsong-s4/mapreduce.task.userlog.limit.kb-append-maxEvents-run1
echo "driver start $(date)" > $R/driver.log
bash $R/harness/unit-run.sh >> $R/driver.log 2>&1
echo "unit done $(date)" >> $R/driver.log
bash $R/harness/cluster-run.sh >> $R/driver.log 2>&1
echo "driver end $(date)" >> $R/driver.log
