#!/bin/bash
# o208 cluster tier, one run per call: cluster.sh setup | R0 | R1 | R2 | RC   (B3a-B3e + S4-A1(b)(c), S4-A2)
set -u
W=/mydata/jingsong-cass-s4/o208; RUN=$W/node; C=$W/cassandra
R=$1; OUT=$W/run1/cluster/$R; mkdir -p $OUT
exec > >(tee -a $OUT/run.log) 2>&1
run() { echo "+ [$(date +%s%3N)] $*"; eval "$@"; rc=$?; echo "  rc=$rc"; return $rc; }
die() { echo "STOP: $*"; stopnode; exit 1; }
NT="$C/bin/nodetool -p 17199"
CLIENT="java -cp $RUN/client:$C/build/lib/jars/* O208Client"
alive() { [ -f $RUN/pid ] && kill -0 $(cat $RUN/pid) 2>/dev/null; }
stopnode() {
  if alive; then run "$NT stopdaemon" || kill $(cat $RUN/pid); for i in $(seq 1 60); do alive || break; sleep 1; done; alive && kill -9 $(cat $RUN/pid); fi
  run "ps -eo pid,cmd | awk '/[C]assandraDaemon/ {print}'"
}
echo "== $R host $(hostname) $(uname -m) $(date)"
if [ "$R" = setup ]; then
  cd $C
  run "mkdir -p $RUN/{conf,data,commitlog,hints,saved_caches,cdc_raw,logs,client}"
  run "cp -r conf/* $RUN/conf/"
  run "sed -i 's/^JMX_PORT=\"7199\"/JMX_PORT=\"17199\"/' $RUN/conf/cassandra-env.sh"
  cat >> $RUN/conf/cassandra.yaml <<EOY
data_file_directories: [$RUN/data]
commitlog_directory: $RUN/commitlog
hints_directory: $RUN/hints
saved_caches_directory: $RUN/saved_caches
cdc_raw_directory: $RUN/cdc_raw
memtable_heap_space: 2048MiB
read_request_timeout: 60000ms
EOY
  run "sed -i -e 's/^storage_port: 7000/storage_port: 17000/' -e 's/^native_transport_port: 9042/native_transport_port: 19042/' -e 's/^authenticator: AllowAllAuthenticator/authenticator: PasswordAuthenticator/' -e 's/^authorizer: AllowAllAuthorizer/authorizer: CassandraAuthorizer/' -e 's/- seeds: \"127.0.0.1:7000\"/- seeds: \"127.0.0.1:17000\"/' $RUN/conf/cassandra.yaml"
  run "grep -nE '^(storage_port|native_transport_port|authenticator|authorizer|data_file_directories|memtable_heap_space|read_request_timeout|incremental_backups)|seeds:' $RUN/conf/cassandra.yaml"
  run "grep -n '^JMX_PORT' $RUN/conf/cassandra-env.sh"
  run "cp $RUN/conf/cassandra.yaml $RUN/conf/cassandra.yaml.base"
  run "cp $W/harness/O208Client.java $RUN/client/ && cd $RUN/client && javac -cp \"$C/build/lib/jars/*\" O208Client.java && ls $RUN/client"
  exit 0
fi
case $R in
  R0) LINES="";;
  R1) LINES=$'partition_size_fail_threshold: 64MiB\ncollection_size_fail_threshold: 4MiB\nitems_per_collection_fail_threshold: 256';;
  R2) LINES=$'partition_size_fail_threshold: 16MiB\ncollection_size_fail_threshold: 1MiB\nitems_per_collection_fail_threshold: 100';;
  RC) LINES=$'partition_size_fail_threshold: 16MiB\ncollection_size_fail_threshold: 1MiB\nitems_per_collection_fail_threshold: 100\ncolumn_value_size_fail_threshold: 32KiB';;
  *) echo "unknown run"; exit 2;;
esac
alive && die "a node is already running"
run "ss -ltn | grep -E ':(17000|19042|17199)\b'" && die "port busy"
run "df -h /mydata | tail -1"
cd $C
run "cp $RUN/conf/cassandra.yaml.base $RUN/conf/cassandra.yaml"
[ -n "$LINES" ] && printf '%s\n' "$LINES" >> $RUN/conf/cassandra.yaml
run "tail -12 $RUN/conf/cassandra.yaml"
run "rm -rf $RUN/data/* $RUN/commitlog/* $RUN/hints/* $RUN/saved_caches/* $RUN/logs/* $RUN/pid"
ulimit -n 100000
T0=$(date +%s)
run "CASSANDRA_CONF=$RUN/conf CASSANDRA_LOG_DIR=$RUN/logs MAX_HEAP_SIZE=4G HEAP_NEWSIZE=800M bin/cassandra -p $RUN/pid > $OUT/start.out 2>&1"
for i in $(seq 1 90); do
  grep -q 'Starting listening for CQL clients' $RUN/logs/system.log 2>/dev/null && break
  sleep 2; alive || { [ -f $RUN/pid ] || sleep 3; alive || die "daemon died during start"; }
done
grep -q 'Starting listening for CQL clients' $RUN/logs/system.log || die "start timeout"
echo "started after $(( $(date +%s) - T0 )) s"
run "$NT getguardrailsconfig 2>&1 | grep -E 'partition_size|partition_tombstones|collection_size|items_per_collection|column_value_size' > $OUT/guardrailsconfig.txt; cat $OUT/guardrailsconfig.txt"
ok=0; for i in $(seq 1 18); do $CLIENT setup cassandra cassandra > $OUT/setup.out 2>&1 && { ok=1; break; }; sleep 5; done
run "cat $OUT/setup.out | tail -3"; [ $ok = 1 ] || die "setup failed"
run "$NT disableautocompaction s3o208"
run "$CLIENT rows o208 o208 2048 65536 2>&1 | grep -E '^O208|Exception' | cut -c1-400 | tail -5"
run "$CLIENT append o208 o208 512 16384 2>&1 | grep -E '^O208|Exception' | cut -c1-400 | tail -5"
[ $R = RC ] && run "$CLIENT whole o208 o208 128 16384 2>&1 | grep -E '^O208|Exception' | cut -c1-400 | tail -5"
run "$NT tablestats s3o208 | grep -E 'Table:|SSTable count|Memtable data size'"
measure() {
  tag=$1
  run "du -sb $RUN/data/s3o208/*/ ; ls -l $RUN/data/s3o208/*/*-Data.db 2>&1"
  run "$NT tablestats s3o208 | grep -E 'Table:|SSTable count|Space used \(live\)|Compacted partition maximum bytes'"
  run "grep -E 'Guardrail (partition_size|collection_size|items_per_collection|column_value_size) violated' $RUN/logs/system.log | cut -c1-400 > $OUT/violations-$tag.txt; cat $OUT/violations-$tag.txt"
  run "$CLIENT count o208 o208 2>&1 | grep -E '^O208|Exception' | cut -c1-400 | tail -5"
  run "grep -E '^(ERROR|WARN)' $RUN/logs/system.log | grep -v 'Guardrail' | cut -c1-300 | tail -15"
}
run "$NT flush s3o208"
measure flush
run "$NT compact s3o208"
measure compact
alive || die "daemon died"
stopnode
run "CASSANDRA_CONF=$RUN/conf tools/bin/sstablepartitions $RUN/data/s3o208/big-*/*-Data.db 2>&1 | tail -20"
run "CASSANDRA_CONF=$RUN/conf tools/bin/sstablepartitions $RUN/data/s3o208/coll-*/*-Data.db 2>&1 | tail -12"
run "cp $RUN/logs/system.log $RUN/logs/debug.log $OUT/ 2>/dev/null; ls -la $OUT"
run "ps -eo pid,cmd | awk '/[C]assandraDaemon|[O]208Client/ {print}'"
echo "== $R done $(date) ($(( $(date +%s) - T0 )) s)"
