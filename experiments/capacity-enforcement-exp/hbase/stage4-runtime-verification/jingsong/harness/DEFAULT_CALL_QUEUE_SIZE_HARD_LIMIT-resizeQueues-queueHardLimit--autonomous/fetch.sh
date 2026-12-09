#!/usr/bin/env bash
# Stage-4 o51: copy small cluster readings from the node run folder to run1/cluster/<boot>/ on pc63 (written after the
# freeze; not an instrument, it only copies). Usage: fetch.sh
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit-run1
DST=~/writeup-hbase/s4/o51/run1/cluster
mkdir -p "$DST"
for f in $(ssh pc72 "ls $RF/cluster/cluster-run-boot-*.log"); do
  ssh pc72 "grep -v '+ javac\|zookeeper.ZooKeeper\|zookeeper.ClientCnxn\|^20..-..-..T\|^	at \|^java.net' $f | cut -c1-400" > "$DST/$(basename "$f")"
done
ssh pc72 "grep -v '^\[INFO\] *$' $RF/chain-run1.out | grep -E 'CHAIN|^===' " > "$DST/chain-run1-steps.txt"
for b in K0 K1 K2 K3; do
  mkdir -p "$DST/$b"
  ssh pc72 "cd $RF/cluster/out/$b && tar cf - marks.txt samples.txt mem.txt jmx-points.txt updates.txt qf-*.out rs-instantiated.txt rs-allocator.txt rs-cmdline.txt rs-conf-keys.txt conf-*-hbase-*.* shell-update-*.out mem-*/histogram-excerpt.txt 2>/dev/null" | tar xf - -C "$DST/$b"
  ssh pc72 "cd $RF/cluster/out/$b && grep -hE 'Instantiated|Requested soft limit|Reloading the configuration|buffer allocation|ERROR|CallQueueTooBig|OutOfMemory' rs.log.copy 2>/dev/null | cut -c1-400 | sort | uniq -c | sort -k2 | head -60" > "$DST/$b/rs-log-excerpt.txt"
  for m in $(ssh pc72 "ls -d $RF/cluster/out/$b/mem-*"); do
    ssh pc72 "grep -E '^Total|Internal \(' $m/nmt.txt" > "$DST/$b/$(basename "$m")/nmt-excerpt.txt" 2>/dev/null
  done
done
du -sh "$DST"
