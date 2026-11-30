#!/bin/bash
# Cluster tier (B3e) for o173, run on the node. Logs every command. Usage: cluster.sh prep | cluster.sh run <stock|patched>
set -u
O=/mydata/jingsong-cass-s4/o173; W=$O/c; H=$O/harness
exec > >(tee -a $O/cluster-driver.log) 2>&1
run(){ echo "+ [$(date +%s%3N)] $*"; eval "$@"; rc=$?; echo "  rc=$rc"; return $rc; }
jarof(){ ls $1/build/apache-cassandra-*.jar | grep -v -e javadoc -e sources; }
ulimit -n 100000 2>/dev/null || ulimit -n $(ulimit -Hn)
echo "ulimit -n $(ulimit -n)"
if [ "$1" = prep ]; then
  run "mkdir -p $W/probe-src $W/hp"
  run "cp -a $O/u/src $W/src" || exit 1
  run "rsync -a $W/src/ $W/src-patched/" || exit 1
  run "cp $(jarof $W/src-patched) $W/stock-jar.bak"
  run "(cd $O/u/patched && jar uf $(jarof $W/src-patched) org/apache/cassandra/io/util/DataOutputBuffer*.class)" || exit 1
  run "javap -cp $(jarof $W/src) -constants -p org.apache.cassandra.io.util.DataOutputBuffer | grep MAX_ARRAY_SIZE"
  run "javap -cp $(jarof $W/src-patched) -constants -p org.apache.cassandra.io.util.DataOutputBuffer | grep MAX_ARRAY_SIZE"
  run "cp $H/JfrDob.java $W/probe-src/ && cp $H/load.py $H/read.py $W/ && javac -d $W/hp $H/HeapPoll.java" || exit 1
  for V in src src-patched; do
    var=$( [ $V = src ] && echo stock || echo patched )
    Y=$W/$V/conf/cassandra.yaml
    run "sed -i -e \"s/^cluster_name: 'Test Cluster'/cluster_name: dobcap/\" -e 's/^read_request_timeout: 5000ms/read_request_timeout: 600000ms/' $Y"
    cat >> $Y <<YAML
# --- o173 stage 4 (B3a) ---
data_file_directories: [ $W/data-$var ]
commitlog_directory: $W/cl-$var
saved_caches_directory: $W/caches-$var
hints_directory: $W/hints-$var
commitlog_total_space: 2048MiB
native_transport_timeout: 600s
YAML
    run "grep -nE '^(cluster_name|read_request_timeout|data_file_directories|commitlog_directory|saved_caches_directory|hints_directory|commitlog_total_space|native_transport_timeout):' $Y"
  done
  echo "PREP_DONE"; exit 0
fi
var=$2; [ $var = stock ] && { C=$W/src; LIST="1000 2600 1800 400"; } || { C=$W/src-patched; LIST="200 400"; }
B=$(basename $C)
export CASSANDRA_HOME=$C MAX_HEAP_SIZE=12G
export PYTHONPATH=$C/lib/cassandra-driver-internal-only-3.29.0.zip/cassandra-driver-3.29.0:$C/lib/geomet-0.1.0.zip/geomet-0.1.0:$C/lib/pure_sasl-0.6.2-py2-none-any.zip
run "ps -eo cmd | grep '[C]assandraDaemon' && { echo STOP: a CassandraDaemon already runs; exit 1; } || true"
run "ss -ltn | grep -E ':(7000|7199|9042) ' && { echo STOP: port busy; exit 1; } || true"
JVM_EXTRA_OPTS="-Xlog:gc*:file=$W/gc-$B.log -XX:FlightRecorderOptions=stackdepth=128" run "$C/bin/cassandra -p $W/node.pid > $W/start-$B.log 2>&1"
sleep 5; PID=$(cat $W/node.pid); echo "PID=$PID"
for i in $(seq 1 120); do
  kill -0 $PID 2>/dev/null || { echo "STOP: daemon died during start"; tail -30 $C/logs/system.log; exit 1; }
  $C/bin/nodetool status 2>/dev/null | grep -q '^UN' && [ "$($C/bin/nodetool statusbinary 2>/dev/null)" = running ] && break
  sleep 5
done
run "$C/bin/nodetool status | grep '^UN'; $C/bin/nodetool statusbinary"
run "ps -o args= -p $PID | tr ' ' '\n' | grep -E '^-Xm[sx]|PerfDisable|stackdepth|Xlog'"
# HeapPoll known-answer check
run "timeout 3 java -cp $W/hp HeapPoll 500 | head -3"
for N in $LIST; do
  echo "===== $var N=$N ====="
  run "python3 $W/load.py $N 2>&1 | tail -2 && $C/bin/nodetool flush dobcap" || { echo "STOP: load failed"; break; }
  run "du -sb $W/data-$var/dobcap* | tail -1"
  BOE0=$(grep -c BufferOverflowException $C/logs/system.log); IAE0=$(grep -c IllegalArgumentException $C/logs/system.log)
  run "jcmd $PID JFR.start name=dob settings=profile"
  java -cp $W/hp HeapPoll 500 > $W/heap-$B-$N.log 2>&1 & HP=$!
  sleep 3
  run "timeout 1500 python3 $W/read.py 2>&1 | tail -3 | tee $W/read-$B-$N.log"
  sleep 3; kill $HP; wait $HP 2>/dev/null
  run "jcmd $PID JFR.dump name=dob filename=$W/c-$B-$N.jfr && jcmd $PID JFR.stop name=dob"
  run "java $W/probe-src/JfrDob.java $W/c-$B-$N.jfr > $W/jfrdob-$B-$N.txt; tail -3 $W/jfrdob-$B-$N.txt | tee -a $W/read-$B-$N.log"
  BOE1=$(grep -c BufferOverflowException $C/logs/system.log); IAE1=$(grep -c IllegalArgumentException $C/logs/system.log)
  echo "BOE_LINES_DELTA=$((BOE1-BOE0)) IAE_LINES_DELTA=$((IAE1-IAE0))" | tee -a $W/read-$B-$N.log
  run "awk 'NR>1{print \$2}' $W/heap-$B-$N.log | sort -n | sed -n '1p;\$p' | tr '\n' ' '; echo; head -1 $W/heap-$B-$N.log; wc -l < $W/heap-$B-$N.log"
  grep -q "^DOB_GROWTH" $W/read-$B-$N.log || echo "WARN: no JfrDob summary"
  kill -0 $PID 2>/dev/null || { echo "STOP: node died"; break; }
done
run "grep -n 'BufferOverflowException' -B2 -A14 $C/logs/system.log | head -60 > $W/boe-$B.txt; wc -l < $W/boe-$B.txt"
run "grep -nE '^(ERROR|WARN)' $C/logs/system.log | cut -c1-300 | tail -40 > $W/errwarn-$B.txt; wc -l < $W/errwarn-$B.txt"
run "grep -c OutOfMemoryError $C/logs/system.log; grep -c QueryCancelledException $C/logs/debug.log"
run "$C/bin/nodetool stopdaemon"
sleep 10
ps -eo pid,cmd | grep '[C]assandraDaemon' && { echo "leftover daemon, killing"; kill $(ps -eo pid,cmd | awk '/[C]assandraDaemon/{print $1}'); sleep 5; }
run "ps -eo cmd | grep -E '[C]assandraDaemon|[H]eapPoll' || echo 'nothing left'"
echo "CLUSTER_${var}_DONE $(date +%s%3N)"
