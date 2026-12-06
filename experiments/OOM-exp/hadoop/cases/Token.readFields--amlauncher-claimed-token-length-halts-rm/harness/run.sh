#!/bin/bash
# U3 one run on pc72 (case file §2.5). Env:
#   RUN ARM HEAP(2g|3g|3584m|4g|8g|16g|def) DRV="<SubmitClaim args>"
#   [DUMP=0|1 HISTO=0|1 MODE=normal|r0|arec HOLD=120 HDIR=<dist copy> REC=0|1]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; DRV=${DRV:-}; DUMP=${DUMP:-0}; HISTO=${HISTO:-0}
MODE=${MODE:-normal}; HOLD=${HOLD:-120}; REC=${REC:-0}
BASE=/mydata/jingsong-oom/U3; HD=${HDIR:-$BASE/hadoop}; HN=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f); ME=$(id -un)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,nm-local,nm-logs}
cp -r $HD/etc/hadoop/. $R/conf/
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin
unset HADOOP_HEAPSIZE_MAX YARN_RESOURCEMANAGER_HEAPSIZE YARN_RESOURCEMANAGER_OPTS HADOOP_OPTS
now() { date +%s%3N; }
log() { echo "$(now) $*" | tee -a $R/run.log; }

cat > $R/conf/core-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
EOF
cat > $R/conf/yarn-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>yarn.resourcemanager.hostname</name><value>$H</value></property>
<property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
<property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
$( [ "$REC" = 1 ] && echo "<property><name>yarn.resourcemanager.recovery.enabled</name><value>true</value></property>" )
</configuration>
EOF
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP DRV='$DRV' DUMP=$DUMP HISTO=$HISTO MODE=$MODE HOLD=$HOLD REC=$REC HD=$HD"

CP=$(yarn classpath)
RMJMX="http://$H:8088/jmx?qry=Hadoop:service=ResourceManager,name=RpcActivityForPort8032"
QMJMX="http://$H:8088/jmx?qry=Hadoop:service=ResourceManager,name=QueueMetrics,q0=root,q1=default"

# start the RM in the foreground under a wrapper that records its exit status (§2.5); $1 = tag (1, 2, ...)
start_rm() {
  local tag=$1 instr="-Xloggc:$R/gc-rm$1.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
  [ "$DUMP" = 1 ] && [ "$tag" = 1 ] && instr="$instr -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
  local heapenv=""; [ "$HEAP" != def ] && heapenv="YARN_RESOURCEMANAGER_HEAPSIZE=$HEAP"
  env $heapenv YARN_RESOURCEMANAGER_OPTS="$instr" HADOOP_ROOT_LOGGER=INFO,RFA \
    HADOOP_LOGFILE=hadoop-$ME-resourcemanager-rm$tag.log \
    setsid bash -c "yarn resourcemanager > $R/rm$tag.out 2>&1; echo \"exit=\$? \$(date +%s%3N)\" > $R/rm$tag.exit" \
    < /dev/null > /dev/null 2>&1 &
  RMPID=""
  for i in $(seq 60); do
    RMPID=$(ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R/logs" '/proc_resourcemanager/ && index($0,c) && !/awk/ {print $1}' | head -1)
    [ -n "$RMPID" ] && break; sleep 0.5; done
  local t0=$(now) up=no
  for i in $(seq 120); do
    ss -ltn | grep -q ":8032 " && curl -sf "$RMJMX" > /dev/null && { up=yes; break; }
    [ -e $R/rm$tag.exit ] && break; sleep 0.5; done
  log "rm$tag pid=$RMPID up=$up in $(( $(now) - t0 )) ms"
}
wait_nodes() { # wait until 1 active NM; $1 = timeout s
  local t0=$(now) n=""   # n local: A-rec's watch loop uses a global n (bug in arec-1, amendments.md N5)
  for i in $(seq $(( $1 * 2 ))); do
    n=$(curl -s -m 2 "http://$H:8088/ws/v1/cluster/metrics" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["clusterMetrics"]["activeNodes"])' 2>/dev/null)
    [ "$n" = 1 ] && { log "active NMs = 1 after $(( $(now) - t0 )) ms"; return 0; }
    sleep 0.5; done
  log "active NMs != 1 after $1 s (last '$n')"; return 1
}

start_rm 1
PID=$RMPID; echo $PID > $R/victim.pid
[ -n "$PID" ] || { log "ABORT: RM pid not found"; pkill -f "log.dir=$R/logs"; exit 4; }
YARN_NODEMANAGER_HEAPSIZE=1g yarn --daemon start nodemanager
wait_nodes 90 || log "WARN no NM"
sudo -n dmesg | wc -l > $R/dmesg.start
# records: flags, command line, cgroup, swap, resolved settings
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max 2>&1)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max 2>&1)";
  /usr/sbin/swapon --show; free -m; uname -r; java -version 2>&1; } > $R/env.txt 2>&1
curl -s "http://$H:8088/conf" > $R/rm-conf.xml
python3 -I - $R/rm-conf.xml > $R/getconf.txt <<'EOF'
import sys, xml.etree.ElementTree as ET
keys = """yarn.resourcemanager.amlauncher.thread-count yarn.resourcemanager.am.max-attempts yarn.scheduler.minimum-allocation-mb
yarn.scheduler.maximum-allocation-mb yarn.nodemanager.resource.memory-mb yarn.nodemanager.resource.detect-hardware-capabilities
yarn.resourcemanager.delegation-token.max-conf-size-bytes ipc.maximum.data.length yarn.resourcemanager.client.thread-count
yarn.resourcemanager.recovery.enabled yarn.acl.enable hadoop.security.authentication yarn.resourcemanager.application-https.policy
yarn.resourcemanager.scheduler.class yarn.resourcemanager.store.class fs.defaultFS""".split()
c = {p.findtext("name"): (p.findtext("value"), p.findtext("source")) for p in ET.parse(sys.argv[1]).getroot().iter("property")}
for k in keys: print(f"{k}={c.get(k, ('<unset>',''))[0]}   [{c.get(k, ('',''))[1]}]")
EOF
curl -s "http://$H:8088/ws/v1/cluster/scheduler" > $R/scheduler.json
curl -s "http://$H:8088/ws/v1/cluster/nodes" > $R/nodes.json
echo "$(now) $(jcmd $PID VM.uptime 2>/dev/null | tail -1)" > $R/jvm-uptime-at.txt
log "victim pid $PID"

[ "$HISTO" = 1 ] && { jcmd $PID GC.class_histogram > $R/histo-before.txt 2>&1; log "histogram before (B) taken"; }
# sampler: epoch_ms VmRSS_kB VmHWM_kB ReceivedBytes NumOpenConnections AppsSubmitted AppsFailed AppsPending AMResourceLimitMB
( while [ -e /proc/$PID ]; do
    j=$(curl -s -m 1 "$RMJMX"); q=$(curl -s -m 1 "$QMJMX")
    g() { echo "$1" | grep -o "\"$2\" : [0-9]*" | head -1 | grep -o '[0-9]*$'; }
    echo "$(date +%s%3N) $(awk '/VmRSS/{r=$2} /VmHWM/{h=$2} END{print r, h}' /proc/$PID/status 2>/dev/null) $(g "$j" ReceivedBytes) $(g "$j" NumOpenConnections) $(g "$q" AppsSubmitted) $(g "$q" AppsFailed) $(g "$q" AppsPending) $(g "$q" AMResourceLimitMB)"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
jstat -gc -t $PID 100 > $R/jstat.log 2>&1 &
JST=$!
HADOOP_USER_NAME=victim java -cp $HN/classes:$CP RmProbe > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30

app_state() { curl -s -m 2 "http://$H:8088/ws/v1/cluster/apps/$1" | python3 -I -c 'import json,sys; a=json.load(sys.stdin)["app"]; print(a["state"])' 2>/dev/null; }
# one submission; then wait for: RM exit | app terminal | 180 s; sets OUTCOME
submit_and_wait() {
  local seq=$1; shift
  local t0=$(now)
  log "driver start seq=$seq args: $*"
  HADOOP_USER_NAME=mallory java -cp $HN/classes:$CP SubmitClaim --arm $ARM --seq $seq "$@" >> $R/driver.log 2>> $R/driver.err &
  local DPID=$!
  OUTCOME=timeout; APP=""
  while [ $(( $(now) - t0 )) -lt 180000 ]; do
    [ -z "$APP" ] && APP=$(grep -o 'submit app=application_[0-9_]*' $R/driver.log 2>/dev/null | tail -1 | cut -d= -f2)
    [ -e $R/rm1.exit ] && ! [ -e /proc/$PID ] && { OUTCOME=rm_exit; break; }
    [ -n "$APP" ] && { s=$(app_state $APP); case "$s" in FAILED|KILLED|FINISHED) OUTCOME=app_$s; break;; esac; }
    sleep 1; done
  log "seq=$seq app=$APP outcome=$OUTCOME"
  # the driver stops by itself at a terminal state; after an RM exit its IPC retries take ~2 min, so give it 15 s
  for i in $(seq 15); do kill -0 $DPID 2>/dev/null || break; sleep 1; done
  kill $DPID 2>/dev/null && log "driver killed (still retrying)"; wait $DPID 2>/dev/null
  log "driver end seq=$seq app=$APP"
}

if [ $MODE = r0 ]; then
  submit_and_wait 1 --wellformed
  sleep 20
  jcmd $PID GC.class_histogram > $R/histo-r0-mid.txt 2>&1
  sleep 10
  submit_and_wait 2 --len 268435456
  [ $OUTCOME != rm_exit ] && { log "hold $HOLD s"; sleep $HOLD; }
else
  submit_and_wait 1 $DRV
  if [ $OUTCOME = rm_exit ]; then
    log "RM exited: $(cat $R/rm1.exit); 30 s more"; sleep 30
    start_rm 2
    wait_nodes 60 || true
    log "restarted RM apps: $(curl -s -m 5 "http://$H:8088/ws/v1/cluster/apps" | head -c 600)"
    if [ $MODE = arec ]; then
      # watch up to 20 min; restart after each halt (at most 3 restarts in all)
      t0=$(now); n=2
      while [ $(( $(now) - t0 )) -lt 1200000 ]; do
        if [ -e $R/rm$n.exit ]; then
          log "rm$n exited: $(cat $R/rm$n.exit) ($(( $(now) - t0 )) ms into the watch)"
          [ $n -ge 4 ] && break
          sleep 10; n=$((n+1)); start_rm $n; wait_nodes 60 || true
        fi
        sleep 2; done
      log "arec watch end, last rm$n"
    else
      sleep 30
    fi
  elif [ "${OUTCOME#app_}" != "$OUTCOME" ]; then
    log "hold $HOLD s"; sleep $HOLD
  fi
fi
if [ -e /proc/$PID ]; then VICTIM=alive; else VICTIM=exited; fi
log "victim(rm1)=$VICTIM"
curl -s -m 5 "http://$H:8088/ws/v1/cluster/apps" > $R/apps-end.json
kill $PROBE $SAMP $JST 2>/dev/null
yarn --daemon stop nodemanager
for p in $(ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R/logs" '/proc_resourcemanager/ && index($0,c) && !/awk/ {print $1}'); do kill $p; done
sleep 5
for p in $(ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R/logs" 'index($0,c) && !/awk/ {print $1}'); do kill -9 $p; done
sleep 1
# endpoint evidence
L=$R/logs/hadoop-$ME-resourcemanager-rm1.log
{ echo "victim(rm1)=$VICTIM"; echo "rm1.exit: $(cat $R/rm1.exit 2>/dev/null)"
  echo "--- FATAL / first OOM in RM log (with 20 lines)"; grep -n -m1 -B1 -A20 'OutOfMemoryError' $L
  echo "--- markers"; grep -n -E 'Launching masterappattempt|Error launching|FATAL|OutOfMemoryError|SHUTDOWN_MSG|Halting|EOFException|expected integer' $L | cut -c1-300 | head -30
  echo "--- rm1.out (non-ulimit lines)"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $R/rm1.out | head -30
  for f in $R/rm[2-9].exit; do [ -e $f ] && echo "$(basename $f): $(cat $f)"; done
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
for d in $R/*.hprof; do
  [ -e "$d" ] || continue
  bash $HN/dump-analyze.sh $d $R/dump-analysis.txt && \
    { echo "$(basename $d) $(stat -c %s $d) $(sha256sum $d | cut -c1-16)" >> $R/deleted-dumps.txt; rm -f $d; }
done
log "done; leftover: $(ps -ww -u $ME -o pid=,args= | awk -v c="$R" 'index($0,c) && !/awk/' | grep -c .)"
