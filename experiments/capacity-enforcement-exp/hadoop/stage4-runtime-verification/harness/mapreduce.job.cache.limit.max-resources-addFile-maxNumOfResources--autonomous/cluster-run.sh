#!/usr/bin/env bash
# Stage-4 cluster tier (B3 + A5-A8 of 2026-12-03) for order 50 on pc72: pseudo-distributed HDFS + YARN from a distribution copy.
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources-run1
BASE=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
H=$R/hadoop
C=$R/conf
L=$R/logs/cluster
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$R/logs/daemons HADOOP_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
TJ=$H/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar
ME=$(id -un)
UC=$R/nm-local/usercache/$ME
STG=/tmp/hadoop-yarn/staging/$ME/.staging
mkdir -p "$L" "$R/logs/daemons" "$R/pids" "$R/in"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }

stop_all() {
  log "stopping daemons"
  touch "$R/sampler.stop"
  for a in $(yarn application -list 2>/dev/null | grep -o 'application_[0-9]*_[0-9]*'); do yarn application -kill "$a"; done
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 5
  ps -u "$ME" -o pid=,args= | awk '/java/ && /maxNumOfResources-run1/ && !/awk/' > "$L/leftover-after-stop.txt"
  if [ -s "$L/leftover-after-stop.txt" ]; then
    log "kill -9 leftovers:"; cat "$L/leftover-after-stop.txt"; awk '{print $1}' "$L/leftover-after-stop.txt" | xargs -r kill -9; sleep 2
  fi
  ps -u "$ME" -o pid=,args= | awk '/java/ && /maxNumOfResources-run1/ && !/awk/' > "$L/leftover-final.txt"
  log "leftover java processes with the run folder in their args: $(wc -l < "$L/leftover-final.txt")"
}
trap stop_all EXIT

log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"
ulimit -n 65536 2>/dev/null || ulimit -n "$(ulimit -Hn)"; log "ulimit -n = $(ulimit -n)"
log "ports in use (should be empty):"
ss -ltn | awk '{print $4}' | grep -E ':(9000|9870|9864|9866|9867|9868|8030|8031|8032|8033|8088|8040|8042|13562|10020|19888)$'
[ -d "$H" ] || cp -a "$BASE" "$H"
"$H/bin/hadoop" version | head -1
log "tests jar: $(stat -c '%s %n' "$TJ")"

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
  <property><name>yarn.nodemanager.localizer.cache.cleanup.interval-ms</name><value>3600000</value></property>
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
hdfs dfs -mkdir -p "/user/$ME"

sample1() {  # one line: t stagingB dnB filecacheB appcacheB
  local st dn fc ac
  st=$(hdfs dfs -du -s "$STG" 2>/dev/null | awk '{print $1}')
  dn=$(du -sb "$R/dn" 2>/dev/null | awk '{print $1}')
  fc=$(du -sb "$UC/filecache" 2>/dev/null | awk '{print $1}')
  ac=$(du -sb "$UC/appcache" 2>/dev/null | awk '{print $1}')
  echo "$(date +%s.%N) ${st:-0} ${dn:-0} ${fc:-0} ${ac:-0}"
}
sampler() {  # $1 out file
  local end=$(( $(date +%s) + 900 ))
  while [ ! -e "$R/sampler.stop" ] && [ "$(date +%s)" -lt "$end" ]; do
    sample1 >> "$1"; sleep 1
  done
}

runjob() {  # $1 label  $2 K  $3 S  $4 cap (0 = unset)
  local lab=$1 K=$2 S=$3 cap=$4 app rc spid
  local extra=(); [ "$cap" -gt 0 ] && extra=(-Dmapreduce.job.cache.limit.max-resources-mb="$cap")
  # A6: clean between arms, wait for staging blocks to go
  [ "$(yarn application -list -appStates RUNNING 2>/dev/null | grep -c application_)" -eq 0 ] || log "WARN: an application is RUNNING before $lab"
  rm -rf "$UC/filecache/"* "$UC/appcache/"*
  for i in $(seq 1 60); do [ "$(du -sb "$R/dn" | awk '{print $1}')" -lt 67108864 ] && break; sleep 1; done
  rm -f "$R/sampler.stop"
  echo "t stagingB dnB filecacheB appcacheB" > "$L/$lab.samples.txt"
  echo "BASE $(sample1)" > "$L/$lab.baseline.txt"
  sampler "$L/$lab.samples.txt" &
  spid=$!
  log "job $lab: yarn jar tests.jar sleep -Dmapreduce.job.cache.limit.max-resources=$K ${extra[*]} -files f1,f2,f3 (S=$S MiB) -m 1 -r 0 -mt 90000"
  timeout 600 yarn jar "$TJ" sleep -Dmapreduce.job.cache.limit.max-resources="$K" "${extra[@]}" \
    -files "$R/in/f1,$R/in/f2,$R/in/f3" -m 1 -r 0 -mt 90000 > "$L/$lab.client.log" 2>&1
  rc=$?
  log "$lab client rc=$rc"
  app=$(grep -o 'Submitted application application_[0-9]*_[0-9]*' "$L/$lab.client.log" | awk '{print $3}' | head -1)
  { echo "# filecache"; find "$UC/filecache" -type f -printf '%P %s\n' 2>/dev/null | sort
    echo "# appcache"; find "$UC/appcache" -type f -printf '%P %s\n' 2>/dev/null | sort; } > "$L/$lab.postrun-listing.txt"
  sleep 2; touch "$R/sampler.stop"; wait "$spid"
  [ -n "$app" ] && yarn application -status "$app" > "$L/$lab.app-status.txt" 2>&1
  python3 -I - "$lab" "$K" "$S" "$cap" "$rc" "${app:--}" "$L" <<'PY' | tee -a "$L/clchk.csv"
import sys
lab, K, S, cap, rc, app, L = sys.argv[1:]
b = open(f"{L}/{lab}.baseline.txt").read().split()[1:]
b = [int(x) for x in b[1:]]
rows = [l.split() for l in open(f"{L}/{lab}.samples.txt").read().splitlines()[1:] if len(l.split()) == 5]
mx = [max(int(r[i]) for r in rows) if rows else 0 for i in range(1, 5)]
cl = open(f"{L}/{lab}.client.log", errors="replace").read()
msg = "count" if "maximum number of submitted resources" in cl else ("size" if "maximum size of submitted resources" in cl else "-")
print(f"CLCHK,{lab},K={K},S={S},cap={cap},rc={rc},app={app},submitted={'Submitted application' in cl},"
      f"success={'completed successfully' in cl},limitMsg={msg},samples={len(rows)},"
      f"stagingMax={mx[0]},stagingBase={b[0]},dnDelta={mx[1]-b[1]},localDelta={max(int(r[3])+int(r[4]) for r in rows)-(b[2]+b[3]) if rows else 0},"
      f"fcMax={mx[2]},acMax={mx[3]},base={b}")
PY
  grep -h 'exceeded the maximum' "$L/$lab.client.log" | head -2
  sleep 3
  if [ -n "$app" ]; then mkdir -p "$L/$lab.containers"; for d in "$R/nm-logs/$app"/*; do [ -d "$d" ] && mkdir -p "$L/$lab.containers/$(basename "$d")" && cp "$d"/syslog "$d"/stderr "$L/$lab.containers/$(basename "$d")/" 2>/dev/null; done; fi
  log "free on /mydata: $(df -h /mydata | tail -1)"
}

mkin() { rm -f "$R/in/"f*; for i in 1 2 3; do head -c "${1}M" /dev/urandom > "$R/in/f$i"; done; ls -l "$R/in" | tee -a "$L/inputs.txt"; }

mkin 1;   runjob S1-K0 0 1 0;   runjob S1-K4 4 1 0;   runjob S1-K3 3 1 0
mkin 64;  runjob S64-K0 0 64 0; runjob S64-K4 4 64 0; runjob S64-cap200 0 64 200
mkin 512; runjob S512-K0 0 512 0; runjob S512-K4 4 512 0; runjob S512-K8 8 512 0; runjob S512-cap200 0 512 200
rm -f "$R/in/"f*
log "all jobs done"
yarn application -list -appStates ALL > "$L/apps-all.txt" 2>&1
jps > "$L/jps-before-stop.txt" 2>&1
