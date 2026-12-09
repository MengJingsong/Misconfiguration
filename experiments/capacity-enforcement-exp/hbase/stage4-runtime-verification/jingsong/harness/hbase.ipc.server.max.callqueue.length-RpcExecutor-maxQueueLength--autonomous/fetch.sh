#!/usr/bin/env bash
# Stage-4 o53 (from o51): copy small run-1 readings from the node run folder to run1/ on pc63 (written after the
# freeze; not an instrument, it only copies). Usage: fetch.sh
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength-run1
DST=~/writeup-hbase/s4/o53/run1
mkdir -p "$DST/unit" "$DST/cluster"
scp -q "$RF/unit/main/lines.txt" "$RF/unit/main/warn-lines.txt" "$RF/unit/main/org.apache.hadoop.hbase.ipc.TestCallQueueLengthCap.txt" "$DST/unit/"
ssh pc72 "grep -E 'Tests run:|BUILD|Compiling' $RF/unit/main/mvn-TestCallQueueLengthCap.log" > "$DST/unit/mvn-summary.txt"
ssh pc72 "cut -c1-300 $RF/unit/unit-run-run.log" > "$DST/unit/unit-run-run.log"
for f in $(ssh pc72 "ls $RF/cluster/cluster-run-boot-*.log"); do
  ssh pc72 "grep -v '+ javac\|zookeeper.ZooKeeper\|zookeeper.ClientCnxn\|^20..-..-..T\|^	at \|^java.net' $f | cut -c1-300" > "$DST/cluster/$(basename "$f")"
done
ssh pc72 "grep -E 'CHAIN|^===' $RF/chain-run1.out" > "$DST/cluster/chain-run1-steps.txt"
for b in K0 K1 K2 K3 K4; do
  mkdir -p "$DST/cluster/$b"
  ssh pc72 "cd $RF/cluster/out/$b && tar cf - marks.txt samples.txt mem.txt jmx-points.txt updates.txt rs-instantiated.txt rs-allocator.txt rs-cmdline.txt rs-conf-keys.txt conf-*-hbase-*.* shell-update-*.out mem-*/histogram-excerpt.txt 2>/dev/null" | tar xf - -C "$DST/cluster/$b"
  for q in $(ssh pc72 "ls $RF/cluster/out/$b/qf-*.out"); do
    ssh pc72 "grep -v 'zookeeper\.\|^20..-..-..T' $q | cut -c1-400" > "$DST/cluster/$b/$(basename "$q")"
  done
  ssh pc72 "cd $RF/cluster/out/$b && grep -hE 'Instantiated|Requested soft limit|Reloading the configuration|buffer allocation|ERROR|CallQueueTooBig|OutOfMemory' rs.log.copy 2>/dev/null | cut -c1-300 | sort | uniq -c | sort -k2 | head -60" > "$DST/cluster/$b/rs-log-excerpt.txt"
  for m in $(ssh pc72 "ls -d $RF/cluster/out/$b/mem-*"); do
    ssh pc72 "grep -E '^Total|Internal \(' $m/nmt.txt" > "$DST/cluster/$b/$(basename "$m")/nmt-excerpt.txt" 2>/dev/null
  done
done
du -sh "$DST"
