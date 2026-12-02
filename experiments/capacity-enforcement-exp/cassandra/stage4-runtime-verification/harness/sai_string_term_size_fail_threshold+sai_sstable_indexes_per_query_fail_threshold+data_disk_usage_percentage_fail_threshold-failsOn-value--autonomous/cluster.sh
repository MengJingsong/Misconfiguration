#!/bin/bash
# o207 cluster tier (case B3a-B3e + S4-A1(c), S4-A2). Runs ON ms0625, one step per call:
#   cluster.sh p1 <8KiB|64KiB|1MiB> | p2build | p2 <-1|100|50> | p3 <50|70|-1>
set -u
W=/mydata/jingsong-cass-s4/o207-r2; SRC=$W/cassandra; RUN=$W/n1; H=$W/harness
STEP=$1; FAIL=${2:-}; OUT=$W/run1/cluster/$STEP${FAIL:+-$FAIL}; mkdir -p $OUT
exec > >(tee -a $OUT/run.log) 2>&1
run() { echo "+ [$(date +%s%3N)] $*"; eval "$@"; rc=$?; echo "  rc=$rc"; return $rc; }
NT=$SRC/bin/nodetool
CQL="$SRC/bin/cqlsh 127.0.0.1"
export SRC RUN
alive() { [ -s $RUN/pid ] && kill -0 $(cat $RUN/pid) 2>/dev/null; }
savelogs() { mkdir -p $OUT/logs; cp $RUN/logs/system.log $RUN/logs/debug.log $RUN/logs/stdout $OUT/logs/ 2>/dev/null; gzip -f $OUT/logs/debug.log 2>/dev/null; true; }
fresh() {
  rm -rf $RUN && mkdir -p $RUN/{conf,data,commitlog,hints,saved_caches,cdc,logs}
  cp -r $SRC/conf/* $RUN/conf/
  cat >> $RUN/conf/cassandra.yaml <<EOY
cluster_name: 'o207'
data_file_directories: [ $RUN/data ]
commitlog_directory: $RUN/commitlog
hints_directory: $RUN/hints
saved_caches_directory: $RUN/saved_caches
cdc_raw_directory: $RUN/cdc
listen_address: 127.0.0.1
rpc_address: 127.0.0.1
memtable_heap_space: 1024MiB
commitlog_total_space: 512MiB
EOY
}
start() {   # S4-A1(c): ulimit, no swap, UN + statusbinary, fail fast, 300 s limit
  ulimit -n 100000
  rm -f $RUN/pid
  echo "+ [$(date +%s%3N)] start EXTRA='$EXTRA'"
  CASSANDRA_CONF=$RUN/conf CASSANDRA_LOG_DIR=$RUN/logs MAX_HEAP_SIZE=4G HEAP_NEWSIZE=800M JVM_EXTRA_OPTS="$EXTRA" \
    systemd-run --user --scope -q -p MemorySwapMax=0 $SRC/bin/cassandra -f > $RUN/logs/stdout 2>&1 < /dev/null &
  echo $! > $RUN/pid   # -f mode writes no pidfile; systemd-run --scope and bin/cassandra -f both exec, so $! is the JVM
  local t0=$(date +%s)
  until $NT status 2>/dev/null | grep -q '^UN' && $NT statusbinary 2>/dev/null | grep -q running; do
    sleep 3
    if [ -s $RUN/pid ] && ! alive; then echo "STOP: daemon died during start"; tail -30 $RUN/logs/system.log; savelogs; exit 1; fi
    [ $(( $(date +%s) - t0 )) -gt 300 ] && { echo "STOP: start timed out"; stop; savelogs; exit 1; }
  done
  echo "  started pid $(cat $RUN/pid) after $(( $(date +%s) - t0 )) s"
  ps -o pid,cmd -p $(cat $RUN/pid) | grep -q CassandraDaemon || { echo "STOP: pid $(cat $RUN/pid) is not the CassandraDaemon"; ps -eo pid,cmd | awk '/[C]assandraDaemon/'; exit 1; }
  cat /proc/$(cat $RUN/pid)/cgroup | head -1
}
stop() {
  if alive; then local p=$(cat $RUN/pid); kill $p; for i in $(seq 1 120); do kill -0 $p 2>/dev/null || break; sleep 1; done; kill -0 $p 2>/dev/null && kill -9 $p; fi
  sleep 1; run "ps -eo pid,cmd | awk '/[C]assandraDaemon/ {print substr(\$0,1,120)}'"
}
heap() { jcmd $(cat $RUN/pid) GC.run >/dev/null; jcmd $(cat $RUN/pid) GC.heap_info | grep -m1 -i 'used'; }
mx()   { $NT sjk mx -b "$1" -mg -f Value; }
settle() {  # flush, then wait for compactions with a 600 s limit (operational note)
  run "$NT flush verify"
  local t0=$(date +%s)
  until $NT compactionstats | grep -qE 'pending tasks:? +0( |$)'; do   # D4: 5.0 prints a table, not 'pending tasks: 0'
    sleep 5; [ $(( $(date +%s) - t0 )) -gt 600 ] && { echo "  compactionstats wait TIMED OUT after 600 s"; break; }
  done
  echo "  settle waited $(( $(date +%s) - t0 )) s"
}
echo "== $STEP $FAIL host $(hostname) $(uname -m) $(date) epoch_ms $(date +%s%3N)"
run "ss -ltn | grep -E ':(7000|7199|9042)\b'"
case $STEP in
p1)
  fresh
  run "printf 'sai_string_term_size_warn_threshold: 1KiB\nsai_string_term_size_fail_threshold: %s\n' $FAIL >> $RUN/conf/cassandra.yaml"
  EXTRA= start
  run "$CQL -e \"CREATE KEYSPACE verify WITH replication={'class':'SimpleStrategy','replication_factor':1}; CREATE TABLE verify.p1big (k int PRIMARY KEY, v text); CREATE INDEX p1big_v_idx ON verify.p1big (v) USING 'sai'; CREATE TABLE verify.p1small (k int PRIMARY KEY, v text); CREATE INDEX p1small_v_idx ON verify.p1small (v) USING 'sai';\""
  run "heap | tee $OUT/p1-$FAIL-heap0.txt"
  run "python3 -I $H/load.py p1 p1big 1000 65536 $OUT/probe-big-$FAIL.txt"
  run "python3 -I $H/load.py p1 p1small 1000 4096 $OUT/probe-small-$FAIL.txt"
  run "heap | tee $OUT/p1-$FAIL-heap1.txt"
  for t in p1big p1small; do
    run "echo $t \$(mx 'org.apache.cassandra.metrics:type=StorageAttachedIndex,keyspace=verify,table=$t,index=${t}_v_idx,scope=IndexMetrics,name=MemtableIndexBytes') | tee -a $OUT/p1-$FAIL-memidx.txt"
  done
  probe() { for t in big small; do echo "SELECT count(*) FROM verify.p1$t WHERE v = '$(cat $OUT/probe-$t-$FAIL.txt)';" > $OUT/q-$t.cql; run "$CQL -f $OUT/q-$t.cql | tee -a $OUT/p1-$FAIL-probe-$1.txt"; done; }
  saisize() { run "$CQL -e \"SELECT index_name, sstable_name, per_column_disk_size FROM system_views.sai_sstable_indexes WHERE keyspace_name='verify';\" | tee $OUT/p1-$FAIL-saiview-$1.txt"
              for t in p1big p1small; do run "echo $t \$(du -cb $RUN/data/verify/$t-*/*SAI* | tail -1) | tee -a $OUT/p1-$FAIL-saidu-$1.txt"; done; }
  probe memtable
  run "$NT flush verify"
  saisize flushed
  run "$NT tablestats verify | grep -E 'Table:|Space used \(live\)|SSTable count' | tee $OUT/p1-$FAIL-tablestats.txt"
  for t in p1big p1small; do run "echo $t base-nonSAI \$(find $RUN/data/verify/$t-*/ -maxdepth 1 -type f ! -name '*SAI*' -print0 | xargs -0 du -cb | tail -1) | tee -a $OUT/p1-$FAIL-basedu.txt"; done   # S4-A5
  run "grep -c 'is too large and cannot be indexed' $RUN/logs/system.log | tee $OUT/p1-$FAIL-logcount.txt"
  run "grep -m3 'is too large and cannot be indexed' $RUN/logs/system.log | cut -c1-300"
  if [ "$FAIL" = 1MiB ]; then
    stop
    run "printf 'sai_string_term_size_fail_threshold: 8KiB\n' >> $RUN/conf/cassandra.yaml"
    EXTRA= start
    run "$NT compact verify p1big"
    saisize compacted
    probe compacted
    run "grep -c 'is too large and cannot be indexed' $RUN/logs/system.log"
  fi
  stop; savelogs;;
p2build)
  fresh; EXTRA= start
  run "$CQL -e \"CREATE KEYSPACE verify WITH replication={'class':'SimpleStrategy','replication_factor':1}; CREATE TABLE verify.p2 (k int PRIMARY KEY, v int) WITH compaction={'class':'SizeTieredCompactionStrategy','enabled':'false'}; CREATE INDEX p2_v_idx ON verify.p2 (v) USING 'sai';\""
  for r in $(seq 0 199); do python3 -I $H/load.py p2i $r || echo "p2i $r rc=$?"; $NT flush verify p2 || echo "flush $r rc=$?"; done
  run "ls $RUN/data/verify/p2-*/ | grep -c 'Data.db'"
  stop; savelogs;;
p2)
  run "printf 'sai_sstable_indexes_per_query_warn_threshold: -1\nsai_sstable_indexes_per_query_fail_threshold: %s\n' $FAIL >> $RUN/conf/cassandra.yaml"
  EXTRA= start
  m3() { run "ls $RUN/data/verify/p2-*/ | grep -c 'Data.db' | tee $OUT/p2-$FAIL-count-$1.txt"
         run "du -sb $RUN/data/verify/p2-* | tee $OUT/p2-$FAIL-du-$1.txt"
         run "$CQL -e \"SELECT per_column_disk_size FROM system_views.sai_sstable_indexes WHERE keyspace_name='verify' AND table_name='p2';\" > $OUT/p2-$FAIL-saiview-$1.txt; awk '\$1 ~ /^[0-9]+\$/ {s+=\$1; n++} END {print \"sum=\" s, \"rows=\" n}' $OUT/p2-$FAIL-saiview-$1.txt | tee $OUT/p2-$FAIL-saisum-$1.txt"
         run "heap | tee $OUT/p2-$FAIL-heap-$1.txt"; }
  m3 before
  run "jcmd \$(cat $RUN/pid) JFR.start name=p2 settings=profile filename=$OUT/p2-$FAIL.jfr"
  run "python3 -I $H/load.py p2q 1000 | tee $OUT/p2-$FAIL-q.txt"
  run "jcmd \$(cat $RUN/pid) JFR.stop name=p2"
  run "jfr print --events jdk.ThreadAllocationStatistics $OUT/p2-$FAIL.jfr > $OUT/p2-$FAIL-alloc.txt"
  run "jfr print --json --events jdk.ThreadAllocationStatistics $OUT/p2-$FAIL.jfr > $OUT/p2-$FAIL-alloc.json"
  run "python3 -I $H/alloc.py $OUT/p2-$FAIL-alloc.json 1000 | tee $OUT/p2-$FAIL-alloc-sum.txt"
  run "heap | tee $OUT/p2-$FAIL-heap-after.txt"
  run "printf 'TRACING ON;\nSELECT k FROM verify.p2 WHERE v = 5;\n' > $OUT/trace.cql; $CQL -f $OUT/trace.cql > $OUT/p2-$FAIL-trace.txt 2>&1; grep -iE 'too many indexes|max allowed|rows\)' $OUT/p2-$FAIL-trace.txt | cut -c1-300"
  if [ "$FAIL" = 50 ]; then
    run "$NT compact verify p2"
    m3 compacted
    run "python3 -I $H/load.py p2q 10 | tee $OUT/p2-$FAIL-q-compacted.txt"
  fi
  rm -f $OUT/p2-$FAIL.jfr
  stop; savelogs;;
p3)
  fresh
  if [ "$FAIL" = -1 ]; then WARN=-1; else WARN=40; fi
  run "printf 'authenticator: PasswordAuthenticator\ndata_disk_usage_max_disk_size: 1GiB\ndata_disk_usage_percentage_warn_threshold: %s\ndata_disk_usage_percentage_fail_threshold: %s\n' $WARN $FAIL >> $RUN/conf/cassandra.yaml"
  EXTRA="-Dcassandra.disk_usage.monitor_interval_ms=1000" start
  t0=$(date +%s); until $CQL -u cassandra -p cassandra -e 'SELECT release_version FROM system.local' >/dev/null 2>&1; do sleep 3; [ $(( $(date +%s) - t0 )) -gt 180 ] && { echo "STOP: superuser not ready"; stop; savelogs; exit 1; }; done
  echo "  superuser ready after $(( $(date +%s) - t0 )) s"
  run "$CQL -u cassandra -p cassandra -e \"CREATE KEYSPACE verify WITH replication={'class':'SimpleStrategy','replication_factor':1}; CREATE TABLE verify.p3 (k int PRIMARY KEY, v blob) WITH compression={'enabled':'false'}; CREATE ROLE writer WITH LOGIN = true AND PASSWORD = 'writer' AND SUPERUSER = false;\""
  run "du -sb $RUN/data | tee $OUT/p3-$FAIL-du0.txt"
  run "python3 -I $H/load.py p3 writer writer 0 262144 0 $OUT/p3-$FAIL-writer.csv"
  settle; run "du -sb $RUN/data | tee $OUT/p3-$FAIL-du1.txt"
  run "grep 'local_data_disk_usage' $RUN/logs/system.log > $OUT/p3-$FAIL-log.txt; wc -l < $OUT/p3-$FAIL-log.txt; head -3 $OUT/p3-$FAIL-log.txt | cut -c1-300"
  if [ "$FAIL" = 50 ]; then
    run "python3 -I $H/load.py p3 cassandra cassandra 1000000 51200 0 $OUT/p3-50-super.csv"
    run "python3 -I $H/load.py p3 writer writer 2000000 25600 1 $OUT/p3-50-lwt.csv"
    run "python3 -I $H/load.py p3 writer writer 3000000 4000 0 $OUT/p3-50-writer-after.csv"
    settle; run "du -sb $RUN/data | tee $OUT/p3-$FAIL-du2.txt"
    run "du -sb $RUN/data/* | tee $OUT/p3-$FAIL-du2-byks.txt"
  fi
  stop; savelogs;;
esac
run "du -sh $RUN 2>/dev/null; df -h /mydata | tail -1"
echo "== $STEP $FAIL done $(date)"
