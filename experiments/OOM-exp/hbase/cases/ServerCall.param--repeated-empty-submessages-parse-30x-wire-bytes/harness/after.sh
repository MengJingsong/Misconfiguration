#!/bin/bash
# hbase:B4: wait for the running chain (spec A + B) to end, then run spec C (amendment A2). Log: B4/batch.log.
B=/mydata/jingsong-oom-hbase/B4
echo $$ > $B/AFTER.pid
while pgrep -u $USER -f "harness/chain.sh" >/dev/null || [ -e $B/DRIVER.pid ]; do sleep 20; done
[ -e $B/STOP ] && { echo "$(date) after.sh: STOP file, spec C not started"; rm -f $B/AFTER.pid; exit 0; }
bash $B/harness/batch.sh $B/harness/spec-c.txt
rm -f $B/AFTER.pid
