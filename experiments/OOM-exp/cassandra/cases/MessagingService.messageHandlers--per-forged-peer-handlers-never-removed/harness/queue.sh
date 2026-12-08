#!/usr/bin/env bash
# U20 run queue (2026-12-08). usage: queue.sh <queue file>; each line = run.sh arguments. Each run executes a frozen copy
# of run.sh ($W/runs/<run-id>.run.sh), so editing harness/run.sh never touches a running driver (R0 lesson). Stops when the
# lock is gone, /mydata free < 60 GiB, or $W/queue.stop exists. Two dumps at most on disk: a run with a dump present
# waits until post.sh has removed it (post.sh runs here after every run).
W=/mydata/s4/u20; H=$W/harness; Q=$1
while read -r line; do
  [ -z "$line" ] && continue; case $line in \#*) continue;; esac
  [ -e $W/queue.stop ] && { echo "$(date +%s) queue.stop -> stop"; break; }
  [ -d /mydata/s4/NODE-LOCK ] || { echo "$(date +%s) no lock -> stop"; break; }
  set -- $line; RID=$1
  cp $H/run.sh $W/runs/$RID.run.sh
  echo "$(date +%s) $(TZ=America/New_York date +%T) start $line"
  bash $W/runs/$RID.run.sh "$@"
  echo "$(date +%s) $(TZ=America/New_York date +%T) end $RID $(grep '^class=' $W/runs/$RID/result.txt)"
  bash $H/post.sh $W/runs/$RID
done < $Q
echo "$(date +%s) $(TZ=America/New_York date +%T) QUEUE_DONE"
