#!/bin/bash
# B10 batch driver: one run.sh per spec line ("VAR=value ..." words; '#' comments). Stops early if $BASE/STOP exists.
# Usage (detached): setsid nohup bash batch.sh <spec> > batch-<name>.log 2>&1 &   (PID -> /mydata/s4/DRIVER-B10.pid)
BASE=/mydata/jingsong-oom/B10
while read -r line; do
  line=${line%%#*}; [ -z "${line// }" ] && continue
  [ -e $BASE/STOP ] && { echo "$(date +%T) STOP file: stopping before: $line"; break; }
  echo "$(date +%T) START $line"
  env $line bash $BASE/harness/run.sh > /dev/null 2>&1
  echo "$(date +%T) END rc=$? $line"
done < "$1"
echo "$(date +%T) BATCH DONE"
