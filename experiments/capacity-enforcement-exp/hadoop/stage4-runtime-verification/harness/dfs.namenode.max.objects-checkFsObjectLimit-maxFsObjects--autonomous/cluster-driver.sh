#!/usr/bin/env bash
# Starts the five cluster-tier arms side by side (B3a amendment (b)) and waits for all of them.
# Runs on pc72 detached (setsid nohup); its PID goes to /mydata/s4/DRIVER-jingsong-h37.pid.
R=/mydata/jingsong-s4/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects-run1
echo "driver start $(date '+%F %T %Z') pid $$"
pids=""
for a in w1m0 w1m100k w1m200k w2m0 w2m20k; do
  bash "$R/harness/cluster-arm.sh" "$a" run > "$R/logs/cluster-$a.out" 2>&1 &
  pids="$pids $!"; echo "arm $a pid $!"
  sleep 2
done
for p in $pids; do wait "$p"; echo "arm pid $p exit $? $(date '+%F %T %Z')"; done
echo "driver end $(date '+%F %T %Z')"
