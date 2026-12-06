#!/usr/bin/env bash
# Stage-4 cluster tier (B3 + A5-A8 of 2026-12-06) for order 65 on pc82: standalone ZooKeeper (bundled jar) + HDFS
# (NN + DN) + YARN (RM with ZKRMStateStore + NM), pseudo-distributed, started with --daemon (no SSH to localhost).
# A9 (runbook defect 1, 2026-12-06): S of an accepted app = the data length of its znode's create transaction in the
# ZooKeeper transaction log (harness/TxnSizes.java), not a dataVersion-0 stat (the launch-time update can come first).
# Arms (A6): L=131072: K1 P=0, K2 P=64000, K3 P=256000, K4 calibration C, K5 E (S = L), K6 F (S = L+1);
#            L=524288: K7 P=0, K8 P=256000, K9 P=448000, K10 P=768000; L=1048576: K11 P=768000; K12 RM restart (info).
set -uo pipefail
R=/mydata/jingsong-s4/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit-run1
BASE=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
H=$R/hadoop; C=$R/conf; L=$R/logs/cluster; D=$R/logs/daemons; DATA=$R/data; PADS=$R/pads
ZKPORT=2181
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$D HADOOP_PID_DIR=$R/pids HADOOP_HEAPSIZE_MAX=1g
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
EX=$H/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar
ME=$(id -un)
APPROOT=/rmstore/ZKRMStateRoot/RMAppRoot
mkdir -p "$L" "$D" "$R/pids" "$R/tmp" "$DATA" "$PADS"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }

zk_pid() { cat "$R/pids/zk.pid" 2>/dev/null; }
fourlw() {  # $1 command -> server reply on stdout
  python3 -I -c 'import socket,sys
s=socket.create_connection(("127.0.0.1",int(sys.argv[2])),5); s.sendall(sys.argv[1].encode()); b=b""
while True:
  d=s.recv(65536)
  if not d: break
  b+=d
print(b.decode())' "$1" "$ZKPORT"
}
mntr_val() { fourlw mntr | awk -v k="$1" '$1==k{print $2}'; }
zxid() { fourlw srvr | awk '/^Zxid:/{print $2}'; }
logbytes() { local s=0 f; for f in "$DATA"/zk/version-2/log.*; do [ -f "$f" ] && s=$((s + $(stat -c %s "$f"))); done; echo $s; }
zkstat() {  # $1 path -> "dataLength dataVersion" or "absent"
  local out
  out=$(java -cp "$CP" org.apache.zookeeper.ZooKeeperMain -server localhost:$ZKPORT stat "$1" 2>&1)
  if echo "$out" | grep -q '^dataLength = '; then
    echo "$(echo "$out" | awk '/^dataLength = /{print $3}') $(echo "$out" | awk '/^dataVersion = /{print $3}')"
  else echo "absent"; fi
}
quiet() {  # wait until the ZK zxid is unchanged over 5 s (max 90 s)
  local a b i
  for i in $(seq 1 18); do a=$(zxid); sleep 5; b=$(zxid); [ "$a" = "$b" ] && return 0; done
  log "WARN: zxid still moving after 90 s ($a -> $b)"
}
readings() {  # $1 label -> one CSV row in readings.csv; histogram saved
  local lab=$1 h="$L/$1.histo.txt"
  jmap -histo:live "$(zk_pid)" > "$h" 2>&1
  local bb tot
  bb=$(awk '$4=="[B"{print $3}' "$h"); tot=$(awk '/^Total/{print $3}' "$h")
  head -15 "$h" > "$L/$1.histo-top.txt"; rm -f "$h"
  echo "$lab,$(date '+%T'),$(mntr_val zk_approximate_data_size),$(mntr_val zk_znode_count),$(zxid),$(logbytes),$bb,$tot" | tee -a "$L/readings.csv"
}
txnsizes() { java -cp "$CP:$R/harness/classes" TxnSizes "$DATA/zk/version-2" 2>/dev/null; }
rm_log() { ls "$D"/hadoop-"$ME"-resourcemanager-*.log 2>/dev/null | head -1; }

write_yarn_site() {  # $1 = L
  cat > "$C/yarn-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>yarn.resourcemanager.recovery.enabled</name><value>true</value></property>
  <property><name>yarn.resourcemanager.store.class</name><value>org.apache.hadoop.yarn.server.resourcemanager.recovery.ZKRMStateStore</value></property>
  <property><name>yarn.resourcemanager.zk-max-znode-size.bytes</name><value>$1</value></property>
  <property><name>yarn.nodemanager.aux-services</name><value>mapreduce_shuffle</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>8192</value></property>
  <property><name>yarn.nodemanager.local-dirs</name><value>$DATA/nm-local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$DATA/nm-logs</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
  <property><name>yarn.nodemanager.recovery.dir</name><value>$DATA/nm-recovery</value></property>
</configuration>
EOT
  log "yarn-site: zk-max-znode-size.bytes=$1"
}

start_rm() {  # waits for active + ZK store + 1 RUNNING NM + REST conf value = $1
  local want=$1 i n0 n v
  n0=$(grep -c 'Transitioned to active state' "$(rm_log)" 2>/dev/null); n0=${n0:-0}
  yarn --daemon start resourcemanager
  for i in $(seq 1 60); do n=$(grep -c 'Transitioned to active state' "$(rm_log)" 2>/dev/null); [ "${n:-0}" -gt "$n0" ] && break; sleep 2; done
  log "RM active after ~$((i*2)) s (count ${n:-0}); store lines: $(grep -h 'Using RMStateStore\|ZKRMStateStore' "$(rm_log)" | grep -c .)"
  for i in $(seq 1 60); do n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && break; sleep 2; done
  log "NM RUNNING: $n (waited ~$((i*2)) s)"
  v=$(curl -s http://localhost:8088/conf | grep -o 'zk-max-znode-size.bytes</name><value>[0-9]*' | grep -o '[0-9]*$')
  log "RM /conf zk-max-znode-size.bytes = $v"
  [ "$v" = "$want" ] && [ "$n" -ge 1 ] || { log "FAIL: RM not ready with L=$want"; exit 5; }
}
stop_rm() {
  yarn --daemon stop resourcemanager
  local i; for i in $(seq 1 30); do jps | grep -q ' ResourceManager$' || break; sleep 2; done
  log "RM stopped; jps: $(jps | awk '{print $2}' | sort | tr '\n' ' ')"
}

stop_all() {
  log "stopping all daemons"
  for a in $(yarn application -list 2>/dev/null | grep -o 'application_[0-9]*_[0-9]*'); do yarn application -kill "$a"; done
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  [ -n "$(zk_pid)" ] && kill "$(zk_pid)" 2>/dev/null
  sleep 5
  ps -u "$ME" -o pid=,args= | awk '/java/ && /zknodeLimit-run1/ && !/awk/' > "$L/leftover-after-stop.txt"
  if [ -s "$L/leftover-after-stop.txt" ]; then
    log "leftovers, kill -9:"; cut -c1-200 "$L/leftover-after-stop.txt"; awk '{print $1}' "$L/leftover-after-stop.txt" | xargs -r kill -9; sleep 2
  fi
  log "java processes with the run folder in their args now: $(ps -u "$ME" -o args= | grep -c '[z]knodeLimit-run1')"
}

padfile() {  # $1 label, $2 comma-separated value lengths ("" = none) -> path of the -conf file
  python3 -I - "$PADS/$1.xml" "$H" "$2" <<'PY'
import sys
p, h, spec = sys.argv[1], sys.argv[2], sys.argv[3]
lens = [int(x) for x in spec.split(',') if x]
v = ','.join(['HADOOP_MAPRED_HOME=%s' % h] + ['PAD%d=%s' % (i, 'a' * n) for i, n in enumerate(lens)])
open(p, 'w').write('<?xml version="1.0"?>\n<configuration><property><name>yarn.app.mapreduce.am.env</name><value>%s</value></property></configuration>\n' % v)
PY
  echo "$PADS/$1.xml"
}

# arm <label> <L> <spec> -> appends a row to arms.csv; sets ARM_S (observed S) and ARM_OUT (accepted/rejected/other)
arm() {
  local lab=$1 lim=$2 spec=$3 P k pf cl app="" i st1="" st2="" rc state fs sdbg diagkey t0
  P=$(python3 -I -c 'import sys;print(sum(int(x) for x in sys.argv[1].split(",") if x))' "$spec")
  k=$(python3 -I -c 'import sys;print(len([x for x in sys.argv[1].split(",") if x]))' "$spec")
  pf=$(padfile "$lab" "$spec"); cl="$L/$lab.client.log"
  log "== arm $lab: L=$lim P=$P k=$k spec=[$spec] pad-file $(stat -c %s "$pf") B"
  quiet; readings "$lab.R0"
  t0=$(date +%s)
  hadoop jar "$EX" pi -conf "$pf" 1 10 > "$cl" 2>&1 &
  local cpid=$!
  for i in $(seq 1 240); do
    app=$(grep -o 'application_[0-9]*_[0-9]*' "$cl" | head -1)
    [ -z "$app" ] && app=$(grep -o 'job_[0-9]*_[0-9]*' "$cl" | head -1 | sed 's/^job_/application_/')
    [ -n "$app" ] && break; kill -0 $cpid 2>/dev/null || break; sleep 0.5
  done
  # first stat as soon as the RM has had the submission (creation size, dataVersion 0)
  for i in $(seq 1 20); do
    st1=$(zkstat "$APPROOT/$app"); [ "$st1" != "absent" ] && break
    grep -q 'Failed to run job\|exceeds the maximum' "$cl" && break
    kill -0 $cpid 2>/dev/null || { st1=$(zkstat "$APPROOT/$app"); break; }
    sleep 1
  done
  log "$lab: app $app, first stat [$st1] at +$(( $(date +%s) - t0 )) s"
  wait $cpid; rc=$?
  log "$lab: client rc=$rc after $(( $(date +%s) - t0 )) s; $(grep -h 'Job .* completed successfully\|Failed to run job\|Estimated value' "$cl" | cut -c1-300 | tr '\n' '|')"
  yarn application -status "$app" > "$L/$lab.status.txt" 2>&1
  state=$(awk -F' : ' '/^\t*State :/{print $2; exit}' "$L/$lab.status.txt" | tr -d ' \t')
  fs=$(awk -F' : ' '/Final-State :/{print $2; exit}' "$L/$lab.status.txt" | tr -d ' \t')
  if [ "$rc" = 0 ]; then
    for i in $(seq 1 20); do st2=$(zkstat "$APPROOT/$app"); [ "${st2#* }" != "0" ] && [ "$st2" != "absent" ] && break; sleep 3; done
  else
    st2=$(zkstat "$APPROOT/$app")
  fi
  quiet; readings "$lab.R1"
  sdbg=$(grep -h "Application state data size for $app is" "$(rm_log)" | tail -1 | awk '{print $NF}')
  diagkey=$(grep -c 'exceeds the maximum allowed size for application data. See yarn.resourcemanager.zk-max-znode-size.bytes' "$L/$lab.status.txt" "$cl" | awk -F: '{s+=$2} END{print s+0}')
  grep -h "$app" "$(rm_log)" | grep -E 'StoreLimitException|exceeds the maximum|Storing info for app|Application state data size|State change from|APP_SAVE_FAILED' | cut -c1-400 > "$L/$lab.rm-excerpt.txt"
  local tx slog supd ntx
  txnsizes > "$L/$lab.txn-sizes.csv"
  tx=$(grep -F ",$APPROOT/$app," "$L/$lab.txn-sizes.csv")
  ntx=$(echo -n "$tx" | grep -c .)
  slog=$(echo "$tx" | awk -F, '$3==1 || $3==15 {print $6; exit}')
  supd=$(echo "$tx" | awk -F, '$3==5 {printf "%s%s", s, $6; s=";"}')
  echo "$tx" | sed '/^$/d' > "$L/$lab.txn-app.csv"
  echo "$lab,$lim,$P,$k,$app,$rc,$state,$fs,${st1% *},${st1#* },${st2% *},${st2#* },${sdbg:-},$diagkey,${slog:-},${supd:-},$ntx" | tee -a "$L/arms.csv"
  if [ -n "$slog" ]; then ARM_S=$slog; ARM_OUT=accepted
  elif [ -n "$sdbg" ]; then ARM_S=$sdbg; ARM_OUT=rejected
  else ARM_S=""; ARM_OUT=other; fi
  log "$lab: S=$ARM_S outcome=$ARM_OUT final=[$st2]"
}

trap stop_all EXIT
log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"
for p in $ZKPORT 9000 9870 9864 9866 9867 9868 8088 8030 8031 8032 8033 8040 8042 13562; do
  ss -ltn | awk '{print $4}' | grep -q ":$p\$" && { log "FAIL: port $p busy"; exit 2; }
done
[ -d "$H" ] || cp -a "$BASE" "$H"
rm -rf "$C"; cp -r "$H/etc/hadoop" "$C"
cat > "$C/core-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property>
  <property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
  <property><name>hadoop.zk.address</name><value>localhost:$ZKPORT</value></property>
</configuration>
EOT
cat > "$C/hdfs-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>dfs.replication</name><value>1</value></property>
  <property><name>dfs.namenode.name.dir</name><value>$DATA/nn</value></property>
  <property><name>dfs.datanode.data.dir</name><value>$DATA/dn</value></property>
</configuration>
EOT
cat > "$C/mapred-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>mapreduce.framework.name</name><value>yarn</value></property>
  <property><name>yarn.app.mapreduce.am.resource.memory-mb</name><value>1024</value></property>
  <property><name>mapreduce.map.memory.mb</name><value>512</value></property>
  <property><name>mapreduce.reduce.memory.mb</name><value>512</value></property>
  <property><name>yarn.app.mapreduce.am.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.map.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
  <property><name>mapreduce.reduce.env</name><value>HADOOP_MAPRED_HOME=$H</value></property>
</configuration>
EOT
echo 'log4j.logger.org.apache.hadoop.yarn.server.resourcemanager.recovery.ZKRMStateStore=DEBUG' >> "$C/log4j.properties"
write_yarn_site 131072
cp -r "$C" "$L/conf-used"
CP=$(hadoop classpath)
mkdir -p "$R/harness/classes" && javac -d "$R/harness/classes" -cp "$CP" "$R/harness/TxnSizes.java" && log "TxnSizes compiled"
ls "$H"/share/hadoop/common/lib/ | grep -E '^zookeeper|^curator' | tr '\n' ' '; echo

# ---- B3e step 1 (A6): ZooKeeper ----
mkdir -p "$DATA/zk"
java -Dzookeeper.admin.enableServer=false -Dzookeeper.4lw.commands.whitelist=mntr,srvr,ruok,stat \
  -Dzookeeper.preAllocSize=1 -Xmx512m -XX:+UseSerialGC -cp "$CP" \
  org.apache.zookeeper.server.ZooKeeperServerMain $ZKPORT "$DATA/zk" > "$D/zk.out" 2>&1 &
echo $! > "$R/pids/zk.pid"
for i in $(seq 1 30); do [ "$(fourlw ruok 2>/dev/null)" = "imok" ] && break; sleep 1; done
log "ZooKeeper pid $(zk_pid): ruok=$(fourlw ruok 2>/dev/null); $(fourlw srvr | head -1); flags: $(jcmd "$(zk_pid)" VM.flags | tail -1 | grep -o 'MaxHeapSize=[0-9]*\|UseSerialGC' | tr '\n' ' ')"
[ "$(fourlw ruok)" = "imok" ] || { log "FAIL: ZooKeeper not up"; exit 3; }
log "instrument check: mntr approx=$(mntr_val zk_approximate_data_size) znodes=$(mntr_val zk_znode_count) zxid=$(zxid) logbytes=$(logbytes) zkstat(/)=[$(zkstat /)]"

# ---- B3e step 2: HDFS ----
hdfs namenode -format -nonInteractive > "$L/format.log" 2>&1; log "format rc=$?"
hdfs --daemon start namenode; hdfs --daemon start datanode
timeout 300 hdfs dfsadmin -safemode wait
hdfs dfs -mkdir -p /user/$ME /tmp; hdfs dfs -chmod 1777 /tmp

# ---- B3e step 3: YARN with L = 131072 ----
yarn --daemon start nodemanager
start_rm 131072
jps | tee "$L/jps-start.txt"
[ "$(grep -cE ' (NameNode|DataNode|ResourceManager|NodeManager)$' "$L/jps-start.txt")" -ge 4 ] || { log "FAIL: daemons not up"; exit 3; }
log "RM store: $(grep -h 'ZKRMStateStore\|zk-max\|Initializing RMStateStore\|Using RMStateStore' "$(rm_log)" | head -3 | cut -c1-200 | tr '\n' '|')"
log "znodes under $APPROOT at start: $(java -cp "$CP" org.apache.zookeeper.ZooKeeperMain -server localhost:$ZKPORT ls $APPROOT 2>&1 | tail -1)"

# ---- B3e step 4 (A6): L = 131072 ----
arm K1 131072 ""; S0a=$ARM_S
arm K2 131072 "64000"; S2=$ARM_S
arm K3 131072 "64000,64000,64000,64000"
if [ -n "$S2" ]; then
  xC=$((131072 - 2048 - S2 - 14)); arm K4 131072 "64000,$xC"; SC=$ARM_S
  xE=$((xC + 131072 - ${SC:-0})); arm K5 131072 "64000,$xE"; SE=$ARM_S
  if [ "$SE" != "131072" ] && [ -n "$SE" ]; then
    log "K5 missed S = L (S=$SE): one retry (A6)"; xE=$((xE + 131072 - SE)); arm K5r 131072 "64000,$xE"; SE=$ARM_S
  fi
  xF=$((xE + 131073 - ${SE:-131072})); arm K6 131072 "64000,$xF"
else
  log "K2 gave no S: K4-K6 cannot be calibrated"
fi

# ---- B3e step 5: L = 524288 ----
stop_rm; write_yarn_site 524288; start_rm 524288
arm K7 524288 ""
arm K8 524288 "64000,64000,64000,64000"
arm K9 524288 "64000,64000,64000,64000,64000,64000,64000"
arm K10 524288 "64000,64000,64000,64000,64000,64000,64000,64000,64000,64000,64000,64000"

# ---- B3e step 6: L = 1048576 (default) ----
stop_rm; write_yarn_site 1048576; start_rm 1048576
arm K11 1048576 "64000,64000,64000,64000,64000,64000,64000,64000,64000,64000,64000,64000"

# ---- K12 (informational): RM restart; which apps are recovered ----
stop_rm; start_rm 1048576
yarn application -list -appStates ALL > "$L/K12-apps-after-restart.txt" 2>&1
log "K12: apps listed after restart: $(grep -c '^application_' "$L/K12-apps-after-restart.txt"); znodes: $(java -cp "$CP" org.apache.zookeeper.ZooKeeperMain -server localhost:$ZKPORT ls $APPROOT 2>&1 | tail -1)"

log "ZK 'Len error' lines: $(grep -c 'Len error' "$D/zk.out"); RM StoreLimitException lines: $(grep -c 'StoreLimitException' "$(rm_log)"); RM 'Transitioned to standby' lines: $(grep -c 'Transitioned to standby' "$(rm_log)")"
grep -h 'exceeds the maximum\|Application state data size' "$(rm_log)" | cut -c1-300 > "$L/rm-limit-lines.txt"
log "cluster-run end (stop_all follows)"
