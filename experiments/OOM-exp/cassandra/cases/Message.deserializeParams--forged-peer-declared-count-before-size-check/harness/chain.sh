#!/usr/bin/env bash
# U19 stage-2 chain (2026-12-08): phases C, D (queue.sh), E (ladder.sh), F, G (queue.sh), in the design's order.
# Its PID is in /mydata/s4/DRIVER-u19-chain.pid; the running sub-driver's PID in /mydata/s4/DRIVER-u19.pid.
# Stop between runs with: touch /mydata/s4/u19/QUEUE-STOP
W=/mydata/s4/u19; H=$W/harness; Q=$W/runs
echo $$ > /mydata/s4/DRIVER-u19-chain.pid
bash $H/queue.sh $Q/q-c.txt $Q/q-d.txt
[ -e $W/QUEUE-STOP ] || bash $H/ladder.sh
[ -e $W/QUEUE-STOP ] || bash $H/queue.sh $Q/q-f.txt $Q/q-g.txt
echo "$(date +%s) $(TZ=America/New_York date +%T) CHAIN-DONE" >> $Q/queue.log
rm -f /mydata/s4/DRIVER-u19-chain.pid
