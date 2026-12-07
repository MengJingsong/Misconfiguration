#!/usr/bin/env bash
# Stage-4 cluster tier (B3 + A5-A8 of 2026-12-03) for order 56 on pc82: pseudo-distributed HDFS + YARN + JobHistory server.
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize-run1
BASE=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
H=$R/hadoop; C=$R/conf; L=$R/logs/cluster; D=$R/logs/daemons
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$D HADOOP_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
EX=$H/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar
ME=$(id -un)
HB=/tmp/hadoop-yarn/staging/history
mkdir -p "$L" "$D" "$R/pids" "$R/tmp"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }

jhs_pid() { jps | awk '$2=="JobHistoryServer"{print $1}'; }
stop_jhs() {
  mapred --daemon stop historyserver
  local i; for i in $(seq 1 30); do [ -z "$(jhs_pid)" ] && break; sleep 2; done
  [ -n "$(jhs_pid)" ] && { log "JHS still up after 60 s; kill -9"; kill -9 $(jhs_pid); sleep 2; }
  log "JHS stopped; jps: $(jps | awk '{print $2}' | sort | tr '\n' ' ')"
}
stop_all() {
  log "stopping all daemons"
  [ -n "$(jhs_pid)" ] && stop_jhs
  for a in $(yarn application -list 2>/dev/null | grep -o 'application_[0-9]*_[0-9]*'); do yarn application -kill "$a"; done
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 5
  ps -u "$ME" -o pid=,args= | awk '/java/ && /joblist.cache.size-addIfAbsent-maxSize-run1/ && !/awk/' > "$L/leftover-after-stop.txt"
  if [ -s "$L/leftover-after-stop.txt" ]; then
    log "leftovers, kill -9:"; cat "$L/leftover-after-stop.txt"; awk '{print $1}' "$L/leftover-after-stop.txt" | xargs -r kill -9; sleep 2
  fi
  log "java processes with the run folder in their args now: $(ps -u "$ME" -o args= | grep -c '[j]oblist.cache.size-addIfAbsent-maxSize-run1/hadoop')"
}
trap stop_all EXIT

set_cap() {
  cat > "$C/mapred-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>mapreduce.framework.name</name><value>yarn</value></property>
  <property><name>yarn.app.mapreduce.am.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.map.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.reduce.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.jobhistory.cleaner.enable</name><value>false</value></property>
  <property><name>mapreduce.jobhistory.max-age-ms</name><value>604800000</value></property>
  <property><name>mapreduce.jobhistory.joblist.cache.size</name><value>$1</value></property>
</configuration>
EOT
  log "mapred-site: joblist.cache.size=$(grep -o 'joblist.cache.size</name><value>[0-9]*' "$C/mapred-site.xml" | grep -o '[0-9]*$')"
}

jhs_log() { ls "$D"/hadoop-"$ME"-historyserver-*.log 2>/dev/null | head -1; }
start_jhs() {  # $1 label
  local lab=$1 i code=000 jl
  mkdir -p "$D/old"
  mv "$D"/hadoop-"$ME"-historyserver-* "$D/old/" 2>/dev/null
  mapred --daemon start historyserver
  for i in $(seq 1 150); do
    jl=$(jhs_log)
    code=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:19888/ws/v1/history/info)
    [ -n "$jl" ] && grep -q 'Existing job initialization finished' "$jl" && [ "$code" = 200 ] && break
    sleep 2
  done
  log "$lab: JHS pid $(jhs_pid), http $code, waited ~$((i*2)) s"
  grep -h 'Existing job initialization finished\|Found .* directories to load' "$jl" | sed "s/^/  $lab log: /"
  jcmd "$(jhs_pid)" VM.flags | tr ' ' '\n' | grep -E 'MaxHeapSize|InitialHeapSize|UseSerialGC' | tr '\n' ' ' | sed "s/^/  $lab flags: /"; echo
  [ "$code" = 200 ] && grep -q 'Existing job initialization finished' "$jl" || { log "FAIL: JHS $lab not ready in 300 s (K0)"; return 1; }
}
save_jhs_log() { cp "$(jhs_log)" "$L/jhs-$1.log" 2>/dev/null; }

rest_count() {
  local f="$R/tmp/rest.json"
  curl -s --max-time 300 'http://localhost:19888/ws/v1/history/mapreduce/jobs' -o "$f"
  python3 -I -c 'import json,sys
d=json.load(open(sys.argv[1])); j=d.get("jobs") or {}; print(len(j.get("job") or []))' "$f" 2>/dev/null || echo ERR
  : > "$f"
}

reading() {  # $1 label $2 round
  local lab=$1 r=$2 pid h used rc hf
  pid=$(jhs_pid)
  hf="$R/tmp/histo-full.txt"
  jcmd "$pid" GC.class_histogram > "$hf"
  h=$(awk '
    $4=="org.apache.hadoop.mapreduce.v2.hs.HistoryFileManager$HistoryFileInfo"{hfi=$2}
    $4=="org.apache.hadoop.fs.Path"{p=$2}
    $4=="java.net.URI"{u=$2}
    $4=="org.apache.hadoop.mapreduce.v2.jobhistory.JobIndexInfo"{j=$2}
    $4=="org.apache.hadoop.mapreduce.v2.api.records.impl.pb.JobIdPBImpl"{jid=$2}
    $4=="java.util.concurrent.ConcurrentSkipListMap$Node"{n=$2}
    $1=="Total"{tb=$3}
    END{printf "%d,%d,%d,%d,%d,%d,%d", hfi,p,u,j,jid,n,tb}' "$hf")
  head -25 "$hf" > "$L/$lab.r$r.histo-top.txt"
  grep -E 'HistoryFileInfo|org.apache.hadoop.fs.Path$|java.net.URI$|JobIndexInfo|JobIdPBImpl|ConcurrentSkipListMap\$Node|^Total' "$hf" > "$L/$lab.r$r.histo.txt"
  : > "$hf"
  jcmd "$pid" GC.run > /dev/null; sleep 5
  used=$(curl -s 'http://localhost:19888/jmx?qry=java.lang:type=Memory' | python3 -I -c 'import json,sys
print(json.load(sys.stdin)["beans"][0]["HeapMemoryUsage"]["used"])' 2>/dev/null || echo ERR)
  rc=$(rest_count)
  echo "READ,$lab,$r,$h,$used,$rc" | tee -a "$L/readings.csv"
}
three_rounds() { local r; for r in 1 2 3; do reading "$1" "$r"; [ "$r" -lt 3 ] && sleep 60; done; }

log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"
ulimit -n 65536 2>/dev/null || ulimit -n "$(ulimit -Hn)"; log "ulimit -n = $(ulimit -n)"
log "ports in use (should be empty):"
ss -ltn | awk '{print $4}' | grep -E ':(9000|9870|9864|9866|9867|9868|8030|8031|8032|8033|8088|8040|8042|13562|10020|19888|10033)$'
[ -d "$H" ] || cp -a "$BASE" "$H"
"$H/bin/hadoop" version | head -1
echo "READ,label,round,hfi,path,uri,jii,jid,node,histoTotalB,jmxUsedB,restCount" > "$L/readings.csv"

# ---- B3a / A5: configuration ----
[ -d "$C" ] && mv "$C" "$R/conf.old.$(date +%s)"
cp -r "$H/etc/hadoop" "$C"
cat >> "$C/hadoop-env.sh" <<EOT
export JAVA_HOME=$JAVA_HOME
export HADOOP_PID_DIR=$R/pids
export HADOOP_LOG_DIR=$D
export HDFS_NAMENODE_OPTS="-Xmx1g"
EOT
cat >> "$C/mapred-env.sh" <<EOT
export MAPRED_HISTORYSERVER_OPTS="-Xms1g -Xmx1g -XX:+UseSerialGC"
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
  <property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>4096</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
</configuration>
EOT
set_cap 20000
cp -r "$C" "$L/conf-used"

# ---- B3e step 1: format and start ----
hdfs namenode -format -nonInteractive > "$L/format.log" 2>&1; log "format rc=$?"
hdfs --daemon start namenode; hdfs --daemon start datanode
yarn --daemon start resourcemanager; yarn --daemon start nodemanager
sleep 10
jps | tee "$L/jps-start.txt"
timeout 300 hdfs dfsadmin -safemode wait
n=0
for i in $(seq 1 60); do n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && break; sleep 2; done
log "NM registered: $n"
[ "$(grep -cE ' (NameNode|DataNode|ResourceManager|NodeManager)$' "$L/jps-start.txt")" -ge 4 ] || { log "FAIL: daemons not up"; exit 3; }
[ "$n" -ge 1 ] || { log "FAIL: no NM"; exit 3; }

mkdir -p "$R/genjh"
javac -cp "$(hadoop classpath)" -d "$R/genjh" "$R/harness/GenJh.java"; log "javac GenJh rc=$?"

# ---- B3e step 2 / A6: real pi job ----
start_jhs pi || exit 4
log "pi job"
timeout 600 yarn jar "$EX" pi 2 10 > "$L/pi.log" 2>&1; log "pi rc=$?"
grep -E 'completed successfully|failed|Estimated value' "$L/pi.log"
log "pi REST count: $(rest_count)"
ok=0
for i in $(seq 1 18); do
  hdfs dfs -ls -R $HB/done 2>/dev/null | grep -q '\.jhist$' && { ok=1; break; }
  sleep 10; rest_count > /dev/null
done
log "pi .jhist in done: $ok"; hdfs dfs -ls -R $HB/done | grep jhist
log "pi REST count after move: $(rest_count)"
stop_jhs; save_jhs_log pi

# ---- step 3: empty-done baseline ----
hdfs dfs -mv $HB/done /tmp/jh-done-real; log "moved done aside rc=$?"
start_jhs baseline || exit 4
three_rounds baseline
stop_jhs; save_jhs_log baseline

# ---- step 4: generate 100,000 synthetic entries ----
log "GenJh done 1 100000"
timeout 1800 java -cp "$(hadoop classpath):$R/genjh" GenJh done 1 100000 "$ME" > "$L/genjh-done.log" 2>&1; log "GenJh rc=$?"
grep -v progress "$L/genjh-done.log" | tail -5
hdfs dfs -count $HB/done | tee "$L/done-count.txt"
hdfs dfs -ls -R $HB/done > "$R/tmp/done-ls.txt"
log "jhist files: $(grep -c '\.jhist$' "$R/tmp/done-ls.txt"); conf files: $(grep -c '_conf\.xml$' "$R/tmp/done-ls.txt"); dirs: $(grep -c '^d' "$R/tmp/done-ls.txt")"
grep '^d' "$R/tmp/done-ls.txt" | head -5
: > "$R/tmp/done-ls.txt"

# ---- step 5: the three caps ----
for cap in 2000 20000 200000; do
  set_cap "$cap"
  start_jhs "cap$cap" || exit 4
  three_rounds "cap$cap"
  stop_jhs; save_jhs_log "cap$cap"
done

# ---- step 6 / A6: overshoot with failing moves, cap 2000 ----
set_cap 2000
start_jhs overshoot || exit 4
reading overshoot-pre 1
hdfs dfs -count $HB/done | tee "$L/overshoot-done-count.txt"
q=$(awk '{print $1+$2}' "$L/overshoot-done-count.txt")
hdfs dfsadmin -setQuota "$q" $HB/done; log "setQuota $q rc=$?"
hdfs dfs -count -q $HB/done | tee "$L/overshoot-quota.txt"
log "GenJh intermediate 200001 5000"
timeout 900 java -cp "$(hadoop classpath):$R/genjh" GenJh intermediate 200001 5000 "$ME" > "$L/genjh-intermediate.log" 2>&1; log "GenJh rc=$?"
grep -v progress "$L/genjh-intermediate.log" | tail -3
log "intermediate jhist files: $(hdfs dfs -ls $HB/done_intermediate/$ME | grep -c '\.jhist$')"
log "trigger scan: REST count $(rest_count)"
sleep 60
reading overshoot-post 1
jl=$(jhs_log)
log "log counts: 'Error while trying to move a job to done' $(grep -c 'Error while trying to move a job to done' "$jl"); 'Waiting to remove MOVE_FAILED' $(grep -c 'Waiting to remove MOVE_FAILED' "$jl"); 'Waiting to remove IN_INTERMEDIATE' $(grep -c 'Waiting to remove IN_INTERMEDIATE' "$jl"); 'QuotaExceeded' $(grep -c 'QuotaExceeded' "$jl")"
grep 'Waiting to remove' "$jl" | tail -2
log "intermediate jhist files still there: $(hdfs dfs -ls $HB/done_intermediate/$ME | grep -c '\.jhist$')"
stop_jhs; save_jhs_log overshoot
hdfs dfsadmin -clrQuota $HB/done; log "clrQuota rc=$?"
log "cluster-run end (stop_all follows)"
