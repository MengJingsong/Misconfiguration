#!/bin/bash
# B3a start (AM4): ulimit, heap, wait for UN + statusbinary running, 5-min timeout, fail if daemon dies.
# 2026-12-02 ms0617 (cluster attempt 2): the daemon runs in a systemd user scope with MemorySwapMax=0 (8 GiB swap on the node).
set -u
W=/mydata/jingsong-cass-s4/o236; C=$W/cassandra; N=$W/node
ulimit -n 100000
export MAX_HEAP_SIZE=2G HEAP_NEWSIZE=400M CASSANDRA_LOG_DIR=$N/logs
cd $C; date +%s%3N; set -x
systemd-run --user --scope -p MemorySwapMax=0 bin/cassandra -p $N/cassandra.pid > $N/logs/start.out 2>&1   # ms0617 runbook note 2026-12-02: swap 0 for the node JVM
set +x; t0=$(date +%s)
while true; do
  sleep 5
  pid=$(cat $N/cassandra.pid 2>/dev/null); if [ -z "$pid" ] || ! kill -0 $pid 2>/dev/null; then [ $(( $(date +%s)-t0 )) -gt 20 ] && { echo "DAEMON DIED"; exit 1; }; fi
  if timeout 60 bin/nodetool status 2>/dev/null | grep -q '^UN' && [ "$(timeout 60 bin/nodetool statusbinary 2>/dev/null)" = running ]; then echo "NODE UP after $(( $(date +%s)-t0 )) s pid $pid"; break; fi
  [ $(( $(date +%s)-t0 )) -gt 300 ] && { echo "START TIMEOUT"; exit 1; }
done
bin/nodetool setlogginglevel org.apache.cassandra.db.compaction.UnifiedCompactionStrategy DEBUG; bin/nodetool getlogginglevels | grep -i unified
