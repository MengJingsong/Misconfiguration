#!/usr/bin/env bash
# Stage-4 cluster tier (B3, A5-A7 of 2026-11-29) for order 45 on pc82: pseudo-distributed HDFS + YARN from a distribution copy.
# Usage: cluster-run.sh [--compile-only]
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.task.index.cache.limit.bytes-spillSingleRecord-indexCacheMemoryLimit-run1
H=$R/hadoop
C=$R/conf
L=$R/logs/cluster
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$R/logs/daemons HADOOP_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
EX=$H/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar
ME=$(id -un)
mkdir -p "$L" "$R/logs/daemons" "$R/pids" "$R/job"
log() { echo "[$(date '+%F %T %Z')] $*"; }

if [ "${1:-}" = "--compile-only" ]; then
  rm -rf "$R/job/classes"; mkdir -p "$R/job/classes"
  javac -cp "$(HADOOP_CONF_DIR=$H/etc/hadoop hadoop classpath)" -d "$R/job/classes" "$R/harness/IdxSort.java" && \
    jar cf "$R/job/idxsort.jar" -C "$R/job/classes" . && ls -l "$R/job/idxsort.jar"; exit $?
fi
exec > >(tee -a "$L/cluster-run.log") 2>&1

stop_all() {
  log "stopping daemons"
  for a in $(yarn application -list 2>/dev/null | grep -o 'application_[0-9]*_[0-9]*'); do yarn application -kill "$a"; done
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 5
  ps -u "$ME" -o pid=,args= | awk '/java/ && /indexCacheMemoryLimit-run1/ && !/awk/' | tee "$L/leftover-after-stop.txt"
  log "leftover java processes with the run folder in their args: $(wc -l < "$L/leftover-after-stop.txt")"
}
trap stop_all EXIT

log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"
log "ports in use (should be empty):"
ss -ltn | awk '{print $4}' | grep -E ':(9000|9870|9864|9866|9867|9868|8030|8031|8032|8033|8088|8040|8042|13562|10020|19888)$'

# ---- B3a / A5: configuration ----
rm -rf "$C"; cp -r "$H/etc/hadoop" "$C"
cat >> "$C/hadoop-env.sh" <<EOT
export JAVA_HOME=$JAVA_HOME
export HADOOP_HEAPSIZE_MAX=1g
export HADOOP_PID_DIR=$R/pids
export HADOOP_LOG_DIR=$R/logs/daemons
EOT
cat > "$C/core-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property>
  <property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
EOT
cat > "$C/hdfs-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>dfs.replication</name><value>1</value></property>
  <property><name>dfs.namenode.name.dir</name><value>$R/nn</value></property>
  <property><name>dfs.datanode.data.dir</name><value>$R/dn</value></property>
</configuration>
EOT
cat > "$C/yarn-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>yarn.nodemanager.aux-services</name><value>mapreduce_shuffle</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>8192</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
  <property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
  <property><name>yarn.nodemanager.delete.debug-delay-sec</name><value>600</value></property>
</configuration>
EOT
cat > "$C/mapred-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>mapreduce.framework.name</name><value>yarn</value></property>
  <property><name>yarn.app.mapreduce.am.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.map.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.reduce.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.map.memory.mb</name><value>1024</value></property>
  <property><name>mapreduce.map.java.opts</name><value>-Xmx820m</value></property>
</configuration>
EOT
cp -r "$C" "$L/conf-used"

# ---- B3e step 1 / A5: format and start ----
hdfs namenode -format -nonInteractive > "$L/format.log" 2>&1; log "format rc=$?"
hdfs --daemon start namenode; hdfs --daemon start datanode
yarn --daemon start resourcemanager; yarn --daemon start nodemanager
sleep 10
jps | tee "$L/jps-start.txt"
hdfs dfsadmin -safemode wait
n=0
for i in $(seq 1 60); do
  n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && break; sleep 2
done
log "NM registered: $n"
[ "$(grep -cE 'NameNode|DataNode|ResourceManager|NodeManager' "$L/jps-start.txt")" -ge 4 ] || { log "FAIL: daemons not up"; exit 3; }
rm -rf "$R/job/classes"; mkdir -p "$R/job/classes"
javac -cp "$(hadoop classpath)" -d "$R/job/classes" "$R/harness/IdxSort.java" || { log "FAIL: javac"; exit 4; }
jar cf "$R/job/idxsort.jar" -C "$R/job/classes" . ; ls -l "$R/job/idxsort.jar"

# ---- B3c step 1: input ----
log "randomwriter"
hadoop jar "$EX" randomwriter -Dmapreduce.randomwriter.totalbytes=120000000 \
  -Dmapreduce.randomwriter.bytespermap=120000000 \
  -Dmapreduce.randomwriter.minkey=10 -Dmapreduce.randomwriter.maxkey=10 \
  -Dmapreduce.randomwriter.minvalue=1200000 -Dmapreduce.randomwriter.maxvalue=1200000 \
  /s4/in > "$L/randomwriter.log" 2>&1
log "randomwriter rc=$?"
grep -E 'RECORDS_WRITTEN|BYTES_WRITTEN|Running [0-9]+ maps' "$L/randomwriter.log"
hdfs dfs -ls -R /s4/in | tee "$L/input-ls.txt"
hdfs fsck /s4/in -files -blocks > "$L/input-fsck.txt" 2>&1; grep -E 'Total blocks|Total size' "$L/input-fsck.txt"

FIXED=(-Dmapreduce.task.io.sort.mb=1 -Dmapreduce.task.io.sort.factor=100
       -Dmapreduce.job.reduce.slowstart.completedmaps=1.0 -Dmapreduce.map.speculative=false
       -Dmapreduce.reduce.memory.mb=1024 -Dmapreduce.reduce.java.opts=-Xmx820m -Didxcap.pause.sec=20)

# sampler: one live class histogram (full GC) per line, back to back, until the map JVM exits
sampler() {  # $1 label $2 pid $3 app
  local f=$L/$1.samples.tsv t0 t1 h k=0
  mkdir -p "$L/$1.histo"
  echo -e "k\tt0_ms\tt1_ms\tSpillRecord_n\tSpillRecord_B\tHeapByteBuffer_n\tbyteArr_n\tbyteArr_B\tTotal_B\tidxFiles\tidxBytes\tspillFiles" > "$f"
  local deadline=$(( $(date +%s) + 2400 ))
  while kill -0 "$2" 2>/dev/null; do
    if [ "$(date +%s)" -gt "$deadline" ]; then echo "SAMPLER-TIMEOUT $1" >> "$f.timeout"; break; fi
    k=$((k+1)); h=$L/$1.histo/h$k.txt
    t0=$(date +%s%3N); jcmd "$2" GC.class_histogram > "$h" 2>&1; t1=$(date +%s%3N)
    grep -q 'Total' "$h" || { rm -f "$h"; continue; }
    local idx; idx=$(find "$R/nm-local/usercache/$ME/appcache/$3" -name '*_spill_*.out.index' -printf '%s\n' 2>/dev/null | awk '{n++; s+=$1} END {printf "%d\t%d", n, s}')
    local sp; sp=$(find "$R/nm-local/usercache/$ME/appcache/$3" -name '*_spill_*.out' 2>/dev/null | wc -l)
    awk -v k=$k -v t0=$t0 -v t1=$t1 -v idx="$idx" -v sp=$sp '
      $4=="org.apache.hadoop.mapred.SpillRecord" {srn=$2; srb=$3}
      $4=="java.nio.HeapByteBuffer" {hbb=$2}
      $4=="[B" {bn=$2; bb=$3}
      $1=="Total" {tot=$3}
      END {printf "%d\t%s\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%s\t%d\n", k, t0, t1, srn, srb, hbb, bn, bb, tot, idx, sp}' "$h" >> "$f"
    gzip -f "$h"
  done
}

runjob() {
  local label=$1 reduces=$2; shift 2
  log "job $label: yarn jar idxsort.jar idxcap.IdxSort ${FIXED[*]} $* $reduces /s4/in /s4/out-$label"
  yarn jar "$R/job/idxsort.jar" idxcap.IdxSort "${FIXED[@]}" "$@" "$reduces" /s4/in "/s4/out-$label" \
    > "$L/$label.client.log" 2>&1 &
  local cpid=$! app="" job="" i pid="" cont=""
  for i in $(seq 1 120); do
    app=$(grep -o 'application_[0-9]*_[0-9]*' "$L/$label.client.log" | head -1); [ -n "$app" ] && break; sleep 1
  done
  job=$(grep -o 'job_[0-9]*_[0-9]*' "$L/$label.client.log" | head -1)
  log "$label app=$app job=$job client pid=$cpid"
  for i in $(seq 1 600); do
    pid=$(ps -u "$ME" -o pid=,args= | awk -v a="${app#application_}" '/org.apache.hadoop.mapred.YarnChild/ && index($0, "attempt_" a "_m_000000") && $2 ~ /java$/ && !/awk/ {print $1}' | head -1)
    [ -n "$pid" ] && break; sleep 0.2
  done
  log "$label map YarnChild pid=$pid ($(ps -o args= -p "$pid" | grep -o 'attempt_[0-9_a-z]*' | head -1))"
  [ -n "$pid" ] || { log "$label: FAIL no map JVM"; kill "$cpid"; return 1; }
  sampler "$label" "$pid" "$app"
  log "$label map JVM $pid exited; $(($(wc -l < "$L/$label.samples.tsv") - 1)) samples"
  mapred job -status "$job" > "$L/$label.job-status.txt" 2>&1
  log "$label killing job $job after the map attempt"
  mapred job -kill "$job" > "$L/$label.kill.log" 2>&1
  wait "$cpid"; log "$label client rc=$?"
  sleep 3
  mkdir -p "$L/$label.containers"
  for d in "$R/nm-logs/$app"/*; do
    if grep -q 'IDXCAP-PAUSE-BEGIN' "$d/stderr" 2>/dev/null || grep -q 'MRAppMaster' "$d/syslog" 2>/dev/null; then
      cp -r "$d" "$L/$label.containers/"
    fi
  done
  local ms; ms=$(grep -l 'IDXCAP-PAUSE-BEGIN' "$L/$label.containers"/*/stderr | head -1); ms=$(dirname "${ms:-/x/x}")
  echo "CLCHK,$label,app=$app,job=$job,reduces=$reduces,$*,tooLarge=$(grep -c 'Record too large for in-memory buffer' "$ms/syslog" 2>/dev/null),merging100=$(grep -c 'Merging 100 sorted segments' "$ms/syslog" 2>/dev/null),done=$(grep -c "Task 'attempt_.*_m_000000_0' done" "$ms/syslog" 2>/dev/null),$(grep -h 'IDXCAP-PAUSE' "$ms/stderr" | tr '\n' ' ')" | tee -a "$L/clchk.csv"
  hdfs dfs -rm -r -skipTrash "/s4/out-$label" > /dev/null 2>&1
  rm -rf "$R/nm-local/usercache/$ME/appcache/$app"
  log "free on /mydata: $(df -h /mydata | tail -1)"
}

runjob C0 2000 -Dmapreduce.task.index.cache.limit.bytes=0
runjob C1 2000 -Dmapreduce.task.index.cache.limit.bytes=1048576
runjob C2 2000 -Dmapreduce.task.index.cache.limit.bytes=2400000
runjob C3 2000 -Dmapreduce.task.index.cache.limit.bytes=2147483647
runjob C4 1000 -Dmapreduce.task.index.cache.limit.bytes=1048576
if [ -n "${IDXCAP_AMP:-}" ] && [ "$(date +%s)" -lt "${IDXCAP_AMP_DEADLINE:-0}" ]; then
  runjob C5 10000 -Dmapreduce.task.index.cache.limit.bytes=1048576 -Dmapreduce.map.java.opts=-Xmx128m -Dmapreduce.map.maxattempts=1
fi
log "all jobs done"
jps > "$L/jps-before-stop.txt" 2>&1
