#!/usr/bin/env bash
# Stage-4 cluster tier (B3, A6-A9) for order 43 on pc82: pseudo-distributed HDFS + YARN from a distribution copy.
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2-run1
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
  ps -u "$ME" -o pid=,args= | awk '/java/ && /reserve-availableSize-2-run1/ && !/awk/' | tee "$L/leftover-after-stop.txt"
  log "leftover java processes with the run folder in their args: $(wc -l < "$L/leftover-after-stop.txt")"
}
trap stop_all EXIT

log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"
log "ports in use (should be empty):"
ss -ltn | awk '{print $4}' | grep -E ':(9000|9870|9864|9866|9867|9868|8030|8031|8032|8033|8088|8040|8042|13562)$'

# ---- B3a / A6: configuration ----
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
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>6144</value></property>
  <property><name>yarn.scheduler.maximum-allocation-mb</name><value>4096</value></property>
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
</configuration>
EOT
cp -r "$C" "$L/conf-used"

# ---- B3e step 1 / A8: format and start ----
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
hdfs dfs -mkdir -p /markcap/in && echo x | hdfs dfs -put - /markcap/in/one.txt
hdfs dfs -ls -R /markcap
rm -rf "$R/job/classes"; mkdir -p "$R/job/classes"
javac -cp "$(hadoop classpath)" -d "$R/job/classes" "$R/harness/MarkCap.java" || { log "FAIL: javac"; exit 4; }
jar cf "$R/job/markcap.jar" -C "$R/job/classes" . ; ls -l "$R/job/markcap.jar"

FIXED=(-Dmapreduce.job.reduces=1 -Dmapreduce.reduce.memory.mb=2048 -Dmapreduce.reduce.java.opts=-Xmx1536m
       -Dmapreduce.map.memory.mb=1536 -Dmapreduce.map.java.opts=-Xmx1024m -Dmapreduce.task.io.sort.mb=256
       -Dmapreduce.map.output.compress=false)

waittag() {  # $1 app, $2 tag, $3 client pid -> prints stderr path
  local f i
  for i in $(seq 1 1500); do
    f=$(grep -l "^MARKCAP-PAUSE-$2 " "$R/nm-logs/$1"/*/stderr 2>/dev/null | head -1); [ -n "$f" ] && { echo "$f"; return 0; }
    kill -0 "$3" 2>/dev/null || return 1; sleep 1
  done
  return 1
}

sample() {  # $1 label, $2 tag, $3 pid, $4 app
  jcmd "$3" GC.class_histogram > "$L/$1.histo-$2.txt" 2>&1
  awk '$4=="[B"' "$L/$1.histo-$2.txt" > "$L/$1.histoB-$2.txt"
  jstat -gc "$3" 1000 3 > "$L/$1.jstat-$2.txt" 2>&1
  find "$R/nm-local" -path "*$4*" -name '*backup_*' -exec ls -l {} + > "$L/$1.backup-$2.txt" 2>&1
  log "$1 pause $2: [B $(awk '{print $3}' "$L/$1.histoB-$2.txt"); backup files: $(awk '{print $5, $NF}' "$L/$1.backup-$2.txt" | tr '\n' ' ')"
}

runjob() {
  local label=$1 n=$2 vlen=$3; shift 3
  log "job $label: yarn jar markcap.jar MarkCap ${FIXED[*]} $* -Dmarkcap.label=$label -Dmarkcap.n=$n -Dmarkcap.vlen=$vlen /markcap/in /markcap/out-$label"
  yarn jar "$R/job/markcap.jar" MarkCap "${FIXED[@]}" "$@" -Dmarkcap.label="$label" -Dmarkcap.n="$n" -Dmarkcap.vlen="$vlen" \
    /markcap/in "/markcap/out-$label" > "$L/$label.client.log" 2>&1 &
  local cpid=$! app="" f="" i pid="" cont tag
  for i in $(seq 1 120); do
    app=$(grep -o 'application_[0-9]*_[0-9]*' "$L/$label.client.log" | head -1); [ -n "$app" ] && break; sleep 1
  done
  log "$label app=$app client pid=$cpid"
  for tag in A B C; do
    if f=$(waittag "$app" "$tag" "$cpid"); then
      if [ -z "$pid" ]; then
        cont=$(basename "$(dirname "$f")")
        pid=$(ps -u "$ME" -o pid=,args= | awk -v c="$cont" '$2 ~ /bin\/java$/ && /org.apache.hadoop.mapred.YarnChild/ && index($0, c) && !/awk/ {print $1}' | head -1)
        log "$label reduce container $cont, YarnChild pid=$pid ($(ps -o args= -p "$pid" | grep -o 'attempt_[0-9_a-z]*' | head -1))"
      fi
      sample "$label" "$tag" "$pid" "$app"
    else
      log "$label: PAUSE-$tag never seen"
    fi
  done
  wait "$cpid"; local rc=$?
  log "$label client rc=$rc"
  find "$R/nm-local" -path "*$app*" -name '*backup_*' -exec ls -l {} + > "$L/$label.backup-after.txt" 2>&1
  mkdir -p "$L/$label.containers"; cp -r "$R/nm-logs/$app"/* "$L/$label.containers/" 2>/dev/null
  hdfs dfs -cat "/markcap/out-$label/part-r-00000" > "$L/$label.output.txt" 2>&1
  hdfs dfs -rm -r -skipTrash "/markcap/out-$label" > /dev/null 2>&1
  local rs rdir M created res
  rs=$(grep -l 'MARKCAP-RESULT' "$L/$label.containers"/*/stderr 2>/dev/null | head -1)
  rdir=$(dirname "${rs:-$L/none/x}")
  M=$(grep -ho 'Created a new BackupStore with a memory of [0-9]*' "$rdir/syslog" 2>/dev/null | awk '{print $NF}' | head -1)
  created=$(grep -c 'Created file: output/backup_' "$rdir/syslog" 2>/dev/null)
  res=$(grep -h 'MARKCAP-RESULT' "$rdir/stderr" 2>/dev/null | head -1)
  echo "CLCHK,$label,app=$app,rc=$rc,M=${M:-none},createdFile=${created:-0},histoB=$(cat "$L/$label.histoB-A.txt" "$L/$label.histoB-B.txt" 2>/dev/null | awk '{printf "%s ", $3}'),output=$(cat "$L/$label.output.txt" | tr '\t' ' '),$res" \
    | tee -a "$L/clchk.csv"
  rm -rf "$R/nm-local/usercache/$ME/appcache/$app"
}

runjob C0 131072 1015
runjob C1 131072 1015   -Dmapreduce.reduce.markreset.buffer.size=67108864
runjob C2 300    524287 -Dmapreduce.reduce.markreset.buffer.size=67108864
runjob C3 300    524287 -Dmapreduce.reduce.markreset.buffer.size=16777216
runjob C4 131072 1015   -Dmapreduce.reduce.markreset.buffer.percent=0.0625
runjob C5 30000  1015   -Dmapreduce.reduce.markreset.buffer.size=67108864

log "all jobs done"
