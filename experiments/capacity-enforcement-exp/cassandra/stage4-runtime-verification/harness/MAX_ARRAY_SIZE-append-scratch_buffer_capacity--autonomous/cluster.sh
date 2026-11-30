#!/bin/bash
# Stage-4 harness, order 169, cluster tier (case file B3a-B3e, with the 2026-11-29 B3d poller amendment). Runs on the node.
# Usage: cluster.sh prep            (configure conf/cassandra.yaml once, compile the poller)
#        cluster.sh <R1|R2|R3>      (one run on a fresh data directory; stops the node at the end)
set -u
O=/mydata/jingsong-cass-s4/o169; C=$O/src; H=$O/harness; D=$O/s3c
NT=$C/bin/nodetool
ulimit -n 100000
log(){ echo "[$(date -u +%FT%T.%3NZ) $(date +%s%3N)] $*" | tee -a $L/commands.log; }
nodepid(){ cat $D/pid 2>/dev/null; }
alive(){ [ -n "$(nodepid)" ] && kill -0 $(nodepid) 2>/dev/null; }
stopnode(){
  log "stopdaemon"; $NT stopdaemon >> $L/stop.out 2>&1
  for i in $(seq 1 60); do alive || break; sleep 2; done
  if alive; then log "node still alive after stopdaemon - kill"; kill $(nodepid); sleep 10; alive && kill -9 $(nodepid); fi
  if ps -eo pid,cmd | grep '[C]assandraDaemon'; then log "LEFTOVER CassandraDaemon"; else log "no CassandraDaemon left"; fi
}
fail(){ log "FAIL: $*"; [ -n "${POLLER:-}" ] && kill $POLLER 2>/dev/null; [ -n "${RSSL:-}" ] && kill $RSSL 2>/dev/null; alive && stopnode; exit 5; }

if [ "$1" = prep ]; then
  L=$O/logs/cluster; mkdir -p $L
  cd $C
  cp -n conf/cassandra.yaml conf/cassandra.yaml.orig
  cp conf/cassandra.yaml.orig conf/cassandra.yaml
  sed -i 's/^listen_address: localhost$/listen_address: 127.0.0.1/; s/^rpc_address: localhost$/rpc_address: 127.0.0.1/' conf/cassandra.yaml
  cat >> conf/cassandra.yaml <<EOF

# --- stage-4 order 169 (case file B3a) ---
data_file_directories:
    - $D/data
commitlog_directory: $D/commitlog
saved_caches_directory: $D/saved_caches
hints_directory: $D/hints
cdc_raw_directory: $D/cdc
concurrent_compactors: 1
file_cache_enabled: false
EOF
  diff conf/cassandra.yaml.orig conf/cassandra.yaml | tee $L/yaml.diff
  mkdir -p $H/classes && javac -d $H/classes $H/DirectPoller.java && log "poller compiled"
  exit 0
fi

R=$1
case $R in R1) PK=1; UPD=40; F=5;; R2) PK=2; UPD=136; F=17;; R3) PK=3; UPD=160; F=20;; *) echo bad run; exit 1;; esac
L=$O/logs/cluster/$R; mkdir -p $L
log "cluster.sh $R pk=$PK updates=$UPD F=$F node=$(hostname) $(uname -m)"
for p in 7000 7199 9042 9091; do ss -ltn | grep -q ":$p " && fail "port $p busy"; done
ps -eo pid,cmd | grep -q '[C]assandraDaemon' && fail "a CassandraDaemon is already running"
rm -rf $D/data $D/commitlog $D/saved_caches $D/hints $D/cdc $C/logs; mkdir -p $D/data $D/commitlog $D/saved_caches $D/hints $D/cdc
df -h /mydata | tee -a $L/commands.log; free -g | tee -a $L/commands.log

# B3e step 1
log "start: MAX_HEAP_SIZE=12G MAX_DIRECT_MEMORY_SIZE=8G bin/cassandra -p $D/pid"
(cd $C && MAX_HEAP_SIZE=12G MAX_DIRECT_MEMORY_SIZE=8G bin/cassandra -p $D/pid > $L/start.out 2>&1)
sleep 5
up=0
for i in $(seq 1 90); do
  alive || fail "daemon died during start"
  if $NT status 2>/dev/null | grep -q '^UN' && $NT statusbinary 2>/dev/null | grep -q running; then up=1; break; fi
  sleep 4
done
[ $up = 1 ] || fail "node not UN/binary running"
log "node up pid=$(nodepid)"
ps -o args= -p $(nodepid) | tr ' ' '\n' | grep -E 'Xmx|Xms|MaxDirectMemorySize|UseG1GC|dob|DOB' | tee $L/jvm-flags.txt

# B3e step 2
log "schema"; python3 $H/writer.py $C schema 2>&1 | tee -a $L/schema.log; [ ${PIPESTATUS[0]} = 0 ] || fail schema
$NT disableautocompaction ks t 2>&1 | tee -a $L/commands.log
# B3e step 3
log "writer pk=$PK updates=$UPD F=$F"
python3 $H/writer.py $C write $PK $UPD $F > $L/writer.log 2>&1; rc=$?
tail -3 $L/writer.log | tee -a $L/commands.log; [ $rc = 0 ] || fail "writer rc=$rc"
$NT tablestats ks.t > $L/tablestats-before.txt 2>&1
ls -l $D/data/ks/t-*/ > $L/ls-before.txt
grep -E 'SSTable count|Space used \(live\)' $L/tablestats-before.txt | tee -a $L/commands.log
log "Data.db files before: $(ls $D/data/ks/t-*/*-Data.db | wc -l)"
grep -h 'MutationExceededMaxSize\|Mutation of' $C/logs/system.log | head -3 | tee -a $L/commands.log

# B3e step 4: baseline and compaction, with the 20 ms JMX poller and a 1 s RSS loop
java -cp $H/classes DirectPoller 127.0.0.1:7199 20 > $L/direct.csv 2> $L/poller.err & POLLER=$!
NP=$(nodepid)
( while kill -0 $NP 2>/dev/null; do echo "$(date +%s%3N),$(ps -o rss= -p $NP | tr -d ' ')"; sleep 1; done ) > $L/rss.csv & RSSL=$!
log "poller pid=$POLLER rss-loop pid=$RSSL; baseline 10 s"
sleep 5
log "sjk cross-check start"; $NT sjk mx -b 'java.nio:type=BufferPool,name=direct' -mg -f MemoryUsed > $L/sjk-baseline.txt 2>&1; log "sjk cross-check end: $(tail -1 $L/sjk-baseline.txt)"
sleep 5
log "COMPACT_START"
$NT compact ks t > $L/compact.out 2>&1; crc=$?
log "COMPACT_END rc=$crc"
head -5 $L/compact.out | tee -a $L/commands.log
$NT compactionstats > $L/compactionstats.txt 2>&1
for i in $(seq 1 60); do grep -q 'pending tasks: 0' $L/compactionstats.txt && break; sleep 2; $NT compactionstats > $L/compactionstats.txt 2>&1; done
log "compactionstats: $(head -1 $L/compactionstats.txt)"
sleep 10
kill $POLLER $RSSL 2>/dev/null; wait $POLLER $RSSL 2>/dev/null
log "poller lines $(wc -l < $L/direct.csv)"
# B3e step 5
$NT tablestats ks.t > $L/tablestats-after.txt 2>&1
ls -l $D/data/ks/t-*/ > $L/ls-after.txt
$NT compactionhistory > $L/compactionhistory.txt 2>&1
grep -E 'SSTable count|Space used \(live\)' $L/tablestats-after.txt | tee -a $L/commands.log
grep -n "PartitionSerializationException\|BufferOverflowException\|Direct buffer memory\|OutOfMemory" $C/logs/system.log > $L/system-grep.txt
log "system.log matches: $(wc -l < $L/system-grep.txt)"; head -5 $L/system-grep.txt | tee -a $L/commands.log
# B3e step 6
stopnode
cp $C/logs/system.log $L/system.log; gzip -f $L/system.log
cp $C/conf/cassandra.yaml $L/cassandra.yaml.used
rm -rf $D/data $D/commitlog $D/saved_caches $D/hints $D/cdc
log "cluster.sh $R done; data wiped"
