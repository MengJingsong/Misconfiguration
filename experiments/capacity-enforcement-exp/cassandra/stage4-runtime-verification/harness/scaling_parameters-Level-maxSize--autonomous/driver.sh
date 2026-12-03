#!/bin/bash
# Runs cluster runs A (T4), B (T16), C (N), then P (T4 + guardrail) one after another; stops at the first failing run.
R=/mydata/jingsong-cass-s4/o238
echo $$ > /mydata/s4/DRIVER-jingsong-c238.pid
for spec in "A T4" "B T16" "C N" "P T4 P"; do
  set -- $spec
  mkdir -p $R/cluster/$1
  bash $R/harness/run-cluster.sh $spec > $R/cluster/$1-driver.log 2>&1
  rc=$?; echo "run $1 rc=$rc $(date)" >> $R/cluster/driver-summary.log
  [ $rc -ne 0 ] && break
done
echo "DRIVER DONE $(date)" >> $R/cluster/driver-summary.log
rm -f /mydata/s4/DRIVER-jingsong-c238.pid
