#!/bin/bash
# Cluster tier, B3e steps 1-7 (runs A/B/C) or step 9 (P), with amendments AM2, AM4-AM7. Usage: run-cluster.sh <ID> <scaling_parameters> [P]
# Every command is logged (set -x); the driver log is the evidence.
set -x
ID=$1; SP=$2; MODE=${3:-normal}
R=/mydata/jingsong-cass-s4/o238
SRC=$R/node-src
RUN=$R/cluster/$ID
mkdir -p $RUN/{data,commitlog,hints,saved_caches,cdc,logs,readings}
ts() { date +%s%3N; }
NT="$SRC/bin/nodetool"
# --- yaml (B3a, B3b) from the pristine base conf
cp /mydata/s4/cassandra-base/conf/cassandra.yaml $SRC/conf/cassandra.yaml
python3 -I $R/harness/edit-yaml.py $SRC/conf/cassandra.yaml cluster_name="'ucs-levelmax'" num_tokens=16 listen_address=127.0.0.1 rpc_address=127.0.0.1 \
  data_file_directories=$RUN/data commitlog_directory=$RUN/commitlog hints_directory=$RUN/hints saved_caches_directory=$RUN/saved_caches \
  cdc_raw_directory=$RUN/cdc commitlog_total_space=1024MiB memtable_heap_space=256MiB concurrent_compactors=2 compaction_throughput=0MiB/s
EXTRA=""
if [ "$MODE" = P ]; then
  python3 -I $R/harness/edit-yaml.py $SRC/conf/cassandra.yaml authenticator=PasswordAuthenticator data_disk_usage_max_disk_size=2GiB \
    data_disk_usage_percentage_warn_threshold=40 data_disk_usage_percentage_fail_threshold=50
  EXTRA="-Dcassandra.disk_usage.monitor_interval_ms=1000"
fi
diff /mydata/s4/cassandra-base/conf/cassandra.yaml $SRC/conf/cassandra.yaml > $RUN/readings/yaml-diff.txt
cat $RUN/readings/yaml-diff.txt
# --- ports free, nothing running
ss -ltn | grep -E ':(7000|7199|9042|9091) ' && { echo "PORT BUSY"; exit 2; }
pgrep -f CassandraDaemon && { echo "DAEMON ALREADY RUNNING"; exit 2; }
# --- step 1: start, wait (AM4)
cd $SRC
ulimit -n 100000
echo "START $(ts)"
MAX_HEAP_SIZE=2G CASSANDRA_LOG_DIR=$RUN/logs JVM_EXTRA_OPTS="$EXTRA" bin/cassandra -p $RUN/c.pid > $RUN/logs/start.out 2>&1
sleep 2
for i in $(seq 1 80); do
  kill -0 $(cat $RUN/c.pid) 2>/dev/null || { echo "DAEMON DIED"; tail -50 $RUN/logs/system.log; exit 3; }
  if $NT status 2>/dev/null | grep -q '^UN' && ss -ltn | grep -q ':9042 '; then echo "UP $(ts)"; break; fi
  sleep 3
done
ss -ltn | grep -q ':9042 ' || { echo "START TIMEOUT"; exit 3; }
ps -o pid,args -p $(cat $RUN/c.pid) | tr ' ' '\n' | grep -E '^-Xm[sx]|disk_usage' 
STRESS="tools/bin/cassandra-stress"
CQLSH="bin/cqlsh 127.0.0.1"
if [ "$MODE" = P ]; then
  # AM6: wait for the default role
  for i in $(seq 1 24); do $CQLSH -u cassandra -p cassandra -e "LIST ROLES" && break; sleep 5; done
  $CQLSH -u cassandra -p cassandra -e "CREATE ROLE stressuser WITH PASSWORD='stress' AND LOGIN=true;"
  $CQLSH -u cassandra -p cassandra -e "LIST ROLES"
  ADMMODE="-mode native cql3 user=cassandra password=cassandra"
  USRMODE="-mode native cql3 user=stressuser password=stress"
  CQLSH="$CQLSH -u cassandra -p cassandra"
fi
# --- step 2: schema
$STRESS write n=1 cl=ONE -col n=FIXED\(1\) size=FIXED\(1024\) -schema replication\(factor=1\) -rate threads=1 -node 127.0.0.1 $ADMMODE > $RUN/readings/stress-schema.out 2>&1
tail -5 $RUN/readings/stress-schema.out
# --- step 3: table options
$CQLSH -e "ALTER TABLE keyspace1.standard1 WITH compression = {'enabled':'false'} AND compaction = {'class':'UnifiedCompactionStrategy','scaling_parameters':'$SP','flush_size_override':'64MiB','base_shard_count':'1','sstable_growth':'1'}; TRUNCATE keyspace1.standard1;"
$CQLSH -e "DESCRIBE TABLE keyspace1.standard1" | grep -E "compaction|compression" | tee $RUN/readings/table-options.txt
# --- step 4: TRACE + du loop
$NT setlogginglevel org.apache.cassandra.db.compaction.UnifiedCompactionStrategy TRACE
$NT getlogginglevels | grep -i unified
(while true; do echo "$(date +%s) $(du -sb $RUN/data/keyspace1 | cut -f1) $(du -sbc $RUN/data/system* | tail -1 | cut -f1)"; sleep 30; done) > $RUN/readings/du.log 2>&1 &
DUPID=$!; echo $DUPID > $RUN/du.pid
waitq() {  # AM5
  local t0=$(date +%s) q=0
  while [ $(( $(date +%s) - t0 )) -lt 900 ]; do
    out=$($NT compactionstats 2>&1)
    if echo "$out" | grep -qE '^pending tasks[: ]+0 *$' && ! echo "$out" | grep -qi 'compaction type'; then q=$((q+1)); else q=0; fi
    [ $q -ge 2 ] && { echo "QUIESCENT after $(( $(date +%s) - t0 )) s"; return 0; }
    sleep 10
  done
  echo "QUIESCE TIMEOUT (900 s)"; echo "$out"; return 1
}
readings() {  # B3e 5.3
  local tag=$1 f=$RUN/readings/$1.txt
  { echo "== $tag $(ts) $(date -u +%FT%T)"
    $NT tablestats keyspace1.standard1 | grep -E 'SSTable count|Space used \(live\)|Space used \(total\)|Number of partitions'
    echo "du keyspace1: $(du -sb $RUN/data/keyspace1 | cut -f1)"; echo "du keyspace1 snapshots: $(du -sbc $RUN/data/keyspace1/*/snapshots 2>/dev/null | tail -1 | cut -f1)"
    echo "du system*: $(du -sbc $RUN/data/system* | tail -1 | cut -f1)"
    ls -l $RUN/data/keyspace1/standard1-*/*-Data.db
    echo "-- last Level lines (debug.log)"; grep 'Level: W:' $RUN/logs/debug.log | tail -12
  } > $f 2>&1
  cat $f
}
stressrun() {  # step 5.1 with AM7
  local tag=$1 n=$2 pop=$3 mode=$4
  echo "STRESS $tag start $(ts)"
  $STRESS write n=$n cl=ONE -pop seq=$pop -col n=FIXED\(1\) size=FIXED\(1024\) -rate threads=32 -errors ignore -node 127.0.0.1 $mode > $RUN/stress-$tag.full 2>&1
  echo "STRESS $tag exit $? end $(ts)"
  { head -40 $RUN/stress-$tag.full | grep -v -iE 'exception|error' ; echo "...."; sed -n '/^Results:/,$p' $RUN/stress-$tag.full | head -40
    echo "error-lines: $(grep -ciE 'exception|error' $RUN/stress-$tag.full)"
    echo "distinct error messages:"; grep -iE 'exception|error' $RUN/stress-$tag.full | sed -E 's/[0-9]+/N/g' | sort | uniq -c | sort -rn | head -8
  } > $RUN/readings/stress-$tag.txt
  ls -l $RUN/stress-$tag.full; rm -f $RUN/stress-$tag.full
  cat $RUN/readings/stress-$tag.txt | sed -n '/^Results:/,$p'
}
if [ "$MODE" = P ]; then
  stressrun P 4000000 1..4000000 "$USRMODE"
  $NT flush keyspace1 standard1
  waitq
  readings P-final
  grep -hE 'disk usage|Guardrail' $RUN/logs/system.log | head -20 > $RUN/readings/guardrail-lines.txt; cat $RUN/readings/guardrail-lines.txt
else
  i=0
  for spec in "1000000 1..1000000" "1000000 1000001..2000000" "2000000 2000001..4000000"; do
    i=$((i+1)); set -- $spec
    stressrun ph$i $1 $2 ""
    $NT flush keyspace1 standard1
    waitq
    readings cp$i
  done
  # step 6
  echo "COMPACT start $(ts)"; $NT compact keyspace1 standard1; echo "COMPACT exit $? end $(ts)"
  waitq
  sleep 15
  readings compacted
fi
grep -E 'Compacted \(|Compacting \(' $RUN/logs/debug.log | grep -i standard1 | sed -E 's/^(.{0,400}).*/\1/' > $RUN/readings/compaction-lines.txt
grep -c 'Level: W:' $RUN/logs/debug.log
grep 'Level: W:' $RUN/logs/debug.log > $RUN/readings/level-lines.txt
# step 7: cleanup
kill $DUPID; sleep 1
$NT stopdaemon
for i in $(seq 1 30); do kill -0 $(cat $RUN/c.pid) 2>/dev/null || break; sleep 2; done
kill -0 $(cat $RUN/c.pid) 2>/dev/null && { kill $(cat $RUN/c.pid); sleep 30; kill -9 $(cat $RUN/c.pid); }
echo "pgrep:"; pgrep -fa 'CassandraDaemon|cassandra-stress|UCSLevelMaxProbeTest' || echo none
gzip -c $RUN/logs/system.log > $RUN/readings/system.log.gz
du -sb $RUN/data; rm -rf $RUN/{data,commitlog,hints,saved_caches,cdc}/*
echo "END $(ts)"
