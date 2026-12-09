#!/bin/bash
# hbase:B4: after spec C (after.sh) ends, run spec D (amendment A3: k = 16 at the default heap; its condition,
# "T-def not 3/3", was met when T-def-1 and T-def-2 ended without an OOM). Log: B4/batch.log.
B=/mydata/jingsong-oom-hbase/B4
echo $$ > $B/AFTER2.pid
while pgrep -u $USER -f "harness/(chain|after)\.sh" >/dev/null || [ -e $B/DRIVER.pid ] || [ -e $B/AFTER.pid ]; do sleep 20; done
[ -e $B/STOP ] && { echo "$(date) after2.sh: STOP file, spec D not started"; rm -f $B/AFTER2.pid; exit 0; }
bash $B/harness/batch.sh $B/harness/spec-d.txt
rm -f $B/AFTER2.pid
