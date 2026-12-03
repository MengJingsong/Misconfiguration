#!/bin/bash
# Cluster tier driver (B3e, AM5 order and priority). Informative arms only if they fit before the deadline.
set -u
W=/mydata/jingsong-cass-s4/o236; H=$W/harness; C=$W/cassandra; N=$W/node
DEADLINE=$(date -d '19:50' +%s)   # MST, ms0617 attempt 2 (lock 16:07:19 MST, 4.5-h cap 20:37); informative arms only if est. end <= deadline
mkdir -p $W/cluster; exec > >(tee -a $W/cluster/cluster-all.log) 2>&1
echo "[$(date +%T)] start; deadline $(date -d @$DEADLINE +%T)"; swapon --show; free -g | head -2
$H/node-start.sh || { echo "NODE START FAILED"; exit 1; }
cg=$(cut -d: -f3 /proc/$(cat $N/cassandra.pid)/cgroup); echo "node JVM cgroup $cg memory.swap.max $(cat /sys/fs/cgroup$cg/memory.swap.max 2>&1)"
run(){ local t0=$(date +%s); $H/arm.sh "$@"; echo "[$(date +%T)] arm $1 rc $? took $(( $(date +%s)-t0 )) s"; LAST=$(( $(date +%s)-t0 )); }
run ks_t4 T4 0.01 40 uniq 200 0 1
run ks_t2 T2 0.01 40 uniq 200
EST=$LAST
run ks_t16 T16 0.01 40 uniq 200
run ks_bf T4 0.1 40 uniq 200
for spec in "ks_lag T4 0.01 40 uniq 200 1" "ks_ow2 T2 0.01 40 ow 200" "ks_ow16 T16 0.01 40 ow 200" "ks_ow16v T16 0.01 40 ow 400"; do
  set -- $spec
  if [ $(( $(date +%s) + EST )) -gt $DEADLINE ]; then echo "[$(date +%T)] SKIP $1: not enough time (est $EST s)"; continue; fi
  run $spec
done
echo "[$(date +%T)] stopping node"
timeout 120 $C/bin/nodetool stopdaemon; sleep 10
pid=$(cat $N/cassandra.pid); kill -0 $pid 2>/dev/null && { kill $pid; sleep 15; }
ps -eo pid,cmd | grep -E '[C]assandraDaemon|[c]assandra-stress' || echo "no cassandra processes"
swapon --show; echo "[$(date +%T)] CLUSTER-ALL DONE"
