#!/bin/bash
# o239 cluster tier (B3e as amended 2026-12-02). Run on the node detached:
#   setsid nohup bash cluster.sh > /dev/null 2>&1 &   (log: $RUN/logs/cluster.log, data: $RUN/out/)
set -u
RUN=/mydata/jingsong-cass-s4/o239; C=$RUN/cassandra; O=$RUN/out
mkdir -p $O; exec > >(tee -a $RUN/logs/cluster.log) 2>&1
echo $$ > /mydata/s4/DRIVER-jingsong-c239.pid
ts() { date '+%F %T'; }
log() { echo "[$(ts) $(date +%s%3N)] $*"; }
cd $C
export MAX_HEAP_SIZE=2G HEAP_NEWSIZE=400M
NT="timeout 120 bin/nodetool"
CQ() { timeout 120 bin/cqlsh 127.0.0.1 --request-timeout=60 -e "$1"; }

# --- configuration (B3a) ---
sed -i -E 's/^cluster_name:.*/cluster_name: o239/; s/^auto_snapshot: true/auto_snapshot: false/; s/^# concurrent_compactors: 1/concurrent_compactors: 1/; s/^# commitlog_total_space: 8192MiB/commitlog_total_space: 1024MiB/' conf/cassandra.yaml
grep -nE '^(cluster_name|auto_snapshot|concurrent_compactors|commitlog_total_space|compaction_throughput):' conf/cassandra.yaml
log "ports in use (must be empty):"; ss -ltn | grep -E ':(7000|7199|9042|9091)\b'
ulimit -n 100000; log "ulimit -n $(ulimit -n)"; df -h /mydata | tail -1

# --- start (amended: no-swap scope, native-port check, bounded) ---
log "starting node"
systemd-run --user --scope -p MemorySwapMax=0 bin/cassandra -p $RUN/cassandra.pid > $O/start.log 2>&1
sleep 5; PID=$(cat $RUN/cassandra.pid); log "pid $PID"
for i in $(seq 1 60); do
  kill -0 $PID 2>/dev/null || { log "FATAL daemon died during start"; exit 1; }
  if ss -ltn | grep -q ':9042\b' && $NT status 2>/dev/null | grep -q '^UN'; then break; fi; sleep 5
done
ss -ltn | grep -q ':9042\b' || { log "FATAL not up after 300 s"; exit 1; }
log "node up; cgroup: $(cat /proc/$PID/cgroup)"; cat /sys/fs/cgroup$(cut -d: -f3 /proc/$PID/cgroup)/memory.swap.max 2>/dev/null | sed 's/^/memory.swap.max=/'
$NT setlogginglevel org.apache.cassandra.db.compaction.UnifiedCompactionStrategy DEBUG
$NT getlogginglevels | grep -i unified

mktable() {  # $1 = scaling_parameters
  CQ "DROP KEYSPACE IF EXISTS keyspace1;"
  CQ "CREATE KEYSPACE keyspace1 WITH replication = {'class':'SimpleStrategy','replication_factor':1};
   CREATE TABLE keyspace1.standard1 (key blob PRIMARY KEY, \"C0\" blob, \"C1\" blob, \"C2\" blob, \"C3\" blob, \"C4\" blob)
     WITH compression = {'enabled':'false'}
     AND compaction = {'class':'UnifiedCompactionStrategy','scaling_parameters':'$1','base_shard_count':'1'};"
  CQ "DESCRIBE TABLE keyspace1.standard1" | grep -o "scaling_parameters': '[^']*'" | sed "s/^/$RID in force: /"
  TID=$(CQ "SELECT id FROM system_schema.tables WHERE keyspace_name='keyspace1' AND table_name='standard1';" | grep -Eo '[0-9a-f]{8}-[0-9a-f-]{27}' | tr -d -)
  DIR=$C/data/data/keyspace1/standard1-$TID; log "$RID table dir $DIR"; ls -d $DIR
}
sample() {  # $1 = tag ; full sample (endfeed, settled, aftercompact)
  echo "$RID,$1,$(date +%s),$(du -sb $DIR | cut -f1),$(ls $DIR/*-Data.db 2>/dev/null | wc -l),$($NT tablestats keyspace1.standard1 | awk -F': ' '/Space used \(live\)/{print $2}'),$($NT compactionstats | awk '/pending tasks/{print $3}')" >> $O/samples.csv
  tail -1 $O/samples.csv
}
qsample() {  # $1 = tag ; per-batch sample (amended: du and count only)
  echo "$RID,$1,$(date +%s),$(du -sb $DIR | cut -f1),$(ls $DIR/*-Data.db 2>/dev/null | wc -l),," >> $O/samples.csv
}
bgsample() { while :; do echo "$RID,bg,$(date +%s),$(du -sb $DIR 2>/dev/null | cut -f1),$(ls $DIR/*-Data.db 2>/dev/null | wc -l)" >> $O/bg.csv; sleep 2; done; }
feed() {  # $1 = insert|overwrite, $2 = batches
  for i in $(seq 0 $(($2-1))); do
    if [ "$1" = insert ]; then lo=$((i*20000+1)); hi=$(((i+1)*20000)); else lo=1; hi=20000; fi
    timeout 300 tools/bin/cassandra-stress write n=20000 cl=ONE no-warmup -pop seq=$lo..$hi \
      -col n='FIXED(5)' size='FIXED(200)' -rate threads=8 -node 127.0.0.1 \
      -schema keyspace=keyspace1 > $O/$RID-stress-$i.txt 2>&1
    rc=$?; $NT flush keyspace1 standard1; qsample batch$i
    log "$RID batch $i rc=$rc $(grep -E 'Total errors' $O/$RID-stress-$i.txt | head -1) | $(tail -1 $O/samples.csv)"
    avail=$(df --output=avail -B1M /mydata | tail -1); [ $avail -lt 2048 ] && { log "ABORT disk < 2 GiB"; exit 2; }
  done
}
settle() { n=0; t0=$(date +%s); while [ $n -lt 3 ]; do sleep 10
  cs=$($NT compactionstats 2>&1)
  pend=$(echo "$cs" | awk '/^pending tasks/{print $3}')   # 5.0.9 prints a table row 'pending tasks  0', no colon
  if [ "$pend" = 0 ] && ! echo "$cs" | grep -q 'Compaction'; then n=$((n+1)); else n=0; fi
  [ $(( $(date +%s)-t0 )) -gt 900 ] && { log "$RID settle-timeout after 900 s"; echo "$cs"; break; }; done
  log "$RID settled after $(( $(date +%s)-t0 )) s"; }

run() {  # $1 RID  $2 scaling  $3 throughput  $4 mode  $5 batches
  RID=$1; log "=== $RID $2 thr=$3 $4 B=$5"; mktable $2; $NT setcompactionthroughput $3; $NT getcompactionthroughput
  tail -n0 -F logs/debug.log 2>/dev/null | grep --line-buffered 'max overlap' > $O/$RID-overlap.log & TL=$!
  bgsample & BG=$!
  feed $4 $5; sample endfeed
  $NT setcompactionthroughput 64; settle; sample settled
  kill $BG; wait $BG 2>/dev/null
}
endrun() { sleep 3; pkill -P $TL 2>/dev/null; kill $TL 2>/dev/null; pkill -f "tail -n0 -F logs/debug.log"; }

# amended order: the arms the verdict needs first, R6b (secondary reading) last
run R1 T4 64 insert 16; endrun
run R2 T16 64 insert 16; endrun
run R3 L4 64 insert 16; endrun
run R4 T4 1 overwrite 32; endrun
run R5 T16 1 overwrite 24; endrun
run R6 T4 64 overwrite 16
log "R6 positive control: nodetool compact"; timeout 900 bin/nodetool compact keyspace1 standard1; log "compact rc=$?"; settle; sample aftercompact; endrun
run R7 T4 64 insert 32; endrun
run R6b T16 64 overwrite 20; endrun

log "=== checks"
grep -h 'Total errors' $O/*-stress-*.txt | sort | uniq -c
$NT tpstats | grep -E 'MemtableFlushWriter|MUTATION|Pool Name'
$NT listsnapshots
$NT getlogginglevels | grep -i unified
log "DONE"
