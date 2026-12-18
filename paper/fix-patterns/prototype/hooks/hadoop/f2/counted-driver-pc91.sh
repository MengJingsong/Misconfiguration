#!/bin/bash
# A18 Hadoop F2 counted-run driver for pc91 (orchestration only; runs the frozen queue targets in order, then frees the lock).
A=/mydata/jingsong-oom/a18-proto; cd $A; L=$A/counted/driver-pc91.log; mkdir -p counted
for t in comb comp-b8 b8 ca fp; do echo "$(date +%s) $(date -Iseconds) START queue-counted $t" >> $L; bash f2/queue-counted.sh $t >> $L 2>&1; echo "$(date +%s) END rc=$? queue-counted $t" >> $L; done
echo "$(date +%s) $(date -Iseconds) START queue-explore-adaptive brkh" >> $L; bash f2/queue-explore-adaptive.sh brkh >> $L 2>&1; echo "$(date +%s) END rc=$? brkh" >> $L
left=$(pgrep -u jason92 -f 'java|IxFloodOL|c1-stall|c1-frame' | wc -l); echo "$(date +%s) DONE leftover=$left" >> $L
grep -q jingsong-a18 /mydata/s4/NODE-LOCK/owner && rm -rf /mydata/s4/NODE-LOCK && echo "$(date +%s) lock released" >> $L
