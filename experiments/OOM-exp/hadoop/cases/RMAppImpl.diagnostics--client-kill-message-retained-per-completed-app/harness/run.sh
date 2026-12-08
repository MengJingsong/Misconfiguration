#!/bin/bash
# U11 one run on pc91 (case file §2.5). Env:
#   RUN ARM HEAP(2g|4g|8g|16g|def) MODE(kill|unreg|r0|cclist|i1cw) DRV="<driver args>"
#   [HDIR=<dist copy> DUMP=0|1 HISTO=0|1 HOLD=120 POSTHISTO=0|1 RESTART=0|1 LIST=rpc|rest CONF="k=v k=v"]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; MODE=${MODE:-kill}; DRV=${DRV:-}; DUMP=${DUMP:-0}; HISTO=${HISTO:-0}
HOLD=${HOLD:-120}; POSTHISTO=${POSTHISTO:-0}; RESTART=${RESTART:-0}; LIST=${LIST:-rpc}; CONF=${CONF:-}; HOLD2=${HOLD2:-10}
BASE=/mydata/jingsong-oom/U11; HD=${HDIR:-$BASE/dist/hadoop}; HN=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f); ME=$(id -un)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,nm-local,nm-logs}
cp -r $HD/etc/hadoop/. $R/conf/
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
unset HADOOP_HEAPSIZE_MAX YARN_RESOURCEMANAGER_HEAPSIZE YARN_RESOURCEMANAGER_OPTS HADOOP_OPTS
now() { date +%s%3N; }
log() { echo "$(now) $*" | tee -a $R/run.log; }

cat > $R/conf/core-site.xml <<XML
<?xml version="1.0"?>
<configuration>
<property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
XML
{ echo '<?xml version="1.0"?>'; echo '<configuration>'
  echo "<property><name>yarn.resourcemanager.hostname</name><value>$H</value></property>"
  echo "<property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>"
  echo "<property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>"
  for kv in $CONF; do echo "<property><name>${kv%%=*}</name><value>${kv#*=}</value></property>"; done
  echo '</configuration>'; } > $R/conf/yarn-site.xml
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP MODE=$MODE DRV='$DRV' DUMP=$DUMP HISTO=$HISTO HOLD=$HOLD POSTHISTO=$POSTHISTO RESTART=$RESTART LIST=$LIST CONF='$CONF' HD=$HD"

CP=$(yarn classpath)
JMX="http://$H:8088/jmx?qry=Hadoop:service=ResourceManager,name="
QM="QueueMetrics,q0=root,q1=default"

rm_pids() { ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R/logs" '/proc_resourcemanager/ && index($0,c) && !/awk/ {print $1}'; }
start_rm() {  # $1 = tag
  local tag=$1 instr="-Xloggc:$R/gc-rm$1.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
  [ "$DUMP" = 1 ] && [ "$tag" = 1 ] && instr="$instr -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
  local heapenv=""; [ "$HEAP" != def ] && heapenv="YARN_RESOURCEMANAGER_HEAPSIZE=$HEAP"
  env $heapenv YARN_RESOURCEMANAGER_OPTS="$instr" HADOOP_ROOT_LOGGER=INFO,RFA \
    HADOOP_LOGFILE=hadoop-$ME-resourcemanager-rm$tag.log \
    setsid bash -c "yarn resourcemanager > $R/rm$tag.out 2>&1; echo \"exit=\$? \$(date +%s%3N)\" > $R/rm$tag.exit" \
    < /dev/null > /dev/null 2>&1 &
  RMPID=""
  for i in $(seq 60); do RMPID=$(rm_pids | head -1); [ -n "$RMPID" ] && break; sleep 0.5; done
  local t0=$(now) up=no
  for i in $(seq 120); do
    ss -ltn | grep -q ":8032 " && curl -sf "${JMX}RpcActivityForPort8032" > /dev/null && { up=yes; break; }
    [ -e $R/rm$tag.exit ] && break; sleep 0.5; done
  log "rm$tag pid=$RMPID up=$up in $(( $(now) - t0 )) ms"
}
wait_nodes() {
  local t0=$(now) n=""
  for i in $(seq $(( $1 * 2 ))); do
    n=$(curl -s -m 2 "http://$H:8088/ws/v1/cluster/metrics" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["clusterMetrics"]["activeNodes"])' 2>/dev/null)
    [ "$n" = 1 ] && { log "active NMs = 1 after $(( $(now) - t0 )) ms"; return 0; }
    sleep 0.5; done
  log "active NMs != 1 after $1 s (last '$n')"; return 1
}
stop_rm() {
  for p in $(rm_pids); do kill $p; done
  for i in $(seq 60); do [ -z "$(rm_pids)" ] && break; sleep 0.5; done
  for p in $(rm_pids); do log "RM $p did not stop in 30 s: kill -9"; kill -9 $p; done
  sleep 1
}

start_rm 1
PID=$RMPID; echo $PID > $R/victim.pid
[ -n "$PID" ] || { log "ABORT: RM pid not found"; pkill -f "log.dir=$R/logs"; exit 4; }
YARN_NODEMANAGER_HEAPSIZE=1g yarn --daemon start nodemanager
wait_nodes 90 || log "WARN no NM"
sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max 2>&1)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max 2>&1)";
  swapon --show; free -m; uname -r; java -version 2>&1; } > $R/env.txt 2>&1
curl -s "http://$H:8088/conf" > $R/rm-conf.xml
python3 -I - $R/rm-conf.xml > $R/getconf.txt <<'PY'
import sys, xml.etree.ElementTree as ET
keys = """yarn.resourcemanager.max-completed-applications yarn.resourcemanager.state-store.max-completed-applications
yarn.app.attempt.diagnostics.limit.kc ipc.maximum.data.length ipc.maximum.response.length yarn.resourcemanager.client.thread-count
yarn.resourcemanager.scheduler.client.thread-count yarn.resourcemanager.am.max-attempts yarn.resourcemanager.recovery.enabled
yarn.acl.enable hadoop.security.authentication hadoop.http.authentication.simple.anonymous.allowed yarn.timeline-service.enabled
yarn.system-metrics-publisher.enabled yarn.resourcemanager.scheduler.class yarn.resourcemanager.store.class fs.defaultFS
yarn.nodemanager.resource.memory-mb yarn.dispatcher.exit-on-error""".split()
c = {p.findtext("name"): (p.findtext("value"), p.findtext("source")) for p in ET.parse(sys.argv[1]).getroot().iter("property")}
for k in keys: print(f"{k}={c.get(k, ('<unset>',''))[0]}   [{c.get(k, ('',''))[1]}]")
PY
curl -s "http://$H:8088/ws/v1/cluster/scheduler" > $R/scheduler.json
log "victim pid $PID"

[ "$HISTO" = 1 ] && { jcmd $PID GC.class_histogram > $R/histo-before.txt 2>&1; log "histogram before (B)"; }
# sampler: epoch_ms VmRSS_kB VmHWM_kB RB8032 RB8030 AppsKilled AppsCompleted AppsSubmitted
( while [ -e /proc/$PID ]; do
    j=$(curl -s -m 1 "${JMX}RpcActivityForPort8032"); u=$(curl -s -m 1 "${JMX}RpcActivityForPort8030"); q=$(curl -s -m 1 "${JMX}$QM")
    g() { echo "$1" | grep -o "\"$2\" : [0-9]*" | head -1 | grep -o '[0-9]*$'; }
    echo "$(date +%s%3N) $(awk '/VmRSS/{r=$2} /VmHWM/{h=$2} END{print r, h}' /proc/$PID/status 2>/dev/null) $(g "$j" ReceivedBytes) $(g "$u" ReceivedBytes) $(g "$q" AppsKilled) $(g "$q" AppsCompleted) $(g "$q" AppsSubmitted)"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
HADOOP_USER_NAME=victim java -Xmx512m -cp $HN/classes:$CP RmProbe > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30

# run a driver in the background; return when it ends, or 15 s after the RM exited (then kill it)
drive() {  # $1 = class, rest = args
  local cls=$1; shift
  log "driver $cls start: $*"
  HADOOP_USER_NAME=mallory java -Xmx4g -cp $HN/classes:$CP $cls "$@" >> $R/driver.log 2>> $R/driver.err &
  local DPID=$!
  while kill -0 $DPID 2>/dev/null; do
    if [ -e $R/rm1.exit ] && ! [ -e /proc/$PID ]; then
      log "RM exited ($(cat $R/rm1.exit)) while driver runs; 15 s grace"
      for i in $(seq 15); do kill -0 $DPID 2>/dev/null || break; sleep 1; done
      kill $DPID 2>/dev/null && log "driver killed"; break
    fi
    sleep 1; done
  wait $DPID 2>/dev/null
  log "driver $cls end: $(tail -1 $R/driver.log | cut -c1-300)"
}
alive() { [ -e /proc/$PID ]; }
hold() { alive || return 0; log "hold $1 s"; local t0=$(now); while alive && [ $(( $(now) - t0 )) -lt $(( $1 * 1000 )) ]; do sleep 1; done; log "hold end, rm alive=$(alive && echo yes || echo no)"; }
histo() { alive && { jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1; log "histogram $1: $(grep -E ' \[C$' $R/histo-$1.txt | head -1)"; }; }
burst() {  # $1 = c, $2 = tag
  alive || return 0
  log "list burst c=$1 $2"
  if [ $LIST = rest ]; then
    local cps=""   # wait only for these curls (a bare `wait` also waits for the sampler, jstat and probe; amendments.md N6)
    for k in $(seq $1); do ( t0=$(now); o=$(curl -s -m 300 -o /dev/null -w '%{http_code} %{size_download}' "http://$H:8088/ws/v1/cluster/apps"); echo "$2 t$k $t0 $(( $(now) - t0 )) $o" >> $R/list.log ) & cps="$cps $!"; done; wait $cps
  else
    HADOOP_USER_NAME=reader java -Xmx8g -cp $HN/classes:$CP ListBurst $1 $2 >> $R/list.log 2>> $R/list.err
  fi
  log "burst $2 done: $(grep -c "^$2 " $R/list.log) lines, rm alive=$(alive && echo yes || echo no)"
}

case $MODE in
  kill)  drive KillFlood $DRV; hold $HOLD; [ "$POSTHISTO" = 1 ] && histo end ;;
  unreg) drive UnregFlood $DRV; hold $HOLD; [ "$POSTHISTO" = 1 ] && histo end ;;
  r0)
    drive KillFlood --arm R0a --nomsg --kmax 3 --start 1
    sleep 5; histo a0
    drive KillFlood --arm R0a --m 16777216 --kmax 6 --start 4
    sleep 5; histo a1
    alive && { jcmd $PID GC.heap_dump $R/r0-live.hprof > $R/heapdump.out 2>&1; log "heap dump: $(tail -1 $R/heapdump.out)"; }
    drive UnregFlood --arm R0c --m 16777216 --kmax 1 --start 10 --report
    sleep 5; histo c
    hold 30 ;;
  cclist)
    drive KillFlood $DRV; hold 60; histo plateau
    if [ $LIST = rest ]; then burst 2 c2a; sleep 30; burst 16 c16
    else burst 1 c1; sleep 30; burst 2 c2a; sleep 30; burst 2 c2b; sleep 30; burst 2 c2c; sleep 30; burst 16 c16; fi
    hold $HOLD ;;
  i1cw)
    drive KillFlood --arm I1-CW --m 100 --kmax 5 --start 1 --report
    drive KillFlood --arm I1-CW --m 16777216 --kmax 5 --start 6 --report
    hold 30; histo end ;;
esac

if alive; then VICTIM=alive; else VICTIM=exited; fi
log "victim(rm1)=$VICTIM"
RS=$R/tmp/yarn/system/rmstore   # A-REC only (recovery on, FileSystemRMStateStore default root)
[ -d $RS ] && { find $RS -type f -printf '%s %p\n' | sort -n | tail -40 > $R/rmstore-files.txt; log "rmstore: $(find $RS -type f | wc -l) files, $(du -sb $RS | cut -f1) B"; }
if [ "$RESTART" = 1 ]; then
  if alive; then
    jstack $PID > $R/jstack-end.txt 2>&1 || jstack -F $PID > $R/jstack-end.txt 2>&1
    log "victim kill while up: $(HADOOP_USER_NAME=victim timeout 60 java -Xmx512m -cp $HN/classes:$CP KillFlood --arm victimkill --nomsg --kmax 1 --start 1 2>&1 | grep -v '^#' | tr '\n' ' ' | cut -c1-300)"
    stop_rm; log "rm1 stopped by harness"
  fi
  sleep 5
  start_rm 2
  wait_nodes 60 || true
  log "restarted RM apps: $(curl -s -m 10 "http://$H:8088/ws/v1/cluster/apps" | head -c 300)"
  log "restarted RM metrics: $(curl -s -m 10 "http://$H:8088/ws/v1/cluster/metrics" | head -c 300)"
  t0=$(now); while [ ! -e $R/rm2.exit ] && [ $(( $(now) - t0 )) -lt $(( HOLD2 * 1000 )) ]; do sleep 1; done
  log "rm2 after $(( ($(now) - t0) / 1000 )) s: $( [ -e $R/rm2.exit ] && cat $R/rm2.exit || echo up); metrics: $(curl -s -m 10 "http://$H:8088/ws/v1/cluster/metrics" | head -c 160)"
fi
curl -s -m 10 "http://$H:8088/ws/v1/cluster/metrics" > $R/metrics-end.json
kill $PROBE $SAMP $JST 2>/dev/null
yarn --daemon stop nodemanager
stop_rm
for p in $(ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R/logs" 'index($0,c) && !/awk/ {print $1}'); do kill -9 $p; done
sleep 1
L=$R/logs/hadoop-$ME-resourcemanager-rm1.log
{ echo "victim(rm1)=$VICTIM"; echo "rm1.exit: $(cat $R/rm1.exit 2>/dev/null)"
  echo "--- first OOM in RM log (with 30 lines)"; grep -a -n -m1 -B2 -A30 'OutOfMemoryError' $L | cut -c1-400
  echo "--- markers"; grep -a -n -E 'FATAL|OutOfMemoryError|SHUTDOWN_MSG|Halting|Exiting, bbye|max number of completed apps|Error in dispatcher|threw an Error' $L | cut -c1-300 | head -40
  echo "--- counts: OOM lines $(grep -a -c OutOfMemoryError $L); max-completed lines $(grep -a -c 'max number of completed apps kept in memory met' $L); KILLED transitions $(grep -a -c 'from FINAL_SAVING to KILLED' $L); ApplicationSummary $(grep -a -c 'ApplicationSummary' $L)"
  echo "--- rm1.out (non-ulimit lines)"; grep -a -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $R/rm1.out | cut -c1-300 | head -30
  for f in $R/rm[2-9].exit; do [ -e $f ] && echo "$(basename $f): $(cat $f)"; done
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
# small excerpts of the (large) RM logs, then delete them
for f in "${R:?}"/logs/hadoop-$ME-resourcemanager-rm*.log*; do
  [ -e "$f" ] || continue
  b=$(basename "$f")
  grep -a -n -E 'FATAL|ERROR|WARN|OutOfMemoryError|SHUTDOWN_MSG|STARTUP_MSG|Halting|bbye|max number of completed|transitioned from|State change from' "$f" | cut -c1-400 | head -3000 > $R/excerpt-$b.txt
  grep -a -m3 ApplicationSummary "$f" | cut -c1-400 >> $R/excerpt-$b.txt
  echo "$b $(stat -c %s "$f")" >> $R/deleted-logs.txt; rm -f "$f"
done
for d in "${R:?}"/*.hprof; do
  [ -e "$d" ] || continue
  bash $HN/dump-analyze.sh "$d" $R/dump-analysis.txt && \
    { echo "$(basename "$d") $(stat -c %s "$d") $(sha256sum "$d" | cut -c1-16)" >> $R/deleted-dumps.txt; rm -f "$d"; }
done
rm -rf "${R:?}/nm-local" "${R:?}/tmp"
log "done; leftover: $(ps -ww -u $ME -o pid=,args= | awk -v c="$R" 'index($0,c) && !/awk/' | grep -c .)"
