#!/bin/bash
# B9: run several spec files in order (each with batch.sh); waits up to 2 h for a spec file that does not exist yet.
# PID in /mydata/s4/DRIVER-B9.pid (removed at the end). Stops on the STOP file.
BASE=/mydata/jingsong-oom/B9
echo $$ > /mydata/s4/DRIVER-B9.pid
for S in "$@"; do
  for i in $(seq 720); do [ -e $S ] && break; [ -e $BASE/STOP ] && break; sleep 10; done
  [ -e $BASE/STOP ] && break
  [ -e $S ] || { echo "$(date) chain: $S missing, ending" >> $BASE/batch.log; break; }
  [ "$(basename $S)" = i2 ] && { echo "$(date) START i2" >> $BASE/batch.log; bash $BASE/harness/i2.sh >> $BASE/batch.log 2>&1; echo "$(date) END i2" >> $BASE/batch.log; continue; }
  NOPID=1 bash $BASE/harness/batch.sh $S
done
echo "$(date) CHAIN DONE" >> $BASE/batch.log
rm -f /mydata/s4/DRIVER-B9.pid
