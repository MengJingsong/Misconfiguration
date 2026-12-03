#!/bin/bash
# Cluster tier B3e for o237 (amended 2026-12-02). Run detached on the node; logs every command.
set -u
O=/mydata/jingsong-cass-s4/o237; RUN=$O/run; L=$O/logs; S=$RUN/src; NT=$S/bin/nodetool
mkdir -p $RUN $L
exec > >(tee -a $L/cluster.log) 2>&1
ms(){ date +%s%3N; }
log(){ echo "[$(date '+%F %T') $(ms)] $*"; }
SAMPLER=""
start_sampler(){ bash $O/harness/sampler.sh $1 $2 & SAMPLER=$!; log "sampler $SAMPLER -> $2"; }
stop_sampler(){ [ -n "$SAMPLER" ] && kill $SAMPLER 2>/dev/null; wait $SAMPLER 2>/dev/null; SAMPLER=""; }
record(){ # $1 KS $2 tag
  st=$($NT tablestats $1.standard1 2>&1)
  log "RECORD $2 ks=$1 count=$(echo "$st"|awk -F: '$1~/^[ \t]*SSTable count$/{gsub(/ /,"",$2);print $2}') live=$(echo "$st"|awk -F: '/Space used \(live\)/{gsub(/ /,"",$2);print $2}') total=$(echo "$st"|awk -F: '/Space used \(total\)/{gsub(/ /,"",$2);print $2}') du=$(du -sb $RUN/data/$1 2>/dev/null|cut -f1)"
}
wait_quiet(){ # 0 pending and no active compaction for 60 s, cap 30 min
  local start=$(date +%s) qsince=""
  while true; do
    now=$(date +%s)
    if [ $((now-start)) -ge 1800 ]; then log "WAIT_QUIET CAP REACHED (30 min)"; return 1; fi
    cs=$($NT compactionstats 2>&1)
    p=$(echo "$cs" | awk '/pending tasks/{print $3}')
    act=$(echo "$cs" | grep -c '%')
    if [ "$p" = "0" ] && [ "$act" = "0" ]; then
      [ -z "$qsince" ] && qsince=$now
      if [ $((now-qsince)) -ge 60 ]; then log "quiet for 60 s (waited $((now-start)) s)"; return 0; fi
    else qsince=""; fi
    sleep 5
  done
}
pass(){ # $1 KS $2 P $3 LO $4 HI $5 tag
  timeout 300 $S/tools/bin/cassandra-stress write n=20000 no-warmup cl=ONE \
    -pop seq=$3..$4 -col n=FIXED\(1\) size=FIXED\(1024\) -rate threads=16 -node 127.0.0.1 \
    -schema keyspace=$1 "replication(factor=1)" "compaction(strategy=UnifiedCompactionStrategy,scaling_parameters=$2)" \
    > $L/stress-cur.log 2>&1
  rc=$?
  { echo "== $5 rc=$rc"; grep -E '^(Op rate|Partition rate|Row rate|Total partitions|Total errors|Total operation time)' $L/stress-cur.log; } >> $L/stress-$1.log
  $NT flush $1 standard1
  log "FLUSH $5 ks=$1 rc=$rc $(grep -E '^Total errors' $L/stress-cur.log | tr -s ' ')"
}
dbgmark(){ wc -l < $S/logs/debug.log; }
dbgcut(){ # $1 from-line $2 out
  tail -n +$(( $1 + 1 )) $S/logs/debug.log | grep -E 'Level [0-9]+ sstables [0-9]+ max overlap' > $2; log "debug level lines -> $2 ($(wc -l < $2))"; }

set -x
date; hostname; uname -m -r; java -version
[ -d $S ] || cp -a /mydata/s4/cassandra-base $S
ls $S/build/classes/stress | head -2
# yaml (B3a)
python3 - $S/conf/cassandra.yaml $RUN <<'PY'
import sys,re
p,run=sys.argv[1],sys.argv[2]; s=open(p).read()
for k in ['data_file_directories','commitlog_directory','saved_caches_directory','hints_directory','cdc_raw_directory','commitlog_total_space','concurrent_compactors','compaction_throughput','auto_snapshot']:
    s=re.sub(r'(?m)^%s:.*\n(?:[ \t]+- .*\n)*'%k,'',s)
s+=f"""
# stage-4 o237 (B3a)
data_file_directories:
    - {run}/data
commitlog_directory: {run}/commitlog
saved_caches_directory: {run}/saved_caches
hints_directory: {run}/hints
cdc_raw_directory: {run}/cdc_raw
commitlog_total_space: 2048MiB
concurrent_compactors: 1
compaction_throughput: 64MiB/s
auto_snapshot: false
"""
open(p,'w').write(s)
PY
grep -nE '^(data_file_directories|    - /mydata|commitlog_directory|saved_caches_directory|hints_directory|cdc_raw_directory|commitlog_total_space|concurrent_compactors|compaction_throughput|auto_snapshot|incremental_backups|memtable_allocation_type)' $S/conf/cassandra.yaml
ss -ltn | grep -E ':(7000|7199|9042) ' && { log "PORT BUSY"; exit 1; }
ulimit -n 100000
export MAX_HEAP_SIZE=2G HEAP_NEWSIZE=400M
$S/bin/cassandra -p $RUN/cassandra.pid > $RUN/cassandra.out 2>&1
for i in $(seq 1 60); do sleep 5; pid=$(cat $RUN/cassandra.pid 2>/dev/null); kill -0 $pid 2>/dev/null || { log "DAEMON DIED"; tail -30 $RUN/cassandra.out; exit 1; }
  $NT status 2>/dev/null | grep -q '^UN' && $NT statusbinary 2>/dev/null | grep -q running && break; done
$NT status; $NT statusbinary
$NT setlogginglevel org.apache.cassandra.db.compaction.UnifiedCompactionStrategy DEBUG
$NT getlogginglevels | grep -i unified
set +x
for P in ${PLIST:-L4 T4 T8 T16}; do
  KS=ucs_$(echo $P | tr A-Z a-z)
  log "===== P=$P KS=$KS Phase A"
  $NT setcompactionthroughput 1; $NT getcompactionthroughput
  m=$(dbgmark); start_sampler $KS $L/samples-$KS-A.csv
  for i in $(seq 1 32); do pass $KS $P 1 20000 "A$i"; [ $i = 1 ] && record $KS "A-first-flush(S)"; done
  record $KS A-end; stop_sampler; dbgcut $m $L/levels-$KS-A.txt
  log "===== P=$P Phase B"
  m=$(dbgmark); start_sampler $KS $L/samples-$KS-B.csv
  $NT setcompactionthroughput 0; $NT getcompactionthroughput
  wait_quiet; record $KS B-quiescent
  timeout 1800 $NT compact $KS standard1; log "compact rc=$?"
  wait_quiet; record $KS B-after-compact; stop_sampler; dbgcut $m $L/levels-$KS-B.txt
  timeout 300 $S/bin/cqlsh --request-timeout=120 -e "DROP KEYSPACE $KS"; log "drop rc=$?"; sleep 5
  log "du after drop: $(du -sb $RUN/data/$KS 2>/dev/null | cut -f1)"
done
# Phase C, run for the four keyspaces concurrently (time deviation, 2026-12-02): throughput 0, the four passes of round i
# run at once, then each keyspace is flushed; quiescence, records, major compaction per keyspace, records, drops.
KUS=""; for P in ${PLIST:-L4 T4 T8 T16}; do KUS="$KUS ucs_$(echo $P | tr A-Z a-z)_u"; done
log "===== Phase C (concurrent) KS=$KUS"
$NT setcompactionthroughput 0; $NT getcompactionthroughput
m=$(dbgmark); bash $O/harness/sampler-multi.sh $L/samples-C.csv $KUS & SAMPLER=$!
for i in $(seq 0 31); do
  for P in ${PLIST:-L4 T4 T8 T16}; do KU=ucs_$(echo $P | tr A-Z a-z)_u
    ( timeout 300 $S/tools/bin/cassandra-stress write n=20000 no-warmup cl=ONE \
      -pop seq=$((i*20000+1))..$(((i+1)*20000)) -col n=FIXED\(1\) size=FIXED\(1024\) -rate threads=16 -node 127.0.0.1 \
      -schema keyspace=$KU "replication(factor=1)" "compaction(strategy=UnifiedCompactionStrategy,scaling_parameters=$P)" \
      > $L/stress-cur-$KU.log 2>&1; echo "rc=$?" >> $L/stress-cur-$KU.log ) &
  done; wait $(jobs -p | grep -v "^$SAMPLER$")
  for KU in $KUS; do { echo "== C$((i+1)) $(tail -1 $L/stress-cur-$KU.log)"; grep -E '^(Op rate|Total partitions|Total errors|Total operation time)' $L/stress-cur-$KU.log; } >> $L/stress-$KU.log
    $NT flush $KU standard1; log "FLUSH C$((i+1)) ks=$KU $(tail -1 $L/stress-cur-$KU.log) $(grep -E '^Total errors' $L/stress-cur-$KU.log | tr -s ' ')"; done
  [ $i = 0 ] && for KU in $KUS; do record $KU "C-first-flush(S)"; done
done
for KU in $KUS; do record $KU C-end-load; done
wait_quiet; for KU in $KUS; do record $KU C-quiescent; done
for KU in $KUS; do timeout 1800 $NT compact $KU standard1; log "compact $KU rc=$?"; done
wait_quiet; for KU in $KUS; do record $KU C-after-compact; done
stop_sampler; dbgcut $m $L/levels-C.txt
for KU in $KUS; do timeout 300 $S/bin/cqlsh --request-timeout=120 -e "DROP KEYSPACE $KU"; log "drop $KU rc=$?"; done
sleep 5; log "du after drops: $(du -sb $RUN/data 2>/dev/null | cut -f1); df: $(df -h /mydata | tail -1)"
$NT setcompactionthroughput 64
log "ALL DONE; stopping node"
$NT drain; kill $(cat $RUN/cassandra.pid); sleep 15; ps -eo pid,cmd | grep '[C]assandraDaemon' || log "no CassandraDaemon left"
log "END"
