#!/bin/bash
# driver-unit3.sh — unit tier attempt 3 (order 57, after A6; same unit-run.sh as attempt 2); started detached, PID in /mydata/s4/DRIVER-jingsong-h57.pid
R=/mydata/jingsong-s4/mapreduce.task.userlog.limit.kb-append-maxEvents-run1
echo "driver-unit3 start $(date)" >> $R/driver.log
bash $R/harness/unit-run.sh >> $R/driver.log 2>&1
echo "driver-unit3 end $(date)" >> $R/driver.log
