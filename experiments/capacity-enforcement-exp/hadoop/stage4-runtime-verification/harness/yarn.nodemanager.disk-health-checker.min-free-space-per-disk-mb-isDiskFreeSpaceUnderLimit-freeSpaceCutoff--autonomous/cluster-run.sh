#!/usr/bin/env bash
# Stage-4 cluster tier (B3 + A4-A7 of 2026-12-05) for order 61 on pc72: pseudo-distributed YARN (RM + 1 NM),
# fs.defaultFS=file:///, NM local-dirs and log-dirs on a dedicated 2 GiB ext2 (-m 0) loop filesystem.
# Arms (in order): N0, N512, N1024 (utilization check off), PC (N=0, utilization 50 %). Logs to $R/logs/cluster/.
set -uo pipefail
R=/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1
BASE=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
H=$R/hadoop; C=$R/conf; L=$R/logs/cluster; D=$R/logs/daemons; MNT=$R/nmdisk; IMG=$R/nm.img
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$D HADOOP_PID_DIR=$R/pids HADOOP_HEAPSIZE_MAX=1g
export HADOOP_CLIENT_OPTS="-Duser.home=$R/dshome"
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
DSJAR=$H/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar
ME=$(id -un)
mkdir -p "$L" "$D" "$R/pids" "$R/tmp" "$R/dshome"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
SAMPLERS=""
stop_samplers() { [ -n "$SAMPLERS" ] && kill $SAMPLERS 2>/dev/null; SAMPLERS=""; }
stop_daemons() {
  for a in $(curl -s --max-time 5 'http://localhost:8088/ws/v1/cluster/apps?states=NEW,NEW_SAVING,SUBMITTED,ACCEPTED,RUNNING' | grep -o 'application_[0-9]*_[0-9]*' | sort -u); do
    log "kill $a"; yarn application -kill "$a" > /dev/null 2>&1; done
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  sleep 3
  ps -u "$ME" -o pid=,args= | awk -v r="$R" 'index($0, r) && !/awk/ && !/cluster-run.sh|driver.sh|tee -a/' > "$L/leftover-after-stop.txt"
  if [ -s "$L/leftover-after-stop.txt" ]; then
    log "leftovers, kill -9:"; cat "$L/leftover-after-stop.txt"; awk '{print $1}' "$L/leftover-after-stop.txt" | xargs -r kill -9; sleep 2
  fi
}
cleanup() {
  stop_samplers; stop_daemons
  mountpoint -q "$MNT" && { log "umount $MNT"; sudo umount "$MNT"; }
  losetup -j "$IMG" | sed 's/^/still attached: /'
  log "cleanup done; processes with run folder in args: $(ps -u "$ME" -o args= | grep -v 'cluster-run.sh\|driver.sh' | grep -c "[f]reeSpaceCutoff-run1/hadoop")"
}
trap cleanup EXIT

log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"
for p in 8030 8031 8032 8033 8088 8040 8042 8048; do ss -ltn | awk '{print $4}' | grep -q ":$p\$" && { log "FAIL: port $p busy"; exit 2; }; done
[ -d "$H" ] || { log "cp -a $BASE $H"; cp -a "$BASE" "$H"; }
[ -d "$C" ] || { cp -r "$BASE/etc/hadoop" "$C"; }
"$H/bin/hadoop" version | head -1
cat > "$C/core-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>fs.defaultFS</name><value>file:///</value></property>
  <property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
EOT
# Loop filesystem (A4): ext2 -m 0, Free == Available
mountpoint -q "$MNT" && { log "FAIL: $MNT already mounted"; exit 2; }
rm -f "$IMG"; mkdir -p "$MNT"
truncate -s 2G "$IMG" && mkfs.ext2 -F -q -m 0 "$IMG" && sudo mount -o loop "$IMG" "$MNT" && sudo chown "$ME:$(id -gn)" "$MNT" || { log "FAIL: loop fs"; exit 2; }
losetup -j "$IMG"; findmnt -no SOURCE,FSTYPE,OPTIONS "$MNT"
stat -f -c 'statfs: bsize=%S blocks=%b bfree=%f bavail=%a' "$MNT"
cp "$R/harness/fill.sh" "$R/fill.sh"

write_yarn_site() {  # $1 N, $2 utilization enabled (true/false), $3 utilization percentage
  cat > "$C/yarn-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>yarn.resourcemanager.hostname</name><value>localhost</value></property>
  <property><name>yarn.nodemanager.local-dirs</name><value>$MNT/local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$MNT/logs</value></property>
  <property><name>yarn.nodemanager.disk-health-checker.interval-ms</name><value>5000</value></property>
  <property><name>yarn.nodemanager.disk-health-checker.disk-utilization-threshold.enabled</name><value>$2</value></property>
  <property><name>yarn.nodemanager.disk-health-checker.max-disk-utilization-per-disk-percentage</name><value>$3</value></property>
  <property><name>yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb</name><value>$1</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>4096</value></property>
  <property><name>yarn.nodemanager.resource.cpu-vcores</name><value>8</value></property>
  <property><name>yarn.scheduler.minimum-allocation-mb</name><value>256</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
  <property><name>yarn.nodemanager.delete.debug-delay-sec</name><value>0</value></property>
  <property><name>yarn.log-aggregation-enable</name><value>false</value></property>
  <property><name>yarn.resourcemanager.am.max-attempts</name><value>1</value></property>
</configuration>
EOT
  log "yarn-site: N=$1 utilization.enabled=$2 percentage=$3"
}

node_state() { curl -s --max-time 3 http://localhost:8088/ws/v1/cluster/nodes | grep -o '"state":"[A-Z_]*"' | head -1 | cut -d'"' -f4; }

run_arm() {  # $1 label, $2 N, $3 util enabled, $4 util pct
  local A=$1 i st t0 now saw=0 rec=0 cpid
  log "===== arm $A ====="
  rm -rf "$MNT/local" "$MNT/logs"; mkdir -p "$MNT/local" "$MNT/logs"; sync
  write_yarn_site "$2" "$3" "$4"; cp "$C/yarn-site.xml" "$L/yarn-site-$A.xml"
  mkdir -p "$D/old"; mv "$D"/*.log "$D"/*.out* "$D/old/" 2>/dev/null
  yarn --daemon start resourcemanager; yarn --daemon start nodemanager
  for i in $(seq 1 60); do st=$(node_state); [ "$st" = RUNNING ] && break; sleep 2; done
  log "$A: node state $st after ~$((i*2)) s"
  [ "$st" = RUNNING ] || { log "FAIL: node not RUNNING (K0)"; stop_daemons; return 1; }
  ( while :; do echo "$(date +%s.%3N),$(stat -f -c '%a,%S,%b,%f' "$MNT")"; sleep 0.5; done ) > "$L/df-$A.csv" & SAMPLERS="$SAMPLERS $!"
  ( while :; do echo "$(date +%s.%3N),$(curl -s --max-time 2 http://localhost:8088/ws/v1/cluster/nodes | grep -o '"state":"[A-Z_]*"\|"healthReport":"[^"]*"' | head -2 | tr '\n' ' ')"; sleep 1; done ) > "$L/node-$A.csv" & SAMPLERS="$SAMPLERS $!"
  sleep 3
  echo "arm=$A N=$2 util=$3 pct=$4 start=$(date +%s.%3N) statfs=$(stat -f -c '%a,%S,%b,%f' "$MNT")" > "$L/meta-$A.txt"
  log "$A: start distributed shell; $(cat "$L/meta-$A.txt")"
  yarn jar "$DSJAR" -jar "$DSJAR" -num_containers 1 -container_memory 256 -master_memory 512 -timeout 600000 \
    -shell_script "$R/fill.sh" > "$L/ds-$A.log" 2>&1 & cpid=$!
  t0=$(date +%s)
  while :; do
    now=$(date +%s); kill -0 $cpid 2>/dev/null || { log "$A: DS client exited"; break; }
    st=$(node_state)
    [ "$st" = UNHEALTHY ] && [ $saw = 0 ] && { saw=1; log "$A: node UNHEALTHY"; }
    [ $saw = 1 ] && [ "$st" = RUNNING ] && [ $rec = 0 ] && { rec=$now; log "$A: node RUNNING again"; }
    [ $rec != 0 ] && [ $((now - rec)) -ge 15 ] && { log "$A: recovered for 15 s; ending arm"; break; }
    [ $((now - t0)) -ge 300 ] && { log "$A: 300 s window over"; break; }
    sleep 2
  done
  curl -s --max-time 5 http://localhost:8088/ws/v1/cluster/apps > "$L/apps-$A.json"
  for a in $(curl -s --max-time 5 'http://localhost:8088/ws/v1/cluster/apps?states=NEW,NEW_SAVING,SUBMITTED,ACCEPTED,RUNNING' | grep -o 'application_[0-9]*_[0-9]*' | sort -u); do
    log "$A: kill still-running $a"; yarn application -kill "$a" > /dev/null 2>&1; done
  for i in $(seq 1 30); do kill -0 $cpid 2>/dev/null || break; sleep 2; done
  kill -0 $cpid 2>/dev/null && { log "$A: DS client still alive; kill"; kill $cpid; }
  wait $cpid 2>/dev/null; log "$A: DS client rc=$?"
  sleep 10
  curl -s --max-time 5 http://localhost:8088/ws/v1/cluster/apps > "$L/apps-$A-end.json"
  log "$A: apps: $(grep -o '"id":"application_[0-9_]*"\|"state":"[A-Z]*"\|"finalStatus":"[A-Z]*"\|"runningContainers":-\?[0-9]*' "$L/apps-$A-end.json" | tr '\n' ' ')"
  log "$A: node state at end $(node_state)"
  stop_samplers
  mkdir -p "$L/containerlogs-$A"; cp -r "$MNT/logs/." "$L/containerlogs-$A/" 2>/dev/null
  stop_daemons
  cp "$D"/hadoop-"$ME"-nodemanager-*.log "$L/nm-$A.log" 2>/dev/null; cp "$D"/hadoop-"$ME"-resourcemanager-*.log "$L/rm-$A.log" 2>/dev/null
  log "$A: min statfs avail (MiB): $(awk -F, '{v=int($2*$3/1048576); if(m==""||v<m)m=v} END{print m}' "$L/df-$A.csv"); samples $(wc -l < "$L/df-$A.csv")"
  grep -h 'free space below limit\|used space above threshold\|Disk(s) failed\|Most of the disks failed\|Disk(s) turned good' "$L/nm-$A.log" | head -8 | cut -c1-260
  grep -h 'reported UNHEALTHY\|Node Transitioned from\|lost\* node' "$L/rm-$A.log" | head -6 | cut -c1-260
  grep -rh 'dd failed\|No space left\|loop finished' "$L/containerlogs-$A" | head -4
}

run_arm N0 0 false 90
run_arm N512 512 false 90
run_arm N1024 1024 false 90
run_arm PC 0 true 50
stat -f -c 'statfs end: bsize=%S blocks=%b bfree=%f bavail=%a' "$MNT"
python3 -I "$R/harness/cluster-eval.py" "$L" | tee "$L/cluster-eval.txt"
log "cluster-run end"
