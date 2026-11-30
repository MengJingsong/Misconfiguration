#!/bin/bash
# o167 cluster tier (case B3a-B3e, with amendments A5-A6 of 2026-11-29). Runs on the node after unit.sh.
set -uo pipefail
RUN=/mydata/jingsong-cass-s4/o167
C=$RUN/conf
mkdir -p $RUN/logs $RUN/inst
LOG=$RUN/logs/cluster.log
exec >>"$LOG" 2>&1
PID=
stop_node() {
  if [ -f $RUN/cassandra.pid ]; then P=$(cat $RUN/cassandra.pid); echo "+ [$(date +%s%3N)] stopping node pid $P"; kill $P 2>/dev/null
    for i in $(seq 1 90); do kill -0 $P 2>/dev/null || break; sleep 1; done
    kill -0 $P 2>/dev/null && { echo "node still alive after 90 s, kill -9"; kill -9 $P; sleep 2; }
    rm -f $RUN/cassandra.pid; fi
  echo "+ CassandraDaemon processes left:"; ps -eo pid,cmd | grep '[C]assandraDaemon' || echo none
}
trap 'stop_node; [ "$(cat $RUN/logs/cluster.status)" = DONE ] || echo FAILED > $RUN/logs/cluster.status' EXIT
step() { echo "+ [$(date +%s%3N)] $*"; eval "$@"; local rc=$?; echo "  -> rc=$rc [$(date +%s%3N)]"; if [ $rc -ne 0 ]; then echo "STOP: step failed: $*"; exit $rc; fi; }
echo "=== cluster tier start $(date) host=$(hostname) arch=$(uname -m)"
echo RUNNING > $RUN/logs/cluster.status
NT="$RUN/stock/bin/nodetool -p 17199"
CQ="$RUN/stock/bin/cqlsh 127.0.0.1 19042"
SI() { find $RUN/data/ks -path "*/$1-*" -name "*SI_$1_v_idx.db" -printf '%s\n' | awk -v t=$1 '{s+=$1} END {print t, "SI_bytes=" s+0, "SI_files=" NR}'; }
# B3a
step "test ! -e $C && cp -r $RUN/stock/conf $C"
step "sed -i -e 's/^storage_port: 7000/storage_port: 17000/' -e 's/^ssl_storage_port: 7001/ssl_storage_port: 17001/' -e 's/^native_transport_port: 9042/native_transport_port: 19042/' -e 's/127.0.0.1:7000/127.0.0.1:17000/' -e 's/^sasi_indexes_enabled: false/sasi_indexes_enabled: true/' $C/cassandra.yaml"
step "printf 'data_file_directories:\n    - $RUN/data\ncommitlog_directory: $RUN/commitlog\nhints_directory: $RUN/hints\nsaved_caches_directory: $RUN/saved_caches\ncdc_raw_directory: $RUN/cdc_raw\n' >> $C/cassandra.yaml"
step "sed -i 's/^JMX_PORT=\"7199\"/JMX_PORT=\"17199\"/' $C/cassandra-env.sh"
step "grep -nE '^(storage_port|ssl_storage_port|native_transport_port|sasi_indexes_enabled|data_file_directories|commitlog_directory|hints_directory|saved_caches_directory|cdc_raw_directory)|seeds:|^    - $RUN' $C/cassandra.yaml; grep -n '^JMX_PORT' $C/cassandra-env.sh"
step "! ss -ltn | grep -E ':(17000|17001|19042|17199) '"
# A6
ulimit -n 100000 && echo "ulimit -n now $(ulimit -n)"
# B3e step 1
step "cd $RUN/stock && CASSANDRA_CONF=$C CASSANDRA_LOG_DIR=$RUN/logs MAX_HEAP_SIZE=4G HEAP_NEWSIZE=800M bin/cassandra -p $RUN/cassandra.pid </dev/null > $RUN/logs/cassandra-start.out 2>&1"
up=0
for i in $(seq 1 120); do
  sleep 3
  [ -f $RUN/cassandra.pid ] && PID=$(cat $RUN/cassandra.pid)
  if [ -n "$PID" ] && ! kill -0 $PID 2>/dev/null; then echo "STOP: daemon died during start"; tail -30 $RUN/logs/system.log; exit 1; fi
  if $NT status 2>/dev/null | grep -q '^UN' && [ "$($NT statusbinary 2>/dev/null)" = running ]; then up=1; break; fi
done
[ $up = 1 ] || { echo "STOP: node not up after 360 s"; exit 1; }
echo "node up pid=$PID at $(date +%s%3N)"; $NT status
# step 2
gen() { python3 -c "import sys;N,L,a=map(int,sys.argv[1:]);[print(f'{i},{str(i).zfill(L)}') for i in range(a,a+N)]" $2 $3 $4 > $RUN/$1.csv; }
step "gen t16 100000 16 0 && gen t16m 1000000 16 0 && gen t256 100000 256 0 && gen h1 50000 16 0 && gen h2 50000 16 50000 && wc -l $RUN/*.csv && head -2 $RUN/t16.csv && tail -1 $RUN/h2.csv"
# step 3
{
echo "CREATE KEYSPACE ks WITH replication = {'class':'SimpleStrategy','replication_factor':1};"
for t in t16 t16m t256 pc_def pc_cap; do
  echo "CREATE TABLE ks.$t (id bigint PRIMARY KEY, v text) WITH compaction = {'class':'SizeTieredCompactionStrategy','enabled':'false'};"
  if [ $t = pc_cap ]; then o="{'mode':'PREFIX','max_compaction_flush_memory_in_mb':'1'}"; else o="{'mode':'PREFIX'}"; fi
  echo "CREATE CUSTOM INDEX ${t}_v_idx ON ks.$t (v) USING 'org.apache.cassandra.index.sasi.SASIIndex' WITH OPTIONS = $o;"
done
} > $RUN/schema.cql
step "cat $RUN/schema.cql && $CQ -f $RUN/schema.cql"
step "$CQ -e 'DESCRIBE INDEX ks.pc_cap_v_idx; DESCRIBE INDEX ks.pc_def_v_idx'"
# step 4
hist_loop() { while [ -e $RUN/inst/flushing ]; do echo "--- $(date +%s%3N)"; jcmd $PID GC.class_histogram 2>&1 | grep -E 'OnDiskIndexBuilder\$Mutable(Data)?Block( |$)'; done; }
for t in t16 t256 t16m; do
  step "$CQ -e \"COPY ks.$t (id, v) FROM '$RUN/$t.csv' WITH CHUNKSIZE=5000\" 2>&1 | tail -4"
  if [ $t = t16m ]; then touch $RUN/inst/flushing; hist_loop > $RUN/inst/inst3-histogram.txt 2>&1 & HL=$!; fi
  step "$NT flush ks $t"
  if [ $t = t16m ]; then rm -f $RUN/inst/flushing; wait $HL; echo "inst3 samples: $(grep -c '^---' $RUN/inst/inst3-histogram.txt), lines with Mutable*Block: $(grep -vc '^---' $RUN/inst/inst3-histogram.txt)"; fi
  step "SI $t | tee -a $RUN/inst/inst1-si.txt"
  step "find $RUN/data/ks -path '*/$t-*' -name '*Data.db' -printf '%f %s\n' | tee -a $RUN/inst/sstables.txt"
done
# step 5
for t in pc_def pc_cap; do
  step "$CQ -e \"COPY ks.$t (id, v) FROM '$RUN/h1.csv' WITH CHUNKSIZE=5000\" 2>&1 | tail -4"
  step "$NT flush ks $t"
  step "$CQ -e \"COPY ks.$t (id, v) FROM '$RUN/h2.csv' WITH CHUNKSIZE=5000\" 2>&1 | tail -4"
  step "$NT flush ks $t"
  step "SI $t | sed 's/^/before-compact /' | tee -a $RUN/inst/inst1-si.txt"
  step "$NT compact ks $t"
  sleep 5
  step "SI $t | tee -a $RUN/inst/inst1-si.txt"
  step "find $RUN/data/ks -path '*/$t-*' -name '*Data.db' -printf '%f %s\n' | tee -a $RUN/inst/sstables.txt"
  step "echo \"$t segment_flush_lines=\$(grep -c \"Flushed index segment .*SI_${t}_v_idx\" $RUN/logs/system.log)\" | tee -a $RUN/inst/inst2-segments.txt"
  step "echo \"$t temp_segment_files_left=\$(find $RUN/data/ks -name \"*SI_${t}_v_idx.db_*\" | wc -l)\" | tee -a $RUN/inst/inst2-segments.txt"
done
grep "Flushed index segment" $RUN/logs/system.log > $RUN/inst/segment-lines.txt
echo "+ sanity query (not in design):"; $CQ -e "SELECT count(*) FROM ks.t16 WHERE v LIKE '00000000000012%'; SELECT id FROM ks.pc_cap WHERE v = '0000000000099999';" || true
#step "$CQ -e \"SELECT count(*) FROM ks.t16 WHERE v LIKE '00000000000012%'; SELECT id FROM ks.pc_cap WHERE v = '0000000000099999';\""
echo "+ log checks:"; grep -cE "SASI indexes are disabled|Failed to build index segment" $RUN/logs/system.log; grep -c '^ERROR' $RUN/logs/system.log; grep '^ERROR' $RUN/logs/system.log | head -5
$NT tablestats ks > $RUN/inst/tablestats.txt 2>&1
# step 6
stop_node
echo "=== cluster tier end $(date)"
echo DONE > $RUN/logs/cluster.status
