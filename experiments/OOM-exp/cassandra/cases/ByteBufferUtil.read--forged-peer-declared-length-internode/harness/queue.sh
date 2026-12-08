#!/usr/bin/env bash
# U18 queue (2026-12-07): queue.sh <queue file>; each line "<run-id> <build> <heap MiB> <kind> <jfr> <dump> [r0]".
# Runs them in order (run.sh, then post.sh); stops early if $W/QUEUE-STOP exists or /mydata free < 60 GiB.
W=/mydata/s4/u18; H=$W/harness; Q=$1
echo $$ > /mydata/s4/DRIVER-u18.pid
exec >> $W/runs/queue.log 2>&1
while read -r rid b h k j d m; do
  [ -z "$rid" ] || [ "${rid#\#}" != "$rid" ] && continue
  [ -e $W/QUEUE-STOP ] && { echo "$(date +%s) stop file"; break; }
  [ -e $W/runs/$rid/result.txt ] && { echo "$(date +%s) skip $rid (done)"; continue; }
  echo "$(date +%s) $(TZ=America/New_York date +%T) start $rid"
  bash $H/run.sh $rid $b $h $k $j $d $m
  bash $H/post.sh $W/runs/$rid
  echo "$(date +%s) $(TZ=America/New_York date +%T) end $rid: $(grep class= $W/runs/$rid/result.txt | tail -1)"
done < $Q
echo "$(date +%s) QUEUE-DONE $Q"
rm -f /mydata/s4/DRIVER-u18.pid
