#!/usr/bin/env bash
# Starts the four cluster-tier arms side by side (B3a amendment) and waits for all of them.
# Runs on pc72 detached (setsid nohup); its PID goes to /mydata/s4/DRIVER-jingsong-h40.pid.
R=/mydata/jingsong-s4/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit-run1
echo "driver start $(date '+%F %T %Z') pid $$"
pids=""
for a in A B C D; do
  bash "$R/harness/cluster-arm.sh" "$a" > "$R/logs/cluster-$a.out" 2>&1 &
  pids="$pids $!"; echo "arm $a pid $!"
  sleep 2
done
for p in $pids; do wait "$p"; echo "arm pid $p exit $? $(date '+%F %T %Z')"; done
echo "driver end $(date '+%F %T %Z')"
