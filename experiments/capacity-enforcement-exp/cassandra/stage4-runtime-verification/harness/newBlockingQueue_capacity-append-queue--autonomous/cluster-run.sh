#!/bin/bash
# o181 cluster tier (B3e), run on the node. Logs every command; stops at the first failed step.
# usage: cluster-run.sh prep|arms|half   (prep = builds+conf+data set; arms = N0 N1 N2 N3 P1 P2; half = N2h)
set -u
export WORK=/mydata/jingsong-cass-s4/o181
LOG=$WORK/cluster-driver.log
exec > >(tee -a $LOG) 2>&1
ulimit -n 100000   # environment.md section 7 (soft limit 1024 on these nodes)
run() { echo "+ [$(date +%s%3N)] $*"; eval "$@"; rc=$?; echo "  rc=$rc"; return $rc; }
die() { echo "STOP: $*"; [ -f $WORK/run/cassandra.pid ] && kill -0 $(cat $WORK/run/cassandra.pid) 2>/dev/null && stop_node; pkill -u $USER -f sampler.sh; exit 1; }
start_node() {  # $1 = build dir, $2 = extra -D options  (B3e step 1, verbatim plus the statusbinary wait of environment.md section 6)
  ss -ltn | grep -E ':(7000|9042|7199)\b' && { echo "ports busy"; return 1; }
  rm -rf $WORK/run; mkdir -p $WORK/run/logs
  CASSANDRA_CONF=$WORK/conf CASSANDRA_LOG_DIR=$WORK/run/logs MAX_HEAP_SIZE=4G MAX_DIRECT_MEMORY_SIZE=4G \
  JVM_EXTRA_OPTS="-XX:NativeMemoryTracking=summary $2" $1/bin/cassandra -p $WORK/run/cassandra.pid > $WORK/run/logs/start.out 2>&1
  for i in $(seq 120); do
    if [ -f $WORK/run/cassandra.pid ] && ! kill -0 $(cat $WORK/run/cassandra.pid) 2>/dev/null; then echo "daemon died"; return 1; fi
    $1/bin/nodetool -h 127.0.0.1 status 2>/dev/null | grep -q '^UN' && \
    $1/bin/nodetool -h 127.0.0.1 statusbinary 2>/dev/null | grep -q running && return 0; sleep 2; done; return 1; }
stop_node() {  # amended 2026-11-29 (defect 3): read the PID once (Cassandra deletes its pid file on exit), then wait for the PID and the ports
  local P=$(cat $WORK/run/cassandra.pid); kill $P
  for i in $(seq 60); do kill -0 $P 2>/dev/null || break; sleep 1; done
  kill -0 $P 2>/dev/null && kill -9 $P
  for i in $(seq 30); do ss -ltn | grep -qE ':(7000|9042|7199)\b' || return 0; sleep 1; done; echo "ports still bound"; return 1; }

prep() {
  run "test -d $WORK/stock/build/classes/main" || die "stock not built (unit tier first)"
  run "test ! -e $WORK/probe" || die "probe exists"
  run "cp -a /mydata/s4/cassandra-base $WORK/probe" || die copy
  run "cp $WORK/harness/patch_asip.py $WORK/patch_asip.py; cp $WORK/harness/sampler.sh $WORK/sampler.sh; chmod +x $WORK/sampler.sh"
  run "python3 -I $WORK/patch_asip.py $WORK/probe/src/java/org/apache/cassandra/net/AsyncStreamingInputPlus.java" || die patch
  run "diff -u $WORK/stock/src/java/org/apache/cassandra/net/AsyncStreamingInputPlus.java $WORK/probe/src/java/org/apache/cassandra/net/AsyncStreamingInputPlus.java > $WORK/probe.diff; wc -l $WORK/probe.diff"
  run "(cd $WORK/probe && ant -Dno-checkstyle=true jar < /dev/null > $WORK/probe-build.log 2>&1); tail -3 $WORK/probe-build.log; grep -q 'BUILD SUCCESSFUL' $WORK/probe-build.log" || die "probe build"
  run "unzip -l $WORK/probe/build/apache-cassandra-5.0.9-SNAPSHOT.jar | grep 'net/AsyncStreamingInputPlus.class'; javap -p -cp $WORK/probe/build/apache-cassandra-5.0.9-SNAPSHOT.jar org.apache.cassandra.net.AsyncStreamingInputPlus | grep PROBE" || die "probe not in jar"
  run "rm -rf $WORK/conf; cp -a $WORK/stock/conf $WORK/conf"
  cat >> $WORK/conf/cassandra.yaml <<EOC

# ---- o181 ----
data_file_directories: [$WORK/run/data]
commitlog_directory: $WORK/run/commitlog
hints_directory: $WORK/run/hints
saved_caches_directory: $WORK/run/saved_caches
cdc_raw_directory: $WORK/run/cdc_raw
EOC
  run "sed -i 's/^listen_address: localhost/listen_address: 127.0.0.1/; s/^rpc_address: localhost/rpc_address: 127.0.0.1/; s/^auto_snapshot: true/auto_snapshot: false/' $WORK/conf/cassandra.yaml"
  run "grep -nE '^(data_file_directories|commitlog_directory|hints_directory|saved_caches_directory|cdc_raw_directory|auto_snapshot|listen_address|rpc_address):' $WORK/conf/cassandra.yaml"
  n=$(grep -cE '^(data_file_directories|commitlog_directory|hints_directory|saved_caches_directory|cdc_raw_directory|auto_snapshot|listen_address|rpc_address):' $WORK/conf/cassandra.yaml); [ "$n" = 8 ] || die "yaml keys $n != 8"
  echo PREP-BUILDS-DONE
}

data() {  # B3e step 1 data set; amended 2026-11-29 (defect 1): stress -errors ignore, append by key range if D < 1.5 GiB (B3c)
  run "rm -rf $WORK/run $WORK/loader $WORK/results; mkdir -p $WORK/results $WORK/loader/keyspace1/standard1"
  run "start_node $WORK/stock ''" || die "start stock"
  run "$WORK/stock/tools/bin/cassandra-stress write n=2000000 -errors ignore -col 'n=FIXED(1)' 'size=FIXED(1024)' -rate threads=32 -node 127.0.0.1 > $WORK/results/stress-prep.log 2>&1; grep -E '^(Total partitions|Total errors|Op rate|END|FAILURE)' $WORK/results/stress-prep.log | head"
  run "$WORK/stock/bin/nodetool -h 127.0.0.1 flush keyspace1 standard1" || die flush
  run "$WORK/stock/bin/nodetool -h 127.0.0.1 tablestats keyspace1.standard1 | grep -E 'Space used \(live\)|SSTable count|Number of partitions'"
  L=$($WORK/stock/bin/nodetool -h 127.0.0.1 tablestats keyspace1.standard1 | grep 'Space used (live)' | grep -o '[0-9]*$')
  if [ "$L" -lt 1610612736 ]; then
    echo "live space $L < 1.5 GiB: appending n=1000000 (B3c), new keys 2000001..3000000"
    run "$WORK/stock/tools/bin/cassandra-stress write n=1000000 -errors ignore -pop seq=2000001..3000000 -col 'n=FIXED(1)' 'size=FIXED(1024)' -rate threads=32 -node 127.0.0.1 > $WORK/results/stress-prep2.log 2>&1; grep -E '^(Total partitions|Total errors|Op rate|END|FAILURE)' $WORK/results/stress-prep2.log | head"
    run "$WORK/stock/bin/nodetool -h 127.0.0.1 flush keyspace1 standard1" || die flush
  fi
  run "$WORK/stock/bin/nodetool -h 127.0.0.1 snapshot -t o181 keyspace1" || die snapshot
  run "find $WORK/run/data/keyspace1 -path '*snapshots/o181/*' -type f ! -name manifest.json ! -name schema.cql -exec cp {} $WORK/loader/keyspace1/standard1/ \\;"
  run "du -sb $WORK/loader/keyspace1/standard1 | tee $WORK/results/D_bytes; ls -la $WORK/loader/keyspace1/standard1 | grep Data.db"
  D=$(cut -f1 $WORK/results/D_bytes)
  [ "$D" -lt 1610612736 ] && die "D=$D still < 1.5 GiB"
  run "stop_node"
  echo DATA-DONE
}

arm() {  # $1 = A, $2 = B, $3 = X, $4 = loader dir
  A=$1; B=$2; X=$3; L=${4:-$WORK/loader/keyspace1/standard1}
  echo "==== ARM $A build=$B opts='$X' loader=$L"
  run "mkdir -p $WORK/results/$A"
  run "start_node $B '$X'" || die "start $A"
  run "$WORK/stock/tools/bin/cassandra-stress write n=1 -rate threads=1 -node 127.0.0.1 > /dev/null 2>&1"
  run "$B/bin/nodetool -h 127.0.0.1 disableautocompaction keyspace1"
  PID=$(cat $WORK/run/cassandra.pid)
  run "ps -o args= -p $PID | tr ' ' '\n' | grep -E 'asip|NativeMemory|MaxDirect|Xmx' | tr '\n' ' '; echo"
  $WORK/sampler.sh $B $PID $WORK/results/$A/samples.tsv & SP=$!
  run "sleep 15"
  date +%s > $WORK/results/$A/load_start
  run "JVM_OPTS='-Dcassandra.streaming.session.parallelTransfers=2' timeout 600 $WORK/stock/bin/sstableloader -d 127.0.0.1 $L > $WORK/results/$A/loader.log 2>&1; echo \$? > $WORK/results/$A/loader_exit"
  date +%s > $WORK/results/$A/load_end
  run "cat $WORK/results/$A/loader_exit; grep -vE 'progress:' $WORK/results/$A/loader.log | tail -20"
  run "sleep 15"
  run "$B/bin/nodetool -h 127.0.0.1 tablestats keyspace1.standard1 > $WORK/results/$A/tablestats.txt; grep -E 'Space used \(live\)|SSTable count' $WORK/results/$A/tablestats.txt"
  run "$B/bin/nodetool -h 127.0.0.1 info > $WORK/results/$A/info.txt"
  run "cp $WORK/run/logs/system.log $WORK/results/$A/"
  run "grep '\\[asip-probe\\]' $WORK/run/logs/system.log | tail -3 > $WORK/results/$A/probe-last.txt; cat $WORK/results/$A/probe-last.txt"
  run "grep -c 'Queue full' $WORK/run/logs/system.log > $WORK/results/$A/queue_full_count; cat $WORK/results/$A/queue_full_count"
  run "grep -c 'exception occurred while in processing streaming data' $WORK/run/logs/system.log"
  run "stop_node"; wait $SP
  run "pgrep -u $USER -f 'CassandraDaemon|BulkLoader|org.apache.cassandra.stress' && echo LEFTOVER || echo clean"
}

case "$1" in
  prep) prep ;;
  data) data ;;
  arms)
    arm N0 $WORK/stock ""
    arm N1 $WORK/probe ""
    arm N2 $WORK/probe "-Dasip.test.rebuffer_sleep_ms=2"
    arm N3 $WORK/probe "-Dasip.test.rebuffer_sleep_ms=2 -Dasip.test.capacity=8"
    arm P1 $WORK/probe "-Dasip.test.rebuffer_sleep_ms=2 -Dasip.test.autoread=true"
    arm P2 $WORK/probe "-Dasip.test.rebuffer_sleep_ms=2 -Dasip.test.autoread=true -Dasip.test.capacity=64"
    echo ARMS-DONE ;;
  half)
    H=$WORK/loader-half/keyspace1/standard1; mkdir -p $H
    # move whole generations, smallest-first greedy to about D/2 (all components of each generation)
    python3 -I - "$WORK/loader/keyspace1/standard1" "$H" <<'EOP'
import os, sys, re, shutil
src, dst = sys.argv[1], sys.argv[2]
gens = {}
for f in os.listdir(src):
    g = f.rsplit('-', 1)[0]
    gens.setdefault(g, []).append(f)
tot = sum(os.path.getsize(os.path.join(src, f)) for fs in gens.values() for f in fs)
size = {g: sum(os.path.getsize(os.path.join(src, f)) for f in fs) for g, fs in gens.items()}
moved = 0
for g in sorted(gens, key=lambda g: size[g]):
    if moved + size[g] > tot / 2 * 1.15: continue
    for f in gens[g]: shutil.move(os.path.join(src, f), os.path.join(dst, f))
    moved += size[g]
print("total", tot, "moved", moved, "generations", len(gens))
EOP
    run "du -sb $WORK/loader/keyspace1/standard1 $H | tee $WORK/results/Dhalf_bytes"
    arm N2h $WORK/probe "-Dasip.test.rebuffer_sleep_ms=2" $H
    echo HALF-DONE ;;
esac
