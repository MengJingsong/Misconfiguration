#!/usr/bin/env bash
# Stage-4 o44: copy small cluster readings from the node run folder to run1/cluster/<arm>/ on pc63 (written after the
# freeze; not an instrument, adapted from order 41). Usage: fetch.sh
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength-run1
DST=~/writeup-hbase/s4/o44/run1/cluster
mkdir -p "$DST"
for f in cluster-run-arms.log cluster-run-arm-A.log cluster-run-arm-D.log cluster-run-arm-B.log cluster-run-arm-C.log cluster-run-arm-C1.log cluster-run-arm-C2.log; do
  ssh pc72 "grep -v '+ javac' $RF/cluster/$f 2>/dev/null | grep -v 'zookeeper.ZooKeeper: Client environment' | cut -c1-400" > "$DST/$f"
done
for a in A D B C C1 C2; do
  mkdir -p "$DST/$a"
  ssh pc72 "cd $RF/cluster/out/$a 2>/dev/null && tar cf - --exclude='*.log' --exclude='*.out' --exclude='rs.log.copy' --exclude='histogram-full.txt.gz' --exclude='rs-conf.xml' --exclude='SecurityAuth.audit' . 2>/dev/null; cd $RF/cluster/out/$a && tar cf - qfill-*.out 2>/dev/null" | tar xif - -C "$DST/$a" 2>/dev/null
  ssh pc72 "cd $RF/cluster/out/$a 2>/dev/null && grep -hE 'FifoRpcScheduler|RpcServerFactory|SimpleRpcServer|ERROR|Exception|WARN.*ipc' rs.log.copy 2>/dev/null | cut -c1-400 | sort -u | head -60" > "$DST/$a/rs-log-excerpt.txt"
  ssh pc72 "cd $RF/cluster/out/$a 2>/dev/null && grep -E 'Full GC|PSOldGen' gc-rs.log 2>/dev/null | tail -12 | cut -c1-300" > "$DST/$a/gc-rs-excerpt.txt"
done
du -sh "$DST"
