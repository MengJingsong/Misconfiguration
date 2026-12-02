#!/bin/bash
# o219-r2 cluster tier (B3e), one run per invocation: cluster.sh <A|B|C> <warn> <fail>
set -u
L=$1; WARN=$2; FAIL=$3
R=/mydata/jingsong-cass-s4/o219-r2; RUN=$R/cluster; S=$RUN/src
exec > >(tee -a $R/cluster-$L-driver.log) 2>&1
set -x
date; date +%s%3N; hostname; uname -r
export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-arm64
mkdir -p $RUN
if [ ! -d $S ]; then
  cp -a /mydata/s4/cassandra-base $S || exit 1
  cp $S/conf/cassandra.yaml $RUN/cassandra.yaml.orig
  sed -i 's/^-XX:+PerfDisableSharedMem/#-XX:+PerfDisableSharedMem  # o219 amendment: jstat needs it off/' $S/conf/jvm-server.options
fi
grep -n "PerfDisableSharedMem" $S/conf/jvm-server.options
ss -ltn | grep -E ':(7000|7199|9042|9091) ' && { echo PORTS_BUSY; exit 1; }
# fresh data dirs
rm -rf $RUN/data $RUN/commitlog $RUN/hints $RUN/saved_caches $RUN/cdc_raw $RUN/logs-$L
mkdir -p $RUN/{data,commitlog,hints,saved_caches,cdc_raw} $RUN/logs-$L
# yaml
cp $RUN/cassandra.yaml.orig $S/conf/cassandra.yaml
sed -i -e 's/^authenticator: AllowAllAuthenticator/authenticator: PasswordAuthenticator/' \
       -e 's/^authorizer: AllowAllAuthorizer/authorizer: CassandraAuthorizer/' \
       -e 's/^user_defined_functions_enabled: false/user_defined_functions_enabled: true/' $S/conf/cassandra.yaml
cat >> $S/conf/cassandra.yaml <<YAML
# --- o219-r2 run $L ---
user_defined_functions_warn_timeout: 5000ms
user_defined_functions_fail_timeout: 20000ms
user_function_timeout_policy: ignore
vector_dimensions_warn_threshold: $WARN
vector_dimensions_fail_threshold: $FAIL
data_file_directories: [ $RUN/data ]
commitlog_directory: $RUN/commitlog
hints_directory: $RUN/hints
saved_caches_directory: $RUN/saved_caches
cdc_raw_directory: $RUN/cdc_raw
YAML
diff $RUN/cassandra.yaml.orig $S/conf/cassandra.yaml
cd $S
ulimit -n 100000
MAX_HEAP_SIZE=2G HEAP_NEWSIZE=400M CASSANDRA_LOG_DIR=$RUN/logs-$L systemd-run --user --scope -p MemorySwapMax=0 bin/cassandra -p $RUN/cassandra.pid > $RUN/logs-$L/stdout.log 2>&1
sleep 5
PID=$(cat $RUN/cassandra.pid); echo PID=$PID
cat /proc/$PID/cgroup
for i in $(seq 1 90); do
  kill -0 $PID 2>/dev/null || { echo NODE_DIED; tail -50 $RUN/logs-$L/system.log; exit 1; }
  if bin/nodetool status 2>/dev/null | grep -q '^UN' && bin/nodetool statusbinary 2>/dev/null | grep -q running; then break; fi
  sleep 5
done
bin/nodetool status; bin/nodetool statusbinary
sleep 15
bin/nodetool getguardrailsconfig 2>&1 | grep -i vector
SU="bin/cqlsh -u cassandra -p cassandra 127.0.0.1"
AL="bin/cqlsh -u alice -p alice 127.0.0.1"
for i in 1 2 3 4 5 6; do $SU -e "SELECT now() FROM system.local" && break; sleep 10; done
$SU -e "CREATE KEYSPACE vd WITH replication = {'class':'SimpleStrategy','replication_factor':1};
CREATE TABLE vd.base (k int PRIMARY KEY);
INSERT INTO vd.base (k) VALUES (0);
CREATE ROLE alice WITH PASSWORD = 'alice' AND LOGIN = true;
GRANT ALL PERMISSIONS ON KEYSPACE vd TO alice;
GRANT ALL PERMISSIONS ON ALL FUNCTIONS IN KEYSPACE vd TO alice;"
sleep 3
# instruments
$JAVA_HOME/bin/jcmd $PID JFR.start name=vd settings=profile filename=$RUN/vd-$L.jfr
$JAVA_HOME/bin/jstat -gc -t $PID 1000 > $RUN/jstat-$L.txt 2>&1 &
echo $! > $RUN/jstat.pid
sleep 3; head -3 $RUN/jstat-$L.txt
# step 4 positive control
echo "=== STEP4 $(date +%s%3N)"
$AL -e "LIST ROLES OF alice" 2>&1 | head -5
$AL -e "CREATE TABLE vd.pc (k int PRIMARY KEY, v vector<float, 100000>) WITH compression = {'enabled': false};" ; echo "pc rc=$?"
$AL -e "CREATE TABLE vd.pc2 (k int PRIMARY KEY, v vector<float, 1000000>);" ; echo "pc2 rc=$?"
$AL -e "CREATE TABLE vd.pc3 (k int PRIMARY KEY, v vector<float, 1000>);" ; echo "pc3 rc=$?"
$SU -e "DESCRIBE TABLES" 2>&1 | head
# step 5 functions
echo "=== STEP5 $(date +%s%3N)"
$AL -e "CREATE FUNCTION vd.mk100k() CALLED ON NULL INPUT RETURNS vector<float, 100000> LANGUAGE java AS 'return Collections.nCopies(100000, 1.0f);';"; echo "mk100k rc=$?"
$AL -e "CREATE FUNCTION vd.mk1m() CALLED ON NULL INPUT RETURNS vector<float, 1000000> LANGUAGE java AS 'return Collections.nCopies(1000000, 0.0f);';"; echo "mk1m rc=$?"
$AL -e "CREATE FUNCTION vd.vsize(x vector<float, 1000000>) CALLED ON NULL INPUT RETURNS int LANGUAGE java AS 'return x == null ? 0 : x.size();';"; echo "vsize rc=$?"
for D in 16 1000000 50000000 100000000; do
  $AL -e "CREATE FUNCTION vd.big_$D() CALLED ON NULL INPUT RETURNS vector<float, $D> LANGUAGE java AS 'return new ArrayList<Float>();';"; echo "big_$D rc=$?"
done
$SU -e "SELECT function_name, return_type FROM system_schema.functions WHERE keyspace_name='vd';"
# step 6
echo "=== STEP6 $(date +%s%3N)"
$AL -e "SELECT vd.vsize(vd.mk1m()) FROM vd.base WHERE k = 0;"; echo "vsize-call rc=$?"
# step 7
for D in 16 1000000 50000000 100000000; do
  echo "=== STEP7 D=$D start $(date +%s%3N)"
  $JAVA_HOME/bin/jcmd $PID GC.heap_info | head -4
  for i in $(seq 1 10); do
    echo "--- call D=$D i=$i t=$(date +%s%3N)"
    $AL -e "SELECT vd.big_$D() FROM vd.base WHERE k = 0;" 2>&1 | grep -oE "(code=[0-9]+ \[[^]]*\] message=.*|^ +[0-9-]+$|\([0-9]+ rows\))" | head -3
    sleep 2
  done
  echo "=== STEP7 D=$D end $(date +%s%3N)"
  $JAVA_HOME/bin/jcmd $PID GC.heap_info | head -4
done
# step 8
echo "=== STEP8 $(date +%s%3N)"
if $SU -e "SELECT table_name FROM system_schema.tables WHERE keyspace_name='vd' AND table_name='pc';" | grep -q ' pc$'; then
  for i in $(seq 1 20); do $AL -e "INSERT INTO vd.pc (k, v) VALUES ($i, vd.mk100k());" 2>&1 | grep -oE "code=[0-9]+ .*" | head -2; echo "insert $i done"; done
  bin/nodetool flush vd pc
  $SU -e "SELECT count(*) FROM vd.pc;"
  du -sb $RUN/data/vd/pc-*
else
  echo "vd.pc absent: 0 bytes"; ls $RUN/data/vd/ 2>&1
fi
# step 9
$JAVA_HOME/bin/jcmd $PID JFR.stop name=vd
kill $(cat $RUN/jstat.pid)
grep -c "Humongous Allocation" $RUN/logs-$L/gc.log*
grep -i "vector\|guardrail" $RUN/logs-$L/system.log | grep -v "^INFO.*Guardrails" | head -20
# stop node
kill $PID
for i in $(seq 1 60); do kill -0 $PID 2>/dev/null || break; sleep 2; done
kill -0 $PID 2>/dev/null && { kill -9 $PID; echo KILLED9; }
ps -eo pid,cmd | grep '[C]assandraDaemon' || echo NO_DAEMON_LEFT
ps -eo pid,cmd | grep '[j]stat -gc' || echo NO_JSTAT_LEFT
# step 10 extraction
$JAVA_HOME/bin/jfr summary $RUN/vd-$L.jfr | grep -E "ObjectAllocationOutsideTLAB|Start|Duration"
$JAVA_HOME/bin/jfr print --json --events jdk.ObjectAllocationOutsideTLAB $RUN/vd-$L.jfr > $RUN/alloc-$L.json
python3 -I $R/harness/jfr_alloc.py $RUN/alloc-$L.json > $RUN/alloc-$L.txt
cat $RUN/alloc-$L.txt
ls -la $RUN/alloc-$L.json; rm -f $RUN/alloc-$L.json
date +%s%3N
echo "CLUSTER_${L}_DONE"
