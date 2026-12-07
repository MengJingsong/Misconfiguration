#!/usr/bin/env bash
# Stage-4 cluster tier (B3 + A5-A8 of 2026-12-05) for order 60 on pc75: ZooKeeper + HDFS + one federated RM (SC1)
# + one NodeManager whose AMRMProxy runs FederationInterceptor. Arms: knob 100 (default), 1000, 100000, control
# (AMRMProxy off, knob 100000). Usage: cluster-run.sh [--jhat-check-only]
# A10 (runbook defect 2, 2026-12-05): a Router (FederationClientInterceptor) and a client conf $CC (RM address = Router 8050,
# scheduler address = AMRMProxy 8049, or the RM's 8030 for the AMRMProxy-off control); the job is submitted with $CC.
set -uo pipefail
R=/mydata/jingsong-s4/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount-run1
BASE=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
H=$R/hadoop; C=$R/conf; CC=$R/conf-client; L=$R/logs/cluster; D=$R/logs/daemons; DATA=$R/data
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$D HADOOP_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
JC=$H/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar
ME=$(id -un)
ZKPORT=2181
mkdir -p "$L" "$D" "$R/pids" "$DATA"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
ulimit -n 65536 && log "ulimit -n $(ulimit -n)"

# ---------- jhat (instrument for the exact relaxableG size) ----------
JHPORT=7401
jhat_oql() {  # $1 dump, $2 out prefix, $3 query ; prints result cells
  local dump=$1 out=$2 q=$3 i
  jhat -J-Xmx6g -port $JHPORT "$dump" > "$out.jhat.log" 2>&1 &
  local jp=$!
  for i in $(seq 1 120); do grep -q 'Server is ready' "$out.jhat.log" && break; sleep 5; done
  curl -s --noproxy '*' --get --data-urlencode "query=$q" "http://localhost:$JHPORT/oql/" > "$out.oql.html"
  kill $jp; wait $jp 2>/dev/null
  # result cells: lines between <table> rows; keep text only
  sed -e 's/<[^>]*>/\n/g' "$out.oql.html" | tr -d ' \t\r' | grep -E '^[0-9-]+(,[0-9-]+)*$' > "$out.oql.txt"
  cat "$out.oql.txt"
}
jhat_check() {
  log "jhat known-answer check (expected 77,123)"
  mkdir -p "$DATA/jhatcheck"
  javac -d "$DATA/jhatcheck" "$R/harness/JhatCheck.java" || { log "FAIL javac JhatCheck"; return 1; }
  java -cp "$DATA/jhatcheck" jhatcheck.JhatCheck 600 > "$L/jhatcheck.out" 2>&1 &
  local p=$! i
  for i in $(seq 1 30); do grep -q ready "$L/jhatcheck.out" && break; sleep 1; done
  jcmd $p GC.heap_dump "$DATA/jhatcheck.hprof" > /dev/null
  kill $p; wait $p 2>/dev/null
  local res; res=$(jhat_oql "$DATA/jhatcheck.hprof" "$L/jhatcheck" "select x.maxEntryCount + ',' + x.relaxableG.size from jhatcheck.JhatCheck x")
  rm -f "$DATA/jhatcheck.hprof"
  log "jhat known-answer result: [$res] -> $([ "$res" = "77,123" ] && echo PASS || echo FAIL)"
  [ "$res" = "77,123" ]
}
if [ "${1:-}" = "--jhat-check-only" ]; then jhat_check; exit $?; fi

# ---------- daemons ----------
nm_pid() { jps | awk '$2=="NodeManager"{print $1}'; }
zk_pid() { cat "$R/pids/zk.pid" 2>/dev/null; }
stop_nm() {
  [ -z "$(nm_pid)" ] && return 0
  yarn --daemon stop nodemanager
  local i; for i in $(seq 1 30); do [ -z "$(nm_pid)" ] && break; sleep 2; done
  [ -n "$(nm_pid)" ] && { log "NM still up after 60 s; kill -9"; kill -9 $(nm_pid); sleep 2; }
  log "NM stopped"
}
stop_all() {
  log "stopping all daemons"
  for a in $(yarn application -list 2>/dev/null | grep -o 'application_[0-9]*_[0-9]*'); do yarn application -kill "$a"; done
  stop_nm
  yarn --daemon stop router
  yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  [ -n "$(zk_pid)" ] && kill "$(zk_pid)"
  sleep 5
  ps -u "$ME" -o pid=,args= | awk '/java/ && /maxEntryCount-run1/ && !/awk/' > "$L/leftover-after-stop.txt"
  if [ -s "$L/leftover-after-stop.txt" ]; then
    log "leftovers, kill -9:"; cut -c1-200 "$L/leftover-after-stop.txt"; awk '{print $1}' "$L/leftover-after-stop.txt" | xargs -r kill -9; sleep 2
  fi
  log "java processes with the run folder in their args now: $(ps -u "$ME" -o args= | grep '[j]ava' | grep -c 'maxEntryCount-run1/')"
}

write_conf() {  # $1 knob, $2 amrmproxy enabled (true/false)
  cat > "$C/core-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property>
  <property><name>hadoop.tmp.dir</name><value>$DATA/tmp</value></property>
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
  cat > "$C/yarn-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>yarn.resourcemanager.cluster-id</name><value>SC1</value></property>
  <property><name>yarn.federation.enabled</name><value>true</value></property>
  <property><name>yarn.federation.failover.enabled</name><value>false</value></property>
  <property><name>yarn.federation.non-ha.enabled</name><value>true</value></property>
  <property><name>yarn.federation.state-store.class</name><value>org.apache.hadoop.yarn.server.federation.store.impl.ZookeeperFederationStateStore</value></property>
  <property><name>hadoop.zk.address</name><value>localhost:$ZKPORT</value></property>
  <property><name>yarn.nodemanager.amrmproxy.enabled</name><value>$2</value></property>
  <property><name>yarn.nodemanager.amrmproxy.interceptor-class.pipeline</name><value>org.apache.hadoop.yarn.server.nodemanager.amrmproxy.FederationInterceptor</value></property>
  <property><name>yarn.federation.amrmproxy.allocation.history.max.entry</name><value>$1</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>16384</value></property>
  <property><name>yarn.scheduler.minimum-allocation-mb</name><value>1024</value></property>
  <property><name>yarn.nodemanager.aux-services</name><value>mapreduce_shuffle</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
  <property><name>yarn.nodemanager.local-dirs</name><value>$DATA/nm-local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$DATA/nm-logs</value></property>
  <property><name>yarn.router.clientrm.interceptor-class.pipeline</name><value>org.apache.hadoop.yarn.server.router.clientrm.FederationClientInterceptor</value></property>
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
  <property><name>mapreduce.reduce.memory.mb</name><value>1024</value></property>
  <property><name>yarn.app.mapreduce.am.resource.mb</name><value>1024</value></property>
  <property><name>mapreduce.job.reduce.slowstart.completedmaps</name><value>1.0</value></property>
</configuration>
EOT
  # A10: client conf (Federation.md "Running a Sample Job"): RM address = Router, scheduler address = AMRMProxy
  rm -rf "$CC"; cp -r "$C" "$CC"
  local sched=localhost:8049; [ "$2" = true ] || sched=localhost:8030
  sed -i "s#</configuration>#  <property><name>yarn.resourcemanager.address</name><value>localhost:8050</value></property>\n  <property><name>yarn.resourcemanager.scheduler.address</name><value>$sched</value></property>\n</configuration>#" "$CC/yarn-site.xml"
  log "client conf: $(grep -oE 'resourcemanager\.(scheduler\.)?address</name><value>[^<]*' "$CC/yarn-site.xml" | sed 's#</name><value>#=#' | tr '\n' ' ')"
  log "conf: knob=$(grep -o 'max.entry</name><value>[0-9]*' "$C/yarn-site.xml" | grep -o '[0-9]*$') amrmproxy=$(grep -o 'amrmproxy.enabled</name><value>[a-z]*' "$C/yarn-site.xml" | sed 's/.*>//')"
}

H_COLS="SimpleEntry_n SimpleEntry_b Node_n Node_b Long_n Long_b CAH_n Relayer_n FedInt_n Total_b"
histo() {  # $1 file label ; prints the summary row
  local f="$L/$1.histo.txt"
  jcmd "$(nm_pid)" GC.class_histogram > "$f"
  awk -v lab="$1" '
    $4=="java.util.AbstractMap$SimpleEntry"{se=$2; seb=$3}
    $4=="java.util.LinkedList$Node"{nd=$2; ndb=$3}
    $4=="java.lang.Long"{lg=$2; lgb=$3}
    $4=="org.apache.hadoop.yarn.server.ContainerAllocationHistory"{cah=$2}
    $4=="org.apache.hadoop.yarn.server.AMRMClientRelayer"{rel=$2}
    $4=="org.apache.hadoop.yarn.server.nodemanager.amrmproxy.FederationInterceptor"{fi=$2}
    $1=="Total"{tot=$3}
    END{printf "%s %d %d %d %d %d %d %d %d %d %d\n", lab, se, seb, nd, ndb, lg, lgb, cah, rel, fi, tot}' "$f" | tee -a "$L/histo-summary.txt"
}
reading() {  # $1 label ; two histograms 20 s apart, the second is the reading (A6)
  histo "$1a" > /dev/null; sleep 20; histo "$1b"
}

wait_nm_running() {
  local i n
  for i in $(seq 1 60); do
    n=$(curl -s --noproxy '*' "http://localhost:8088/ws/v1/cluster/nodes" | grep -o '"state":"RUNNING"' | wc -l)
    [ "$n" -ge 1 ] && { log "RM sees $n RUNNING node(s)"; return 0; }
    sleep 5
  done
  log "FAIL: NM not RUNNING at the RM after 300 s"; return 1
}

run_arm() {  # $1 label, $2 knob, $3 amrmproxy
  local lab=$1 knob=$2 amrm=$3 i
  log "===== arm $lab: knob=$knob amrmproxy=$amrm ====="
  stop_nm
  mkdir -p "$D/old-before-$lab"; mv "$D"/hadoop-"$ME"-nodemanager-* "$D/old-before-$lab/" 2>/dev/null
  write_conf "$knob" "$amrm"
  cp "$C/yarn-site.xml" "$L/$lab.yarn-site.xml"; cp "$CC/yarn-site.xml" "$L/$lab.client-yarn-site.xml"
  YARN_NODEMANAGER_OPTS="-Xms1g -Xmx1g -XX:+UseSerialGC" yarn --daemon start nodemanager
  sleep 10
  local NML; NML=$(ls "$D"/hadoop-"$ME"-nodemanager-*.log | head -1)
  wait_nm_running || return 1
  log "NM pid $(nm_pid); flags: $(jcmd "$(nm_pid)" VM.flags | grep -oE 'MaxHeapSize=[0-9]+|InitialHeapSize=[0-9]+|UseSerialGC' | tr '\n' ' ')"
  log "NM log AMRMProxy lines: $(grep -c 'AMRMProxyService listening' "$NML")"
  sleep 60
  log "$lab state store before submit: $(sc_state | tr '\n' ' ')"
  log "$lab h1 (baseline)"; reading "$lab.h1"
  log "$lab submit: yarn jar jobclient-tests sleep -m 2000 -r 1 -mt 1 -rt 900000"
  HADOOP_CONF_DIR=$CC yarn jar "$JC" sleep -m 2000 -r 1 -mt 1 -rt 900000 > "$L/$lab.job.log" 2>&1 &
  local jobpid=$! JOB=""
  for i in $(seq 1 60); do JOB=$(grep -o 'Running job: job_[0-9]*_[0-9]*' "$L/$lab.job.log" | head -1 | awk '{print $3}'); [ -n "$JOB" ] && break; sleep 5; done
  [ -z "$JOB" ] && { log "FAIL: no job id after 300 s"; tail -20 "$L/$lab.job.log"; kill $jobpid; return 1; }
  local APP=application_${JOB#job_} CP=container_${JOB#job_}_
  log "$lab job $JOB app $APP"
  local t0=$SECONDS st mc=""
  while :; do
    st=$(mapred job -status "$JOB" 2>/dev/null)
    mc=$(echo "$st" | awk '/^map\(\) completion:/{print $3}')
    echo "$(date '+%T') map=$mc reduce=$(echo "$st" | awk '/^reduce\(\) completion:/{print $3}') state=$(echo "$st" | awk '/^Job state:/{print $3}')" >> "$L/$lab.progress.txt"
    [ "$mc" = "1.0" ] && break
    echo "$st" | grep -qE 'Job state: (FAILED|KILLED)' && { log "FAIL: job ended early"; break; }
    [ $((SECONDS - t0)) -gt 2400 ] && { log "FAIL: maps not 100% after 40 min"; break; }
    sleep 20
  done
  log "$lab maps completion=$mc after $((SECONDS - t0)) s"; sleep 60
  # R counts at h2 time (A6)
  local RML; RML=$(ls "$D"/hadoop-"$ME"-resourcemanager-*.log | head -1)
  local racq ign nomatch norelax
  racq=$(grep 'Transitioned from ALLOCATED to ACQUIRED' "$RML" | grep -oE "${CP}[0-9]+_[0-9]+" | grep -v '_000001$' | sort -u | wc -l)
  ign=$(grep 'allocation history ignoring' "$NML" | grep -c "$CP")
  nomatch=$(grep 'allocation history ignoring' "$NML" | grep "$CP" | grep -c 'no matching request key found')
  norelax=$(grep 'allocation history ignoring' "$NML" | grep "$CP" | grep -c 'relax locality is false')
  log "$lab COUNTS R_acq=$racq ignored=$ign (no-matching-key=$nomatch, relax-false=$norelax) R_rec=$((racq - ign)) allHistoryIgnoringLines=$(grep -c 'allocation history ignoring' "$NML")"
  log "$lab NM log: FederationInterceptor-init=$(grep -c 'Initializing Federation Interceptor' "$NML") policy=$(grep 'Creating policy manager of type' "$NML" | tail -1 | sed 's/.*type: //') callback=$(grep -c 'Callback received for initializing request processing pipeline' "$NML") pipeline=$(grep -c 'Initializing request processing pipeline' "$NML") AM-registered=$(grep -c 'RegisteringAM Host' "$NML")"
  log "$lab h2 (maps done, AM alive)"; reading "$lab.h2"
  if [ "$amrm" = true ]; then
    jcmd "$(nm_pid)" GC.heap_dump "$DATA/$lab.hprof" > /dev/null
    log "$lab heap dump $(du -h "$DATA/$lab.hprof" | cut -f1)"
    local oql; oql=$(jhat_oql "$DATA/$lab.hprof" "$L/$lab" "select x.maxEntryCount + ',' + x.relaxableG.size from org.apache.hadoop.yarn.server.ContainerAllocationHistory x")
    log "$lab JHAT maxEntryCount,relaxableG.size per ContainerAllocationHistory: [$(echo $oql)]"
    rm -f "$DATA/$lab.hprof"
  fi
  log "$lab kill $APP"; yarn application -kill "$APP" > "$L/$lab.kill.log" 2>&1
  for i in $(seq 1 60); do kill -0 $jobpid 2>/dev/null || break; sleep 5; done
  kill -0 $jobpid 2>/dev/null && { log "job client still alive; kill"; kill $jobpid; }
  log "$lab app final state: $(curl -s --noproxy '*' "http://localhost:8088/ws/v1/cluster/apps/$APP" | grep -o '"state":"[A-Z]*"')"
  sleep 60
  log "$lab Router log: submitted=$(grep -c "$APP" "$D"/hadoop-"$ME"-router-*.log)"
  log "$lab NM log after kill: pipeline-stop=$(grep -c "Stopping the request processing pipeline for application: $APP" "$NML")"
  log "$lab h3 (job ended)"; reading "$lab.h3"
  grep -E 'Federation Interceptor|policy manager|allocation history ignoring|AMRMProxyService listening|Stopping the request processing pipeline|RegisteringAM|FinishAM|Exception|ERROR' "$NML" | head -400 > "$L/$lab.nm-excerpt.txt"
  log "$lab done"
}

trap stop_all EXIT
log "cluster-run start; host $(hostname)"
[ -d "$H" ] || { cp -a "$BASE" "$H"; log "distribution copied to $H"; }
rm -rf "$C"; cp -r "$BASE/etc/hadoop" "$C"
write_conf 100 true
for p in $ZKPORT 9000 9870 8088 8030 8031 8032 8033 8040 8042 8049 8050 8052 8089 $JHPORT; do ss -ltn | awk '{print $4}' | grep -q ":$p\$" && { log "FAIL: port $p busy"; exit 2; }; done
jhat_check || { log "FAIL: jhat check"; exit 2; }
# ZooKeeper (standalone, bundled jar)
mkdir -p "$DATA/zk"
java -Dzookeeper.admin.enableServer=false -Xmx512m -cp "$(hadoop classpath)" org.apache.zookeeper.server.ZooKeeperServerMain $ZKPORT "$DATA/zk" > "$D/zk.out" 2>&1 &
echo $! > "$R/pids/zk.pid"
for i in $(seq 1 30); do ss -ltn | awk '{print $4}' | grep -q ":$ZKPORT\$" && break; sleep 1; done
log "ZooKeeper pid $(zk_pid) listening: $(ss -ltn | awk '{print $4}' | grep -c ":$ZKPORT\$")"
hdfs namenode -format -nonInteractive > "$L/nn-format.log" 2>&1; log "format rc=$?"
hdfs --daemon start namenode; hdfs --daemon start datanode
hdfs dfsadmin -safemode wait; hdfs dfs -mkdir -p /user/$ME /tmp; hdfs dfs -chmod 1777 /tmp
yarn --daemon start resourcemanager
for i in $(seq 1 60); do grep -q 'Successfully registered for federation subcluster' "$D"/hadoop-"$ME"-resourcemanager-*.log 2>/dev/null && break; sleep 5; done
log "RM federation: $(grep -h 'Successfully registered for federation subcluster\|Initialized state store client class' "$D"/hadoop-"$ME"-resourcemanager-*.log | cut -c1-220 | tr '\n' '|')"
grep -q 'Successfully registered for federation subcluster' "$D"/hadoop-"$ME"-resourcemanager-*.log || { log "FAIL: SC1 not registered"; exit 3; }
# A11 (runbook defect 3): the Router starts only after SC1 is SC_RUNNING in the state store (the RM's first membership
# heartbeat comes 30 s after registration; the Router's facade caches the active list for 300 s).
mkdir -p "$DATA/scstate"; javac -cp "$(hadoop classpath)" -d "$DATA/scstate" "$R/harness/ScState.java" || { log "FAIL javac ScState"; exit 3; }
sc_state() { java -cp "$DATA/scstate:$(hadoop classpath)" scstate.ScState 2>/dev/null | grep '^SCSTATE'; }
for i in $(seq 1 24); do s=$(sc_state); log "state store: $(echo $s)"; echo "$s" | grep -q 'SC1 state=SC_RUNNING' && break; sleep 5; done
echo "$s" | grep -q 'SC1 state=SC_RUNNING' || { log "FAIL: SC1 not SC_RUNNING after 120 s"; exit 3; }
yarn --daemon start router
for i in $(seq 1 60); do ss -ltn | awk '{print $4}' | grep -q ':8050$' && break; sleep 2; done
log "Router pid $(jps | awk '$2=="Router"{print $1}') listening on 8050: $(ss -ltn | awk '{print $4}' | grep -c ':8050$')"
ss -ltn | awk '{print $4}' | grep -q ':8050$' || { log "FAIL: Router not listening"; exit 3; }
run_arm k100 100 true
run_arm k1000 1000 true
run_arm k100000 100000 true
run_arm control 100000 false
log "SUMMARY (label $H_COLS)"; grep -E '\.h[123]b ' "$L/histo-summary.txt"
grep -h 'COUNTS\|JHAT' "$L/cluster-run.log" | grep -v grep
log "cluster-run end"
