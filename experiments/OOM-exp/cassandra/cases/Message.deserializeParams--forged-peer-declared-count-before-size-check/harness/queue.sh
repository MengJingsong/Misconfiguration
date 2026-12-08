#!/usr/bin/env bash
# U19 queue (2026-12-08; copied from U18's queue.sh): queue.sh <queue file>; each line
# "<run-id> <build> <heap MiB> <kind> <jfr> <dump> [r0|conns=k]". Runs them in order (run.sh, then post.sh); skips runs
# already done; stops early if $W/QUEUE-STOP exists. Chain several queue files: queue.sh a.txt b.txt ...
W=/mydata/s4/u19; H=$W/harness
echo $$ > /mydata/s4/DRIVER-u19.pid
exec >> $W/runs/queue.log 2>&1
for Q in "$@"; do
  while read -r rid b h k j d m; do
    [ -z "$rid" ] || [ "${rid#\#}" != "$rid" ] && continue
    [ -e $W/QUEUE-STOP ] && { echo "$(date +%s) stop file"; break 2; }
    [ -e $W/runs/$rid/result.txt ] && { echo "$(date +%s) skip $rid (done)"; continue; }
    echo "$(date +%s) $(TZ=America/New_York date +%T) start $rid"
    case "$m" in conns=*) CONNS=${m#conns=} bash $H/run.sh $rid $b $h $k $j $d;; *) bash $H/run.sh $rid $b $h $k $j $d $m;; esac
    bash $H/post.sh $W/runs/$rid
    echo "$(date +%s) $(TZ=America/New_York date +%T) end $rid: $(grep class= $W/runs/$rid/result.txt | tail -1)"
  done < $Q
  echo "$(date +%s) $(TZ=America/New_York date +%T) QUEUE-DONE $Q"
done
rm -f /mydata/s4/DRIVER-u19.pid
