#!/usr/bin/env bash
# Stage-4 cluster tier (B3 + A5-A8 of 2026-12-03) for order 46 on pc91: pseudo-distributed HDFS + YARN from a distribution copy.
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit-run1
BASE=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
H=$R/hadoop
C=$R/conf
L=$R/logs/cluster
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$R/logs/daemons HADOOP_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
EX=$H/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar
ME=$(id -un)
mkdir -p "$L" "$R/logs/daemons" "$R/pids"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }

stop_all() {
  log "stopping daemons"
  touch "$R/sampler.stop"
  for a in $(yarn application -list 2>/dev/null | grep -o 'application_[0-9]*_[0-9]*'); do yarn application -kill "$a"; done
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 5
  ps -u "$ME" -o pid=,args= | awk '/java/ && /spillFilesCountLimit-run1/ && !/awk/' | tee "$L/leftover-after-stop.txt"
  log "leftover java processes with the run folder in their args: $(wc -l < "$L/leftover-after-stop.txt")"
}
trap stop_all EXIT

log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"
ulimit -n 65536 2>/dev/null || ulimit -n "$(ulimit -Hn)"; log "ulimit -n = $(ulimit -n)"
log "ports in use (should be empty):"
ss -ltn | awk '{print $4}' | grep -E ':(9000|9870|9864|9866|9867|9868|8030|8031|8032|8033|8088|8040|8042|13562|10020|19888)$'
[ -d "$H" ] || cp -a "$BASE" "$H"
"$H/bin/hadoop" version | head -1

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
  <property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>4096</value></property>
  <property><name>yarn.nodemanager.delete.debug-delay-sec</name><value>600</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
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

# ---- B3e step 1 / A5: format and start ----
hdfs namenode -format -nonInteractive > "$L/format.log" 2>&1; log "format rc=$?"
hdfs --daemon start namenode; hdfs --daemon start datanode
yarn --daemon start resourcemanager; yarn --daemon start nodemanager
sleep 10
jps | tee "$L/jps-start.txt"
timeout 300 hdfs dfsadmin -safemode wait
n=0
for i in $(seq 1 60); do
  n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && break; sleep 2
done
log "NM registered: $n"
[ "$(grep -cE ' (NameNode|DataNode|ResourceManager|NodeManager)$' "$L/jps-start.txt")" -ge 4 ] || { log "FAIL: daemons not up"; exit 3; }
[ "$n" -ge 1 ] || { log "FAIL: no NM"; exit 3; }

# ---- B3e step 2: input ----
log "teragen"
timeout 1200 hadoop jar "$EX" teragen -Dmapreduce.job.maps=1 -Ddfs.blocksize=268435456 2000000 /tin > "$L/teragen.log" 2>&1
log "teragen rc=$?"
grep -E 'completed successfully|failed|Launched map tasks|Bytes Written' "$L/teragen.log"
hdfs dfs -du -s /tin | tee "$L/input-du.txt"
hdfs fsck /tin -files -blocks > "$L/input-fsck.txt" 2>&1; grep -E 'part-m|Total blocks|Total size' "$L/input-fsck.txt"
rm -rf "$R/nm-local/usercache/$ME/appcache/"*

FIXED=(-Dmapreduce.task.io.sort.mb=10 -Dmapreduce.task.io.sort.factor=100 -Dmapreduce.map.output.compress=false
       -Dmapreduce.map.maxattempts=1 -Dmapreduce.job.reduces=1 -Dmapreduce.input.fileinputformat.split.minsize=268435456
       -Dmapreduce.map.speculative=false)

sampler() {  # $1 out file
  local end=$(( $(date +%s) + 1200 )) t
  echo "t spillN spillB fileoutN fileoutB" > "$1"
  while [ ! -e "$R/sampler.stop" ] && [ "$(date +%s)" -lt "$end" ]; do
    t=$(date +%s.%N)
    find "$R/nm-local/usercache" -type f \( -name '*_spill_*.out' -o -name file.out \) -printf '%f %s\n' 2>/dev/null | \
      awk -v t="$t" '/_spill_/{n++; s+=$2} $1=="file.out"{fn++; fs+=$2} END{print t, n+0, s+0, fn+0, fs+0}' >> "$1"
    sleep 0.2
  done
}

runjob() {  # $1 = L
  local Lv=$1 lab=L$1 app
  rm -f "$R/sampler.stop"
  sampler "$L/$lab.samples.txt" &
  local spid=$!
  log "job $lab: hadoop jar terasort -Dmapreduce.task.spill.files.count.limit=$Lv ${FIXED[*]} /tin /tout-$lab"
  timeout 1200 hadoop jar "$EX" terasort -Dmapreduce.task.spill.files.count.limit="$Lv" "${FIXED[@]}" /tin "/tout-$lab" \
    > "$L/$lab.client.log" 2>&1
  log "$lab client rc=$?"
  sleep 1; touch "$R/sampler.stop"; wait "$spid"
  app=$(grep -o 'application_[0-9]*_[0-9]*' "$L/$lab.client.log" | head -1)
  log "$lab app=$app; $(grep -E 'completed successfully|failed with state|Job job_.* (completed|failed)' "$L/$lab.client.log" | head -2 | tr '\n' ' ')"
  find "$R/nm-local/usercache/$ME/appcache/$app" -type f \( -name '*_spill_*.out' -o -name file.out \) -printf '%P %s\n' 2>/dev/null \
    | sort -V > "$L/$lab.postrun-listing.txt"
  log "$lab post-run: $(grep -c '_spill_' "$L/$lab.postrun-listing.txt") spill files, $(awk '/_spill_/{s+=$2} END{print s+0}' "$L/$lab.postrun-listing.txt") B; file.out: $(grep -c 'file.out' "$L/$lab.postrun-listing.txt")"
  sleep 3
  mkdir -p "$L/$lab.containers"
  local nmap=0 d
  for d in "$R/nm-logs/$app"/*; do
    [ -d "$d" ] || continue
    if grep -q 'Processing split' "$d/syslog" 2>/dev/null; then
      nmap=$((nmap+1)); mkdir -p "$L/$lab.containers/map-$(basename "$d")"; cp "$d"/syslog "$d"/stderr "$d"/stdout "$L/$lab.containers/map-$(basename "$d")/" 2>/dev/null
    else
      mkdir -p "$L/$lab.containers/$(basename "$d")"; cp "$d"/syslog "$L/$lab.containers/$(basename "$d")/" 2>/dev/null
    fi
  done
  local ms; ms=$(ls -d "$L/$lab.containers"/map-* 2>/dev/null | head -1)
  echo "CLCHK,$lab,app=$app,mapContainers=$nmap,finishedSpill=$(grep -c 'Finished spill' "$ms/syslog" 2>/dev/null),tooMany=$(grep -c 'Too many spill files' "$ms/syslog" 2>/dev/null),$(grep -o 'Too many spill files[^)]*current spill count: [0-9]*' "$ms/syslog" 2>/dev/null | head -1),peakSpillN=$(awk 'NR>1 && $2>m{m=$2} END{print m+0}' "$L/$lab.samples.txt"),peakSpillB=$(awk 'NR>1 && $3>m{m=$3} END{print m+0}' "$L/$lab.samples.txt"),peakTotal=$(awk 'NR>1 && $3+$5>m{m=$3+$5} END{print m+0}' "$L/$lab.samples.txt"),maxFileOut=$(awk 'NR>1 && $5>m{m=$5} END{print m+0}' "$L/$lab.samples.txt"),samples=$(($(wc -l < "$L/$lab.samples.txt")-1))" | tee -a "$L/clchk.csv"
  hdfs dfs -rm -r -skipTrash "/tout-$lab" > /dev/null 2>&1
  rm -rf "$R/nm-local/usercache/$ME/appcache/$app"
  log "appcache left: $(ls "$R/nm-local/usercache/$ME/appcache/" 2>/dev/null | tr '\n' ' '); free on /mydata: $(df -h /mydata | tail -1)"
}

for Lv in -1 64 4 8 16; do runjob "$Lv"; done
log "all jobs done"
jps > "$L/jps-before-stop.txt" 2>&1
