#!/usr/bin/env bash
# Stage-4 cluster tier (B3, A6-A10) for order 44 on pc72: pseudo-distributed HDFS + YARN from a distribution copy.
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed-run1
H=$R/hadoop
C=$R/conf
L=$R/logs/cluster
DL=$R/logs/daemons
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$DL HADOOP_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
mkdir -p "$L" "$DL" "$R/pids"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z')] $*"; }
ME=$(id -un)
NMLOG=$DL/hadoop-$ME-nodemanager-$(hostname).log
TESTJAR=$H/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar
PAT='IndexCache\$IndexInformation|mapred\.SpillRecord|java\.nio\.HeapByteBuffer$|ByteBufferAsLongBufferB'
NMSEG=none

stop_all() {
  log "stopping daemons"
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 5
  [ -f "$NMLOG" ] && mv "$NMLOG" "$DL/nm-$NMSEG.log"
  ps -u "$ME" -o pid=,args= | awk '/java/ && /totalMemoryAllowed-run1/ && !/awk/' | tee "$L/leftover-after-stop.txt"
  log "leftover java processes with the run folder in their args: $(wc -l < "$L/leftover-after-stop.txt")"
}
trap stop_all EXIT

log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1); nproc $(nproc)"
log "ports in use (should be empty):"
ss -ltn | awk '{print $4}' | grep -E ':(9000|9870|9864|9866|9867|9868|8030|8031|8032|8033|8088|8040|8042|13562|45454)$'

# ---- configuration (B3a, A6) ----
rm -rf "$C"; cp -r "$H/etc/hadoop" "$C"
cat >> "$C/hadoop-env.sh" <<EOT
export JAVA_HOME=$JAVA_HOME
export HADOOP_HEAPSIZE_MAX=1g
export YARN_NODEMANAGER_HEAPSIZE=1024
export HADOOP_PID_DIR=$R/pids
export HADOOP_LOG_DIR=$DL
EOT
echo 'log4j.logger.org.apache.hadoop.mapred.IndexCache=DEBUG' >> "$C/log4j.properties"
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
write_yarn() {  # $1 = knob value in MiB, or "unset"
  {
  cat <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>yarn.nodemanager.aux-services</name><value>mapreduce_shuffle</value></property>
  <property><name>yarn.nodemanager.aux-services.mapreduce_shuffle.class</name><value>org.apache.hadoop.mapred.ShuffleHandler</value></property>
  <property><name>yarn.nodemanager.address</name><value>localhost:45454</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>16384</value></property>
  <property><name>yarn.nodemanager.resource.cpu-vcores</name><value>40</value></property>
  <property><name>yarn.scheduler.minimum-allocation-mb</name><value>256</value></property>
  <property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
  <property><name>yarn.nodemanager.pmem-check-enabled</name><value>false</value></property>
EOT
  [ "$1" != unset ] && echo "  <property><name>mapreduce.reduce.shuffle.indexcache.mb</name><value>$1</value></property>"
  echo "</configuration>"
  } > "$C/yarn-site.xml"
}
write_yarn unset
cat > "$C/mapred-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>mapreduce.framework.name</name><value>yarn</value></property>
  <property><name>yarn.app.mapreduce.am.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.map.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.reduce.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.map.memory.mb</name><value>256</value></property>
  <property><name>mapreduce.reduce.memory.mb</name><value>256</value></property>
  <property><name>mapreduce.map.java.opts</name><value>-Xmx200m</value></property>
  <property><name>mapreduce.reduce.java.opts</name><value>-Xmx200m</value></property>
  <property><name>yarn.app.mapreduce.am.resource.mb</name><value>1024</value></property>
  <property><name>yarn.app.mapreduce.am.command-opts</name><value>-Xmx800m</value></property>
  <property><name>mapreduce.job.reduce.slowstart.completedmaps</name><value>1.0</value></property>
</configuration>
EOT
cp -r "$C" "$L/conf-used"

# ---- format and start (A6) ----
hdfs namenode -format -nonInteractive > "$L/format.log" 2>&1; log "format rc=$?"
hdfs --daemon start namenode; hdfs --daemon start datanode
yarn --daemon start resourcemanager
sleep 5
hdfs dfsadmin -safemode wait

nmpid() { cat "$R/pids/hadoop-$ME-nodemanager.pid" 2>/dev/null; }
histo() {  # $1 = out file
  local p; p=$(nmpid)
  jmap -histo:live "$p" > "$1" 2>&1
}
nm_restart() {  # $1 = knob value or unset; $2 = segment label
  yarn --daemon stop nodemanager 2>/dev/null; sleep 3
  [ -f "$NMLOG" ] && mv "$NMLOG" "$DL/nm-$NMSEG.log"
  NMSEG=$2
  write_yarn "$1"; cp "$C/yarn-site.xml" "$L/yarn-site-$2.xml"
  yarn --daemon start nodemanager
  local i n=0
  for i in $(seq 1 90); do
    n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && grep -q 'IndexCache created' "$NMLOG" 2>/dev/null && break; sleep 2
  done
  log "NM [$2] knob=$1 pid=$(nmpid) registered=$n; $(grep -h 'IndexCache created with max memory' "$NMLOG" | tail -1)"
  jps > "$L/jps-$2.txt"
  histo "$L/$2.histo-before.txt"
  log "NM [$2] before: $(grep -E "$PAT" "$L/$2.histo-before.txt" | awk '{printf "%s=%s ", $4, $2}') Total $(awk '/^Total/{print $3}' "$L/$2.histo-before.txt")"
}
runjob() {  # $1 = label; rest = generic options
  local label=$1; shift
  log "job $label: yarn jar tests.jar sleep $* -m 400 -r 400 -mt 1 -rt 1"
  yarn jar "$TESTJAR" sleep "$@" -m 400 -r 400 -mt 1 -rt 1 > "$L/$label.client.log" 2>&1 &
  local cpid=$! t0 now
  t0=$(date +%s)
  : > "$L/$label.samples.txt"
  while kill -0 "$cpid" 2>/dev/null; do
    sleep 30
    kill -0 "$cpid" 2>/dev/null || break
    now=$(date '+%T')
    jmap -histo:live "$(nmpid)" 2>&1 | grep -E "$PAT" | awk -v t="$now" '{print t, $2, $3, $4}' >> "$L/$label.samples.txt"
    if [ $(( $(date +%s) - t0 )) -gt 2400 ]; then log "$label: TIMEOUT, killing client"; kill "$cpid"; fi
  done
  wait "$cpid"; local rc=$?
  local app; app=$(grep -o 'application_[0-9]*_[0-9]*' "$L/$label.client.log" | head -1)
  log "$label client rc=$rc app=$app elapsed $(( $(date +%s) - t0 )) s"
  sleep 5
  histo "$L/$label.histo-after.txt"
  grep -E "$PAT|^Total|\[B$" "$L/$label.histo-after.txt" > "$L/$label.histo-sel.txt"
  local jid=${app#application_}
  grep -h "IndexCache MISS: MapId attempt_${jid}_m_" "$NMLOG" > "$L/$label.miss-lines.txt"
  local miss dmiss
  miss=$(wc -l < "$L/$label.miss-lines.txt"); dmiss=$(awk '{print $(NF-2)}' "$L/$label.miss-lines.txt" | sort -u | wc -l)
  local ii sr maxii maxsr shuffled failed
  ii=$(awk '$4 ~ /IndexCache\$IndexInformation/ {print $2}' "$L/$label.histo-after.txt"); sr=$(awk '$4=="org.apache.hadoop.mapred.SpillRecord" {print $2}' "$L/$label.histo-after.txt")
  maxii=$(awk '$4 ~ /IndexInformation/ {if ($2>m) m=$2} END {print m+0}' "$L/$label.samples.txt")
  maxsr=$(awk '$4 ~ /SpillRecord/ {if ($2>m) m=$2} END {print m+0}' "$L/$label.samples.txt")
  shuffled=$(grep -o 'Shuffled Maps *=[0-9]*' "$L/$label.client.log" | grep -o '[0-9]*$')
  failed=$(grep -o 'Failed Shuffles=[0-9]*' "$L/$label.client.log" | grep -o '[0-9]*$')
  echo "CLCHK,$label,app=$app,rc=$rc,succeeded=$(grep -c 'completed successfully' "$L/$label.client.log"),IndexInformation=${ii:-0},SpillRecord=${sr:-0},missLines=$miss,distinctMissMaps=$dmiss,sampleMaxIndexInformation=$maxii,sampleMaxSpillRecord=$maxsr,samples=$(awk '$4 ~ /IndexInformation/' "$L/$label.samples.txt" | wc -l),shuffledMaps=${shuffled:-none},failedShuffles=${failed:-none},histoTotal=$(awk '/^Total/{print $3}' "$L/$label.histo-after.txt"),histoB=$(awk '$4=="[B"{print $3}' "$L/$label.histo-after.txt")" \
    | tee -a "$L/clchk.csv"
  rm -rf "$R/nm-local/usercache/$ME/appcache/$app"
}

nm_restart 1 L1;       runjob L1
nm_restart 2 L2;       runjob L2
nm_restart 4 L4;       runjob L4
nm_restart unset L10u; runjob L10u
nm_restart 4 PJ;       runjob PJ -Dmapreduce.reduce.shuffle.indexcache.mb=1
runjob SJ
log "all jobs done"
