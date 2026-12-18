#!/bin/bash
# A18 Hadoop F2 counted-run driver for pc82 (orchestration only; runs the frozen queue targets in order, then frees the lock).
A=/mydata/jingsong-oom/a18-proto; cd $A; L=$A/counted/driver-pc82.log; mkdir -p counted
for t in b13 ca1 llr comp-c1 fp; do echo "$(date +%s) $(date -Iseconds) START queue-counted $t" >> $L; bash f2/queue-counted.sh $t >> $L 2>&1; echo "$(date +%s) END rc=$? queue-counted $t" >> $L; done
echo "$(date +%s) $(date -Iseconds) START queue-explore-adaptive all" >> $L; bash f2/queue-explore-adaptive.sh all >> $L 2>&1; echo "$(date +%s) END rc=$? explore-all" >> $L
left=$(pgrep -u jason92 -f 'java|IxFloodOL|c1-stall|c1-frame' | wc -l); echo "$(date +%s) DONE leftover=$left" >> $L
grep -q jingsong-a18 /mydata/s4/NODE-LOCK/owner && rm -rf /mydata/s4/NODE-LOCK && echo "$(date +%s) lock released" >> $L
