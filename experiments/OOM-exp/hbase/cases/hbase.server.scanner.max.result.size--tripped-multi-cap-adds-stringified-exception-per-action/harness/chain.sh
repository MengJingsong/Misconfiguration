#!/bin/bash
# B9: run spec files one after another with batch.sh, after any running batch driver has finished. Usage: chain.sh spec...
BASE=/mydata/jingsong-oom-hbase/B9
echo $$ > $BASE/CHAIN.pid
while [ -e $BASE/DRIVER.pid ] && kill -0 $(cat $BASE/DRIVER.pid) 2>/dev/null; do sleep 5; done
for s in "$@"; do [ -e $BASE/STOP ] && break; bash $BASE/harness/batch.sh $BASE/$s; done
rm -f $BASE/CHAIN.pid
