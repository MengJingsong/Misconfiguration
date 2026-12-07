#!/bin/bash
# driver-unit2.sh — unit tier attempt 2 (order 57, A5); started detached, PID in /mydata/s4/DRIVER-jingsong-h57.pid
R=/mydata/jingsong-s4/mapreduce.task.userlog.limit.kb-append-maxEvents-run1
echo "driver-unit2 start $(date)" >> $R/driver.log
bash $R/harness/unit-run.sh >> $R/driver.log 2>&1
echo "driver-unit2 end $(date)" >> $R/driver.log
