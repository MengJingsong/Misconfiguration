#!/usr/bin/env bash
# Stage-4 cluster tier (B3, A6-A9) for order 41 on pc91: pseudo-distributed HDFS + YARN from a distribution copy.
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1
H=$R/hadoop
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
  sleep 3
  ps -u "$ME" -o pid=,args= | awk '/java/ && /'"mapreduce.reduce.markreset.buffer.percent-reserveSpace"'/ && !/awk/' \
    | tee "$L/leftover-after-stop.txt"
  log "leftover java processes with the run folder in their args: $(wc -l < "$L/leftover-after-stop.txt")"
}
trap stop_all EXIT

log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"
log "ports in use (should be empty):"
ss -ltn | awk '{print $4}' | grep -E ':(9000|9870|9864|9866|9867|9868|8030|8031|8032|8033|8088|8040|8042|13562)$'

# ---- step 1: configuration (B3a, A6) ----
rm -rf "$C"; cp -r "$H/etc/hadoop" "$C"
cat >> "$C/hadoop-env.sh" <<EOF
export JAVA_HOME=$JAVA_HOME
export HADOOP_HEAPSIZE_MAX=1g
export HADOOP_PID_DIR=$R/pids
export HADOOP_LOG_DIR=$R/logs/daemons
EOF
cat > "$C/core-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
  <property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property>
  <property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
EOF
cat > "$C/hdfs-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
  <property><name>dfs.replication</name><value>1</value></property>
  <property><name>dfs.namenode.name.dir</name><value>$R/nn</value></property>
  <property><name>dfs.datanode.data.dir</name><value>$R/dn</value></property>
</configuration>
EOF
cat > "$C/yarn-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
  <property><name>yarn.nodemanager.aux-services</name><value>mapreduce_shuffle</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>6144</value></property>
  <property><name>yarn.scheduler.minimum-allocation-mb</name><value>512</value></property>
  <property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
  <property><name>yarn.nodemanager.delete.debug-delay-sec</name><value>600</value></property>
</configuration>
EOF
cat > "$C/mapred-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
  <property><name>mapreduce.framework.name</name><value>yarn</value></property>
  <property><name>yarn.app.mapreduce.am.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.map.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.reduce.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.reduce.memory.mb</name><value>1536</value></property>
  <property><name>mapreduce.reduce.java.opts</name><value>-Xmx1024m -XX:+UseParallelGC -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:&lt;LOG_DIR&gt;/gc.log</value></property>
  <property><name>mapreduce.map.memory.mb</name><value>1024</value></property>
  <property><name>mapreduce.job.reduces</name><value>1</value></property>
</configuration>
EOF
cp -r "$C" "$L/conf-used"

# ---- step 2: format and start (A8) ----
hdfs namenode -format -nonInteractive > "$L/format.log" 2>&1; log "format rc=$?"
hdfs --daemon start namenode; hdfs --daemon start datanode
yarn --daemon start resourcemanager; yarn --daemon start nodemanager
sleep 10
jps | tee "$L/jps-start.txt"
hdfs dfsadmin -safemode wait
for i in $(seq 1 60); do
  n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && break; sleep 2
done
log "NM registered: $n"
[ "$(grep -cE 'NameNode|DataNode|ResourceManager|NodeManager' "$L/jps-start.txt")" -ge 4 ] || { log "FAIL: daemons not up"; exit 3; }

# ---- step 3: input (B3c) ----
seq 1 400000 > "$R/in.txt"; seq 1 600 > "$R/inC.txt"
hdfs dfs -mkdir -p /in /inC
hdfs dfs -put -f "$R/in.txt" /in/in.txt; hdfs dfs -put -f "$R/inC.txt" /inC/inC.txt
hdfs dfs -ls -R /in /inC
# job jar
rm -rf "$R/job/classes"; mkdir -p "$R/job/classes"
javac -cp "$(hadoop classpath)" -d "$R/job/classes" "$R/harness/MarkResetCap.java" || { log "FAIL: javac"; exit 4; }
jar cf "$R/job/MarkResetCap.jar" -C "$R/job/classes" . ; ls -l "$R/job/MarkResetCap.jar"

# ---- step 4: runs ----
runjob() {
  local label=$1 in=$2; shift 2
  log "job $label: yarn jar MarkResetCap.jar MarkResetCap -Dmrc.label=$label -Dmrc.pauseSec=60 $* $in /out-$label"
  yarn jar "$R/job/MarkResetCap.jar" MarkResetCap -Dmrc.label="$label" -Dmrc.pauseSec=60 "$@" "$in" "/out-$label" \
    > "$L/$label.client.log" 2>&1 &
  local cpid=$! app="" got="" i pid cont
  for i in $(seq 1 120); do
    app=$(grep -o 'application_[0-9]*_[0-9]*' "$L/$label.client.log" | head -1); [ -n "$app" ] && break; sleep 1
  done
  log "$label app=$app client pid=$cpid"
  for i in $(seq 1 1200); do
    got=$(grep -l '^MRC P1' "$R/nm-logs/$app"/*/stderr 2>/dev/null | head -1); [ -n "$got" ] && break
    kill -0 "$cpid" 2>/dev/null || break; sleep 1
  done
  if [ -n "$got" ]; then
    cont=$(basename "$(dirname "$got")")
    pid=$(ps -u "$ME" -o pid=,args= | awk -v c="$cont" '$2 ~ /bin\/java$/ && /org.apache.hadoop.mapred.YarnChild/ && index($0, c) && !/awk/ {print $1}' | head -1)
    log "$label P1 seen in $cont, YarnChild pid=$pid"
    jcmd "$pid" GC.class_histogram > "$L/$label.histo.txt" 2>&1
    awk '$4=="[B"' "$L/$label.histo.txt" > "$L/$label.histo-B.txt"; head -15 "$L/$label.histo.txt" > "$L/$label.histo-top.txt"
    jstat -gc "$pid" 1000 10 > "$L/$label.jstat.txt" 2>&1
    find "$R/nm-local" -path "*$app*" -name '*backup_*' -exec ls -l {} + > "$L/$label.backup-pause.txt" 2>&1
    log "$label pause readings: [B $(cat "$L/$label.histo-B.txt"); backup(pause) $(awk '{print $5, $NF}' "$L/$label.backup-pause.txt" | tr '\n' ' ')"
  else
    log "$label: P1 never seen"
  fi
  wait "$cpid"; local rc=$?
  log "$label client rc=$rc"
  find "$R/nm-local" -path "*$app*" -name '*backup_*' -exec ls -l {} + > "$L/$label.backup-after.txt" 2>&1
  mkdir -p "$L/$label.containers"; cp -r "$R/nm-logs/$app"/* "$L/$label.containers/" 2>/dev/null
  hdfs dfs -cat "/out-$label/part-r-00000" > "$L/$label.output.txt" 2>&1
  hdfs dfs -rm -r -skipTrash "/out-$label" > /dev/null 2>&1
  local rs rdir M created dH res
  rs=$(grep -l 'MRC RESULT' "$L/$label.containers"/*/stderr 2>/dev/null | head -1)
  rdir=$(dirname "${rs:-$L/none/x}")
  M=$(grep -ho 'Created a new BackupStore with a memory of [0-9]*' "$rdir/syslog" 2>/dev/null | awk '{print $NF}' | head -1)
  created=$(grep -c 'Created file: output/backup_' "$rdir/syslog" 2>/dev/null)
  res=$(grep -h 'MRC RESULT' "$rdir/stderr" 2>/dev/null | head -1)
  echo "CLCHK,$label,app=$app,rc=$rc,M=${M:-none},createdFile=${created:-0},backupAfter=$(awk '/backup_.*\.out$/ && !/\.crc/ {print $5}' "$L/$label.backup-after.txt" | head -1),histoB=$(awk '{print $3}' "$L/$label.histo-B.txt" 2>/dev/null),$res" \
    | tee -a "$L/clchk.csv"
  # free the app's local data once read (map outputs, shuffle files, backup file)
  rm -rf "$R/nm-local/usercache/$ME/appcache/$app"
}

runjob A000  /in -Dmapreduce.reduce.markreset.buffer.percent=0.0 -Dmrc.mode=mark
runjob A005  /in -Dmapreduce.reduce.markreset.buffer.percent=0.05 -Dmrc.mode=mark
runjob A010  /in -Dmapreduce.reduce.markreset.buffer.percent=0.10 -Dmrc.mode=mark
runjob A020  /in -Dmapreduce.reduce.markreset.buffer.percent=0.20 -Dmrc.mode=mark
runjob B     /in -Dmapreduce.reduce.markreset.buffer.percent=0.20 -Dmapreduce.reduce.markreset.buffer.size=67108864 -Dmrc.mode=mark
runjob N     /in -Dmapreduce.reduce.markreset.buffer.percent=0.20 -Dmrc.mode=nomark
runjob A010r /in -Dmapreduce.reduce.markreset.buffer.percent=0.10 -Dmrc.mode=mark
runjob A020r /in -Dmapreduce.reduce.markreset.buffer.percent=0.20 -Dmrc.mode=mark
runjob C     /inC -Dmrc.job=C -Dmapreduce.reduce.markreset.buffer.percent=0.10 -Dmrc.mode=mark \
  -Dmapreduce.task.io.sort.mb=256 -Dmapreduce.map.memory.mb=1536 -Dmapreduce.map.java.opts=-Xmx1200m

log "all jobs done"
# step 6 happens in the EXIT trap; then the daemon logs are compressed for keeping
