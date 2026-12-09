#!/bin/bash
# hbase:B11: run batch specs one after another: waits while a batch driver is running (driver.pid), then runs each spec.
# Usage (detached): ssh -n pc89 'setsid -f bash /mydata/jingsong-oom-hbase/B11/harness/chain.sh <spec> [<spec> ...] > /dev/null 2>&1'
B=/mydata/jingsong-oom-hbase/B11
echo $$ > $B/chain.pid
for s in "$@"; do
  while [ -e $B/driver.pid ] && kill -0 $(cat $B/driver.pid) 2>/dev/null; do sleep 10; done
  [ -e $B/STOP ] && break
  bash $B/harness/batch.sh $s
done
rm -f $B/chain.pid
