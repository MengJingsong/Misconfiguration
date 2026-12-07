#!/usr/bin/env bash
# Stage-4 cluster tier (B3, A6-A8) for order 42 on pc91: pseudo-distributed HDFS + YARN from a distribution copy.
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-run1
H=$R/hadoop
HP=$R/hadoop-probe
C=$R/conf
L=$R/logs/cluster
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$R/logs/daemons HADOOP_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
mkdir -p "$L" "$R/logs/daemons" "$R/pids" "$R/job"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z')] $*"; }
ME=$(id -un)

stop_all() {
  log "stopping daemons"
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 5
  ps -u "$ME" -o pid=,args= | awk '/java/ && /reserve-availableSize-run1/ && !/awk/' > "$L/leftover-after-stop.txt"
  if [ -s "$L/leftover-after-stop.txt" ]; then
    log "leftover java processes, killing: $(awk '{print $1}' "$L/leftover-after-stop.txt" | tr '\n' ' ')"
    awk '{print $1}' "$L/leftover-after-stop.txt" | xargs -r kill -9; sleep 2
  fi
  log "leftover after kill: $(ps -u "$ME" -o pid=,args= | awk '/java/ && /reserve-availableSize-run1/ && !/awk/' | wc -l)"
}
trap stop_all EXIT

log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"
log "ports in use (should be none):"
ss -ltn | awk '{print $4}' | grep -E ':(9000|9870|9864|9866|9867|9868|8030|8031|8032|8033|8088|8040|8042|13562)$'

# ---- distribution copies (A6) ----
[ -d "$H" ] || cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 "$H"
rm -rf "$HP"; cp -al "$H" "$HP"
rm -f "$HP/share/hadoop/mapreduce/hadoop-mapreduce-client-core-3.4.2.jar"
cp "$R/probe-jar/hadoop-mapreduce-client-core-3.4.2.jar" "$HP/share/hadoop/mapreduce/" || { log "FAIL: no probe jar"; exit 3; }
md5sum "$H/share/hadoop/mapreduce/hadoop-mapreduce-client-core-3.4.2.jar" "$HP/share/hadoop/mapreduce/hadoop-mapreduce-client-core-3.4.2.jar" \
  /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2/share/hadoop/mapreduce/hadoop-mapreduce-client-core-3.4.2.jar

# ---- configuration (B3a, A6) ----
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
  <property><name>dfs.namenode.name.dir</name><value>file://$R/nn</value></property>
  <property><name>dfs.datanode.data.dir</name><value>file://$R/dn</value></property>
</configuration>
EOT
cat > "$C/yarn-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>yarn.nodemanager.aux-services</name><value>mapreduce_shuffle</value></property>
  <property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>6144</value></property>
  <property><name>yarn.scheduler.maximum-allocation-mb</name><value>4096</value></property>
  <property><name>yarn.scheduler.minimum-allocation-mb</name><value>512</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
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
  <property><name>mapreduce.reduce.memory.mb</name><value>2048</value></property>
  <property><name>mapreduce.reduce.java.opts</name><value>-Xmx1536m -XX:+UseParallelGC</value></property>
  <property><name>mapreduce.map.memory.mb</name><value>1536</value></property>
  <property><name>mapreduce.map.java.opts</name><value>-Xmx1200m</value></property>
  <property><name>mapreduce.job.reduces</name><value>1</value></property>
  <property><name>mapreduce.task.timeout</name><value>1200000</value></property>
</configuration>
EOT
cp -r "$C" "$L/conf-used"

# ---- format and start (A6: --daemon, no start-dfs.sh) ----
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

# ---- input and job jar (B3e step 2) ----
hdfs dfs -mkdir -p /mr && echo x | hdfs dfs -put - /mr/in.txt
hdfs dfs -ls /mr
rm -rf "$R/job/classes"; mkdir -p "$R/job/classes"
javac -cp "$(hadoop classpath)" -d "$R/job/classes" "$R/harness/MarkResetJob.java" || { log "FAIL: javac"; exit 4; }
jar cf "$R/job/markreset.jar" -C "$R/job/classes" . ; ls -l "$R/job/markreset.jar"

# ---- one hold-point reading (B3d) ----
reading() {  # label hold app pid
  local lab=$1 hp=$2 app=$3 pid=$4 f="$L/$1.$2"
  jcmd "$pid" GC.class_histogram > "$f.histo.txt" 2>&1
  awk '$4=="[B"' "$f.histo.txt" > "$f.histo-B.txt"; head -14 "$f.histo.txt" > "$f.histo-top.txt"
  jstat -gc "$pid" > "$f.jstat.txt" 2>&1
  find "$R/nm-local" -path "*$app*" -name 'backup_*.out' -printf '%s %p\n' > "$f.backup.txt" 2>&1
  du -sb "$R/nm-local" > "$f.du.txt" 2>&1
  grep VmRSS "/proc/$pid/status" > "$f.rss.txt" 2>&1
  log "$lab $hp: [B=$(awk '{print $3}' "$f.histo-B.txt") backup=$(awk '{print $1}' "$f.backup.txt" | tr '\n' ' ') $(cat "$f.rss.txt")"
}

# ---- runs (B3b/B3e step 3, A7) ----
runjob() {
  local label=$1; shift
  log "job $label: yarn jar markreset.jar MarkResetJob -Dmarkreset.label=$label $* /mr/in.txt /mr/out-$label"
  yarn jar "$R/job/markreset.jar" MarkResetJob -Dmarkreset.label="$label" "$@" /mr/in.txt "/mr/out-$label" \
    > "$L/$label.client.log" 2>&1 &
  local cpid=$! app="" i st cont pid="" hp
  for i in $(seq 1 120); do
    app=$(grep -o 'application_[0-9]*_[0-9]*' "$L/$label.client.log" | head -1); [ -n "$app" ] && break; sleep 1
  done
  log "$label app=$app client pid=$cpid"
  for hp in H1 H2; do
    st=""
    for i in $(seq 1 1500); do
      st=$(grep -l "^HOLD $hp start" "$R/nm-logs/$app"/*/stderr 2>/dev/null | head -1); [ -n "$st" ] && break
      kill -0 "$cpid" 2>/dev/null || break; sleep 1
    done
    if [ -z "$st" ]; then log "$label: HOLD $hp start never seen"; continue; fi
    cont=$(basename "$(dirname "$st")")
    pid=$(ps -u "$ME" -o pid=,args= | awk -v c="$cont" '$2 ~ /bin\/java$/ && /org.apache.hadoop.mapred.YarnChild/ && index($0, c) && !/awk/ {print $1}' | head -1)
    log "$label HOLD $hp start seen in $cont, YarnChild pid=$pid"
    [ "${NOREAD:-0}" = 1 ] || reading "$label" "$hp" "$app" "$pid"
  done
  wait "$cpid"; local rc=$?
  log "$label client rc=$rc"
  find "$R/nm-local" -path "*$app*" -name 'backup_*.out' -printf '%s %p\n' > "$L/$label.backup-after.txt" 2>&1
  mkdir -p "$L/$label.containers"; cp -r "$R/nm-logs/$app"/* "$L/$label.containers/" 2>/dev/null
  hdfs dfs -cat "/mr/out-$label/part-r-00000" > "$L/$label.output.txt" 2>&1
  log "$label output: $(cat "$L/$label.output.txt")"
  hdfs dfs -rm -r -skipTrash "/mr/out-$label" > /dev/null 2>&1
  rm -rf "$R/nm-local/usercache/$ME/appcache/$app"
}

U=2684354
runjob C0   -Dmarkreset.mode=uniform -Dmarkreset.records=$U -Dmapreduce.reduce.markreset.buffer.percent=0.0
runjob C5   -Dmarkreset.mode=uniform -Dmarkreset.records=$U -Dmapreduce.reduce.markreset.buffer.percent=0.05
runjob C10  -Dmarkreset.mode=uniform -Dmarkreset.records=$U -Dmapreduce.reduce.markreset.buffer.percent=0.10
runjob C25  -Dmarkreset.mode=uniform -Dmarkreset.records=$U -Dmapreduce.reduce.markreset.buffer.percent=0.25
runjob CS   -Dmarkreset.mode=uniform -Dmarkreset.records=$U -Dmapreduce.reduce.markreset.buffer.percent=0.25 -Dmapreduce.reduce.markreset.buffer.size=33554432
runjob CA0  -Dmarkreset.mode=adversarial -Dmarkreset.records=400 -Dmapreduce.reduce.markreset.buffer.percent=0.0
runjob CA   -Dmarkreset.mode=adversarial -Dmarkreset.records=400 -Dmapreduce.reduce.markreset.buffer.percent=0.0 -Dmapreduce.reduce.markreset.buffer.size=67108864
runjob CR   -Dmarkreset.mode=uniform -Dmarkreset.records=$U -Dmapreduce.reduce.markreset.buffer.percent=0.0 -Dmarkreset.reducer=retain -Dmarkreset.retain.records=745654
NOREAD=1 runjob C0p -Dmarkreset.mode=uniform -Dmarkreset.records=$U -Dmapreduce.reduce.markreset.buffer.percent=0.0 -Dmarkreset.hold.ms=5000 -Dmapreduce.reduce.env=HADOOP_MAPRED_HOME=$HP
NOREAD=1 runjob C5p -Dmarkreset.mode=uniform -Dmarkreset.records=$U -Dmapreduce.reduce.markreset.buffer.percent=0.05 -Dmarkreset.hold.ms=5000 -Dmapreduce.reduce.env=HADOOP_MAPRED_HOME=$HP

log "all jobs done"
